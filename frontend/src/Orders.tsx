import {useEffect,useState,useRef,type FormEvent} from "react";
import "./customers.css";
import {WeekBoard} from "./WeekBoard";
import {DeliveryEditor} from "./DeliveryEditor";
import {RepeatCalculation} from "./RepeatCalculation";
import {LegacyPreview} from "./LegacyPreview";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Plant={id:string;name:string;timezone?:string};
type Calc={id:string;customer_name:string;total:string;created_at:string};
type CalcDetail={id:string;snapshot:{customer_id:string;customer_name:string;customer_code:string;total:string}};
type Customer={sites:{id:string;name:string;address:string}[];contacts:{id:string;name:string;phone:string}[];name:string;phone:string};
type Order={id:string;version:number;status:string;scheduled_local:string;timezone:string;plant_name:string;plant_id:string;customer_name:string;customer_code:string;total:string;created_by:string};
type Detail=Order&{legacy_origin:{id:string;namespace:string;source_key:string;source_label:string|null;source_registered:boolean;author:string;created_at:string}|null;confirmed_at:string|null;fulfillment:{status:string;ordered_m3:string|null;reserved_m3:string;loaded_m3:string;in_transit_m3:string;delivered_m3:string;undelivered_m3:string|null;open_trips:number;underallocated:boolean};delivery:{address:string;site_name:string;contact_name:string;phone:string;email:string};calculation:{lines:{product_id:string;name:string;quantity:string;unit:string;net:string}[];total:string};history:{action:string;actor:string;created_at:string;reason:string;before:Record<string,unknown>;after:Record<string,unknown>}[]};
type Page={orders:Order[];page:number;has_next:boolean};
const statuses:Record<string,string>={draft:"Rozpracováno",planned:"Interně naplánováno",cancelled:"Zrušeno"};
const money=(s:string)=>s.replace(".",",")+" Kč";

export function Orders({organization,plants,permissions,canCreate,dispatchEnabled,request}:{organization:string;plants:Plant[];permissions:string[];canCreate:boolean;dispatchEnabled:boolean;request:Request}){
  const base="/api/v1/organizations/"+organization+"/";
  const endpoint=base+"orders/";
  const write=permissions.includes("orders.write");
  const plan=permissions.includes("orders.plan");
  const [filter,setFilter]=useState("");
  const [statusFilter,setStatusFilter]=useState("");
  const [page,setPage]=useState(1);
  const [rows,setRows]=useState<Page|null>(null);
  const [selected,setSelected]=useState("");
  const [detail,setDetail]=useState<Detail|null>(null);
  const [revision,setRevision]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [creating,setCreating]=useState(false);
  const [calcPage,setCalcPage]=useState(1);
  const [calcs,setCalcs]=useState<{calculations:Calc[];has_next:boolean}|null>(null);
  const [calc,setCalc]=useState<CalcDetail|null>(null);
  const [customer,setCustomer]=useState<Customer|null>(null);
  const [plant,setPlant]=useState("");
  const [when,setWhen]=useState("");
  const [site,setSite]=useState("");
  const [contact,setContact]=useState("");
  const [address,setAddress]=useState("");
  const [edit,setEdit]=useState<{version:number;scheduled_local:string;status:string}|null>(null);
  const [reason,setReason]=useState("");
  const [deliveryEdit,setDeliveryEdit]=useState(false);
  const [repeating,setRepeating]=useState(false);
  const deliveryWrite=write&&permissions.includes("orders.delivery.write");
  useEffect(()=>{if(!deliveryWrite)setDeliveryEdit(false);},[deliveryWrite]);
  const cardRef=useRef<HTMLElement|null>(null);
  function openFromBoard(id:string){if(busy)return;setRepeating(false);setDeliveryEdit(false);setSelected(id);setCreating(false);setEdit(null);setError("");cardRef.current?.scrollIntoView({block:"start"});}
  function createFromBoard(id:string,local:string){if(busy)return;begin();setPlant(id);setWhen(local);cardRef.current?.scrollIntoView({block:"start"}); }

  useEffect(()=>{
    let cancelled=false;setRows(null);
    request<Page>(endpoint+"?"+new URLSearchParams({plant:filter,status:statusFilter,page:String(page)})).then(v=>{if(!cancelled)setRows(v);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Objednávky nelze načíst.");});
    return()=>{cancelled=true;};
  },[endpoint,filter,statusFilter,page,revision]);
  useEffect(()=>{
    let cancelled=false;setDetail(null);
    if(selected)request<Detail>(endpoint+selected+"/").then(v=>{if(!cancelled)setDetail(v);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Objednávku nelze načíst.");});
    return()=>{cancelled=true;};
  },[endpoint,selected,revision]);
  useEffect(()=>{
    let cancelled=false;
    if(creating&&canCreate)request<{calculations:Calc[];has_next:boolean}>(base+"calculations/?page="+calcPage).then(v=>{if(!cancelled)setCalcs(v);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Kalkulace nelze načíst.");});
    return()=>{cancelled=true;};
  },[base,creating,canCreate,calcPage]);
  async function pick(id:string){
    setBusy(true);setError("");setCalc(null);setCustomer(null);
    try{const c=await request<CalcDetail>(base+"calculations/"+id+"/");const person=await request<Customer>(base+"customers/"+c.snapshot.customer_id+"/");setCalc(c);setCustomer(person);setSite("");setContact("");setAddress("");}
    catch(e){setError(e instanceof Error?e.message:"Kalkulaci nelze načíst.");}
    finally{setBusy(false);}
  }
  async function create(e:FormEvent){
    e.preventDefault();if(!calc||!customer)return;setBusy(true);setError("");
    try{const result=await request<Detail>(endpoint,{calculation_id:calc.id,plant_id:plant,scheduled_local:when,site_id:site||null,contact_id:contact||null,address});setCreating(false);setCalc(null);setCustomer(null);setSelected(result.id);setRevision(n=>n+1);}
    catch(e){setError(e instanceof Error?e.message:"Objednávku nelze vytvořit.");}
    finally{setBusy(false);}
  }
  async function save(e:FormEvent){
    e.preventDefault();if(!edit)return;setBusy(true);setError("");
    try{await request<Detail>(endpoint+selected+"/",{...edit,reason});setEdit(null);setRevision(n=>n+1);}
    catch(e){setError(e instanceof Error?e.message:"Změnu nelze uložit.");}
    finally{setBusy(false);}
  }
  function begin(){setRepeating(false);setDeliveryEdit(false);setCreating(true);setSelected("");setEdit(null);setCalc(null);setCustomer(null);setPlant(plants[0]?.id??"");setWhen("");setSite("");setContact("");setAddress("");setError("");}
  return <section className="crm">
    {dispatchEnabled&&<WeekBoard key={organization} organization={organization} plants={plants} permissions={permissions} canCreate={canCreate} request={request} revision={revision} onOpen={openFromBoard} onCreate={createFromBoard} onChanged={()=>{setRepeating(false);setDeliveryEdit(false);setEdit(null);setRevision(n=>n+1);}}/>}
    <header className="crm-header"><div><h2>Objednávky</h2><p>Interní evidence a plánování dodávek</p></div>{write&&canCreate&&<button disabled={busy||!plants.length} onClick={begin}>+ Nová objednávka</button>}</header>
    <p>Interní plán nepotvrzuje termín zákazníkovi ani nerezervuje výrobní či dopravní kapacitu.</p>
    {write&&canCreate&&<LegacyPreview key={organization} base={base} plants={plants} request={request} canImport={permissions.includes("orders.legacy_import")} canManageSources={permissions.includes("orders.legacy_sources.manage")}/> }
    {error&&<p role="alert" className="crm-error">{error}</p>}
    <div className="crm-layout"><aside className="crm-directory">
      <label>Betonárna<select value={filter} onChange={e=>{setFilter(e.target.value);setPage(1);}}><option value="">Všechny dostupné</option>{plants.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      <label>Stav<select value={statusFilter} onChange={e=>{setStatusFilter(e.target.value);setPage(1);}}><option value="">Všechny stavy</option>{Object.entries(statuses).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
      {rows===null?<p>Načítání…</p>:!rows.orders.length?<p>Žádné objednávky.</p>:rows.orders.map(o=><button type="button" className={"crm-person"+(selected===o.id?" selected":"")} key={o.id} disabled={busy} onClick={()=>{setRepeating(false);setDeliveryEdit(false);setSelected(o.id);setCreating(false);setEdit(null);setError("");}}><span><strong>{o.customer_name}</strong><small>{o.scheduled_local.replace("T"," ")} · {o.plant_name}</small><small>{statuses[o.status]} · {money(o.total)}</small></span></button>)}
      <div className="crm-pages"><button disabled={page<=1||busy} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button disabled={!rows?.has_next||busy} onClick={()=>setPage(n=>n+1)}>Další</button></div>
    </aside><article className="crm-card" ref={cardRef}>
      {creating&&canCreate&&write?<form onSubmit={create} className="crm-form">
        <h3>Nová objednávka z kalkulace</h3>
        <p>Vyberte uloženou kalkulaci. Cena zůstane podle její uložené verze.</p>
        {!calc&&<>{calcs?.calculations.map(c=><button type="button" disabled={busy} className="crm-person" key={c.id} onClick={()=>void pick(c.id)}>{c.customer_name} · {money(c.total)} · {new Date(c.created_at).toLocaleDateString("cs-CZ",{timeZone:"Europe/Prague"})}</button>)}<div className="crm-pages"><button type="button" disabled={busy||calcPage<=1} onClick={()=>setCalcPage(n=>n-1)}>Předchozí</button><span>{calcPage}</span><button type="button" disabled={busy||!calcs?.has_next} onClick={()=>setCalcPage(n=>n+1)}>Další</button></div></>}
        {calc&&customer&&<><p><strong>{calc.snapshot.customer_name}</strong> · {calc.snapshot.customer_code} · {money(calc.snapshot.total)} bez DPH</p><button type="button" disabled={busy} onClick={()=>{setCalc(null);setCustomer(null);}}>Změnit kalkulaci</button>
          <label>Betonárna<select required disabled={busy} value={plant} onChange={e=>setPlant(e.target.value)}><option value="">Vyberte betonárnu</option>{plants.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
          <label>Datum a čas v místním čase betonárny<input required disabled={busy} type="datetime-local" value={when} onChange={e=>setWhen(e.target.value)}/></label>
          <label>Stavba<select disabled={busy} value={site} onChange={e=>setSite(e.target.value)}><option value="">Jiná adresa dodání</option>{customer.sites.map(s=><option key={s.id} value={s.id}>{s.name} · {s.address}</option>)}</select></label>
          {!site&&<label>Adresa dodání<input disabled={busy} required maxLength={500} value={address} onChange={e=>setAddress(e.target.value)}/></label>}
          <label>Kontaktní osoba<select disabled={busy} value={contact} onChange={e=>setContact(e.target.value)}><option value="">Hlavní kontakt zákazníka</option>{customer.contacts.map(c=><option key={c.id} value={c.id}>{c.name} · {c.phone}</option>)}</select></label>
          <button disabled={busy}>Vytvořit rozpracovanou objednávku</button></>}
        <button type="button" disabled={busy} onClick={()=>setCreating(false)}>Zrušit</button>
      </form>:detail&&detail.id===selected?<><header className="crm-header"><div><h3>{detail.customer_name}</h3><p>{detail.customer_code} · {statuses[detail.status]}</p><small>{detail.id}</small></div>{write&&detail.status!=="cancelled"&&!detail.confirmed_at&&(detail.status!=="planned"||plan)&&!edit&&!deliveryEdit&&!repeating&&<button disabled={busy} onClick={()=>{setEdit({version:detail.version,scheduled_local:detail.scheduled_local,status:detail.status});setReason("");}}>Upravit termín / stav</button>}{deliveryWrite&&detail.status!=="cancelled"&&!detail.confirmed_at&&(detail.status!=="planned"||plan)&&!edit&&!deliveryEdit&&!repeating&&<button type="button" disabled={busy} onClick={()=>setDeliveryEdit(true)}>Upravit údaje dodání</button>}{write&&canCreate&&!edit&&!deliveryEdit&&!repeating&&<button type="button" disabled={busy} onClick={()=>setRepeating(true)}>Připravit opakovanou objednávku</button>}</header>
        {detail.legacy_origin&&<section className="crm-notes"><h4>Původ převedené objednávky</h4><p>Zdroj: {detail.legacy_origin.source_label??"Dřívější zdroj čeká na registraci"}</p><p>Převedl/a: {detail.legacy_origin.author} · {new Date(detail.legacy_origin.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</p><p>Zrušení objednávky zachová její původ a neumožní opakovaný import stejného řádku.</p><details><summary>Identifikátory pro kontrolu původu</summary><p>Zdroj: {detail.legacy_origin.namespace}</p><p style={{overflowWrap:"anywhere"}}>Otisk původního řádku: {detail.legacy_origin.source_key}</p></details></section>}
        {repeating&&write&&canCreate&&<RepeatCalculation key={detail.id} base={base} orderId={detail.id} request={request} onBusy={setBusy} onClose={()=>setRepeating(false)} onSaved={async id=>{begin();await pick(id);}}/>}
        {edit&&<form className="crm-form" onSubmit={save}><label>Datum a čas ({detail.timezone})<input type="datetime-local" required disabled={busy} value={edit.scheduled_local} onChange={e=>setEdit({...edit,scheduled_local:e.target.value})}/></label><label>Stav<select disabled={busy} value={edit.status} onChange={e=>setEdit({...edit,status:e.target.value})}><option value="draft">Rozpracováno</option>{plan&&<option value="planned">Interně naplánováno</option>}<option value="cancelled">Zrušeno</option></select></label><label>Důvod změny<input required maxLength={500} disabled={busy} value={reason} onChange={e=>setReason(e.target.value)}/></label><div><button disabled={busy}>Uložit</button> <button type="button" disabled={busy} onClick={()=>setEdit(null)}>Zpět</button></div></form>}
        {deliveryEdit&&deliveryWrite&&<DeliveryEditor key={detail.id} url={endpoint+detail.id+"/delivery/"} orderId={detail.id} request={request} onBusy={setBusy} onClose={()=>setDeliveryEdit(false)} onSaved={()=>{setDeliveryEdit(false);setRevision(n=>n+1);}}/>}
        <dl><div><dt>Betonárna</dt><dd>{detail.plant_name}</dd></div><div><dt>Termín</dt><dd>{detail.scheduled_local.replace("T"," ")} · {detail.timezone}</dd></div><div><dt>Adresa</dt><dd>{detail.delivery.address}</dd></div><div><dt>Kontakt</dt><dd>{detail.delivery.contact_name} · {detail.delivery.phone} · {detail.delivery.email}</dd></div><div><dt>Vytvořil</dt><dd>{detail.created_by}</dd></div></dl>
        <h4>Plnění dodávky betonu</h4><p>{detail.confirmed_at?"Potvrzení zákazníkem zaznamenáno":"Bez zaznamenaného potvrzení"}</p><dl>{([["Objednáno",detail.fulfillment.ordered_m3],["Rezervováno",detail.fulfillment.reserved_m3],["Naloženo celkem",detail.fulfillment.loaded_m3],["Na cestě",detail.fulfillment.in_transit_m3],["Dodáno",detail.fulfillment.delivered_m3],["Zbývá dodat",detail.fulfillment.undelivered_m3]] as [string,string|null][]).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v===null?"Neznámé":Number(v).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" m³"}</dd></div>)}</dl><p>Otevřené jízdy: {detail.fulfillment.open_trips} · {detail.fulfillment.status==="complete"?"Objem betonu dodán, všechny jízdy ukončeny":"Plnění není uzavřeno"}</p>{detail.fulfillment.underallocated&&<p role="alert">Část potvrzeného objemu není přidělena k jízdám.</p>}<small>Stavy jízd a potvrzení se spravují v modulu Doprava. Pro změnu zobrazení obnovte data.</small>
        <h4>Položky podle uložené kalkulace</h4>{detail.calculation.lines.map(l=><div key={l.product_id} className="crm-line">{l.name} · {l.quantity} {l.unit==="m3"?"m³":l.unit} · {money(l.net)}</div>)}<p><strong>Celkem bez DPH: {money(detail.total)}</strong></p>
        <h4>Historie změn (posledních 100)</h4>{detail.history.map((h,i)=><details key={i}><summary>{h.actor} · {new Date(h.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {h.action==="order.created"?"Vytvoření":h.action==="order.confirmed"?"Potvrzení":h.action==="order.confirmation_withdrawn"?"Odvolání potvrzení":h.action==="order.delivery_changed"?"Změna údajů dodání":h.action==="order.legacy_draft_created"?"Převod ze starého plánovače":"Změna"}</summary><p>{h.reason}</p><pre style={{whiteSpace:"pre-wrap"}}>{JSON.stringify({před:h.before,po:h.after},null,2)}</pre></details>)}
      </>:<p>Vyberte objednávku.</p>}
    </article></div>
  </section>;
}
