import {useEffect,useState,type FormEvent} from "react";
import "./customers.css";
import {WeekBoard, type OrderMoveProposal, type PlannerView} from "./WeekBoard";
import {OrderEditor} from "./OrderEditor";
import {RepeatCalculation} from "./RepeatCalculation";
import {LegacyPreview} from "./LegacyPreview";
import {PlannerDialog} from "./PlannerDialog";
import {DispatchOrderForm} from "./DispatchOrderForm";
import {type DispatchFieldsValue, type PumpConfirmation, pumpConfirmationLabels, pumpLabels} from "./DispatchFields";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Plant={id:string;name:string;timezone?:string};
type Calc={id:string;customer_name:string;total:string;created_at:string};
type CalcDetail={id:string;snapshot:{customer_id:string;customer_name:string;customer_code:string;total:string}};
type Customer={sites:{id:string;name:string;address:string}[];contacts:{id:string;name:string;phone:string}[];name:string;phone:string};
type Order={id:string;version:number;status:string;scheduled_local:string;timezone:string;plant_name:string;plant_id:string;customer_name:string;customer_code:string;total:string;created_by:string;pump_confirmation:PumpConfirmation;dispatch_summary?:{address:string;items:string[]}};
type HistorySnapshot = {
  status?:string; scheduled_at?:string; confirmed_at?:string|null; pump_confirmation?:PumpConfirmation;
  changed_delivery_fields?:string[]; delivery_values?:Record<string,string|number|boolean|null>;
};
type OrderHistoryEntry = {
  action:string; actor:string; created_at:string; before:HistorySnapshot; after:HistorySnapshot;
};
type Detail=Order&{legacy_origin:{id:string;namespace:string;source_key:string;source_label:string|null;source_registered:boolean;author:string;created_at:string}|null;confirmed_at:string|null;fulfillment:{status:string;ordered_m3:string|null;reserved_m3:string;loaded_m3:string;in_transit_m3:string;delivered_m3:string;undelivered_m3:string|null;open_trips:number;underallocated:boolean};delivery:Partial<DispatchFieldsValue>&{address:string;site_name:string;contact_name:string;phone:string;email:string};calculation:{lines:{product_id:string;name:string;quantity:string;unit:string;net:string;category?:string|null}[];total:string};history:OrderHistoryEntry[]};
type Page={orders:Order[];page:number;has_next:boolean};
const statuses:Record<string,string>={draft:"Rozpracováno",planned:"Interně naplánováno",cancelled:"Zrušeno"};
const money=(s:string)=>s.replace(".",",")+" Kč";
const historyScheduleFormat=new Intl.DateTimeFormat("cs-CZ",{
  timeZone:"Europe/Prague",day:"numeric",month:"numeric",year:"numeric",hour:"2-digit",minute:"2-digit",
});

const deliveryHistoryLabels = new Map([
  ["site_id","stavba"], ["site_name","stavba"], ["address","adresa stavby"],
  ["contact_id","kontaktní osoba"], ["contact_name","kontaktní osoba"], ["phone","telefon"], ["email","e-mail"],
  ["fraction","frakce"], ["pump_type","typ čerpadla"], ["pump_length","délka ramene čerpadla"], ["notes","poznámka k dodání"], ["pump_notes","poznámka k čerpadlu"], ["winter_mix","zimní režim"],
]);

function historySummary({action,before,after}:OrderHistoryEntry) {
  switch(action) {
    case "order.created": return "Objednávka vytvořena";
    case "order.confirmed": return "Potvrzení od zákazníka zaznamenáno";
    case "order.confirmation_withdrawn": return "Potvrzení objednávky odvoláno";
    case "order.pump_confirmed": return "Zaznamenáno potvrzení čerpadla od dodavatele";
    case "order.pump_confirmation_withdrawn": return "Potvrzení čerpadla odvoláno";
    case "order.legacy_draft_created": return "Objednávka převedena ze starého plánovače";
    case "order.delivery_changed": {
      const fields=Array.isArray(after.changed_delivery_fields)?after.changed_delivery_fields:[];
      const labels=new Set(fields.map(field=>deliveryHistoryLabels.get(field)).filter(Boolean));
      return labels.size?"Změna údajů dodání: "+[...labels].join(", "):"Změna údajů dodání";
    }
    case "order.changed": {
      const changes:string[]=[];
      if(before.status!==after.status) {
        const status=typeof after.status==="string"&&Object.hasOwn(statuses,after.status)?statuses[after.status]:null;
        changes.push(after.status==="cancelled"?"Objednávka zrušena":
          status?"Stav objednávky změněn na „"+status+"“":"Stav objednávky změněn");
      }
      if(before.scheduled_at!==after.scheduled_at)changes.push("Změněn termín dodávky");
      return changes.join(" · ")||"Objednávka upravena";
    }
    default: return "Změna objednávky";
  }
}

function deliveryHistoryValue(field:string,value:string|number|boolean|null|undefined) {
  if(field==="winter_mix"&&typeof value==="boolean")return value?"Zapnuto":"Vypnuto";
  if(value===null||value==="")return "Neuvedeno";
  if(field==="pump_type"&&typeof value==="string"&&Object.hasOwn(pumpLabels,value))return pumpLabels[value];
  if(field==="pump_length"&&typeof value==="number")return value.toLocaleString("cs-CZ")+" m";
  if(field==="fraction"&&typeof value==="string")return value;
  return undefined;
}

function scheduleHistoryValue(value:string|undefined) {
  if(!value)return undefined;
  const time=new Date(value);
  return Number.isNaN(time.valueOf())?undefined:historyScheduleFormat.format(time);
}

function OrderHistoryChanges({entry}:{entry:OrderHistoryEntry}) {
  const {action,before,after}=entry;
  const changes:{label:string;previous:string;next:string}[]=[];
  let missingDeliveryValues=false;
  function compare(label:string,previous?:string,next?:string) {
    if(previous&&next&&previous!==next)changes.push({label,previous,next});
  }

  if(action==="order.changed") {
    compare("Stav objednávky",before.status&&statuses[before.status],after.status&&statuses[after.status]);
    compare("Termín dodávky",scheduleHistoryValue(before.scheduled_at),scheduleHistoryValue(after.scheduled_at));
  }
  if(action==="order.confirmed"||action==="order.confirmation_withdrawn") {
    compare("Potvrzení zákazníkem",before.confirmed_at?"Potvrzeno":"Bez potvrzení",after.confirmed_at?"Potvrzeno":"Bez potvrzení");
  }
  if(action==="order.delivery_changed") {
    for(const field of ["fraction","pump_type","pump_length","winter_mix"]) {
      if(!after.changed_delivery_fields?.includes(field))continue;
      const previous=deliveryHistoryValue(field,before.delivery_values?.[field]);
      const next=deliveryHistoryValue(field,after.delivery_values?.[field]);
      if(previous===undefined||next===undefined)missingDeliveryValues=true;
      compare(deliveryHistoryLabels.get(field)!,previous,next);
    }
  }

  if(before.pump_confirmation&&after.pump_confirmation) {
    compare("Potvrzení čerpadla",pumpConfirmationLabels[before.pump_confirmation],pumpConfirmationLabels[after.pump_confirmation]);
  }

  return <>
    {!!changes.length&&<dl className="planner-order-changes">
      {changes.map(({label,previous,next})=><div key={label}>
        <dt>{label}</dt>
        <dd>{previous} <span aria-label="změněno na">→</span> <strong>{next}</strong></dd>
      </div>)}
    </dl>}
    {missingDeliveryValues&&<small>Hodnoty před a po změně nebyly zaznamenány.</small>}
  </>;
}

export function Orders({organization,plants,permissions,canCreate,dispatchEnabled,plannerView,revision,onRefresh,request}:{
  organization:string;plants:Plant[];permissions:string[];canCreate:boolean;dispatchEnabled:boolean;
  plannerView?:PlannerView;revision:number;onRefresh:()=>void;request:Request;
}){
  const base="/api/v1/organizations/"+organization+"/";
  const endpoint=base+"orders/";
  const write=permissions.includes("orders.write");
  const plan=permissions.includes("orders.plan");
  const canConfirmPump=permissions.includes("orders.confirm");
  const [filter,setFilter]=useState("");
  const [query,setQuery]=useState("");
  const [search,setSearch]=useState("");
  const [statusFilter,setStatusFilter]=useState("");
  const [page,setPage]=useState(1);
  const [rows,setRows]=useState<Page|null>(null);
  const [selected,setSelected]=useState("");
  const [detail,setDetail]=useState<Detail|null>(null);
  const [focusDay,setFocusDay]=useState<{date:string}>();
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [creating,setCreating]=useState<"quick"|"calculation"|false>(false);
  const [calcPage,setCalcPage]=useState(1);
  const [calcs,setCalcs]=useState<{calculations:Calc[];has_next:boolean}|null>(null);
  const [calc,setCalc]=useState<CalcDetail|null>(null);
  const [customer,setCustomer]=useState<Customer|null>(null);
  const [plant,setPlant]=useState("");
  const [when,setWhen]=useState("");
  const [site,setSite]=useState("");
  const [contact,setContact]=useState("");
  const [address,setAddress]=useState("");
  const [editing,setEditing]=useState<"order"|"schedule"|null>(null);
  const [moveProposal,setMoveProposal]=useState<OrderMoveProposal|null>(null);
  const [repeating,setRepeating]=useState(false);
  const deliveryWrite=write&&permissions.includes("orders.delivery.write");
  function openOrder(id: string, move = false, proposal:OrderMoveProposal|null=null) {
    if (busy) return;
    setRepeating(false); setSelected(id); setCreating(false);
    setMoveProposal(proposal); setEditing(move?"schedule":null); setError("");
  }
  function closeOrder() {
    setCreating(false); setSelected(""); setRepeating(false);
    setMoveProposal(null); setEditing(null); setError("");
  }
  function createFromBoard(id: string, local: string) {
    if (!busy) begin("quick", id, local);
  }
  function selectCreated(order: Pick<Detail,"id"|"scheduled_local">) {
    setCreating(false); setCalc(null); setCustomer(null); setSelected(order.id); onRefresh();
    if(plannerView)setFocusDay({date:order.scheduled_local.slice(0,10)});
  }
  useEffect(() => {
    const timer = window.setTimeout(() => {setSearch(query.trim());setPage(1);}, 200);
    return () => window.clearTimeout(timer);
  }, [query]);

  useEffect(()=>{
    let cancelled=false;setRows(null);
    request<Page>(endpoint+"?"+new URLSearchParams({plant:filter,status:statusFilter,q:search,page:String(page)})).then(v=>{if(!cancelled)setRows(v);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Objednávky nelze načíst.");});
    return()=>{cancelled=true;};
  },[endpoint,filter,statusFilter,search,page,revision]);
  useEffect(()=>{
    let cancelled=false;setDetail(null);
    if(selected)request<Detail>(endpoint+selected+"/").then(v=>{if(!cancelled)setDetail(v);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Objednávku nelze načíst.");});
    return()=>{cancelled=true;};
  },[endpoint,selected,revision]);
  useEffect(()=>{
    let cancelled=false;
    if(creating==="calculation"&&canCreate)request<{calculations:Calc[];has_next:boolean}>(base+"calculations/?page="+calcPage).then(v=>{if(!cancelled)setCalcs(v);})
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
    try{const result=await request<Detail>(endpoint,{calculation_id:calc.id,plant_id:plant,scheduled_local:when,site_id:site||null,contact_id:contact||null,address});selectCreated(result);}
    catch(e){setError(e instanceof Error?e.message:"Objednávku nelze vytvořit.");}
    finally{setBusy(false);}
  }
  function begin(mode: "quick" | "calculation" = "quick", id = plants[0]?.id ?? "", local = ""){
    closeOrder(); setCreating(mode); setCalc(null); setCustomer(null); setCalcPage(1);
    setCalcs(null); setPlant(id); setWhen(local); setSite(""); setContact(""); setAddress("");
  }
  const openDetail = detail?.id === selected ? detail : null;
  const canEdit = !!openDetail && write && openDetail.status !== "cancelled" && !openDetail.confirmed_at
    && (openDetail.status !== "planned" || plan);
  const staleDrop=!!openDetail&&!!moveProposal&&(!canEdit||moveProposal.version!==openDetail.version);
  const title=creating?"Nová objednávka betonu":moveProposal?"Potvrdit přesun objednávky":
    editing&&canEdit?(editing==="schedule"?"Rychlý přesun objednávky":"Upravit objednávku betonu"):
      "Objednávka betonu · zobrazení";
  function onEdited(updated:Detail){
    setMoveProposal(null);setEditing(null);setDetail(updated);onRefresh();
    if(plannerView&&updated.scheduled_local!==openDetail?.scheduled_local)
      setFocusDay({date:updated.scheduled_local.slice(0,10)});
  }
  async function setPumpConfirmation(order:Detail,confirmed:boolean){
    if(busy)return;
    setBusy(true);setError("");
    try {
      onEdited(await request<Detail>(endpoint+order.id+"/",{action:"confirm_pump",version:order.version,confirmed}));
    } catch(e) {setError(e instanceof Error?e.message:"Potvrzení čerpadla nelze uložit.");}
    finally {setBusy(false);}
  }
  return <>
    {dispatchEnabled && <div className="dispatch-route" hidden={!plannerView}>
      <WeekBoard key={organization} organization={organization} plants={plants} permissions={permissions}
        canCreate={canCreate} request={request} revision={revision} view={plannerView} focusDay={focusDay} onOpen={openOrder} onDropOrder={(id,proposal)=>openOrder(id,true,proposal)} onCreate={createFromBoard}/>
    </div>}
    <section className="crm orders-route" hidden={!!plannerView}>
      <header className="crm-header"><div><h2>Objednávky</h2><p>Objednávky betonu a termíny dodávek</p></div>
        {write&&canCreate&&<button type="button" className="orders-new" disabled={busy||!plants.length}
          onClick={()=>begin("quick",filter || plants[0]?.id)}>+ Nová objednávka</button>}</header>
      {error&&!creating&&!selected&&<p role="alert" className="crm-error">{error}</p>}
      <aside className="crm-directory orders-directory">
        <div className="orders-filters">
          <label>Hledat objednávky<input type="search" maxLength={200} value={query} placeholder="Zákazník, telefon, beton, adresa…"
            onChange={event=>setQuery(event.target.value)} /></label>
          <label>Betonárna<select value={filter} onChange={e=>{setFilter(e.target.value);setPage(1);}}><option value="">Všechny dostupné</option>{plants.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
          <label>Stav<select value={statusFilter} onChange={e=>{setStatusFilter(e.target.value);setPage(1);}}><option value="">Všechny stavy</option>{Object.entries(statuses).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
        </div>
        {rows===null?<p role="status">Načítání objednávek…</p>:!rows.orders.length?<p className="orders-empty">Žádné objednávky.</p>:
          <div className="orders-list-grid">{rows.orders.map(order=><button type="button"
            className={"crm-person orders-list-card "+order.status} key={order.id} disabled={busy} onClick={()=>openOrder(order.id)}>
            <span className="orders-list-meta">{order.scheduled_local.replace("T"," · ")} <small>{statuses[order.status]}</small></span>
            <strong>{order.customer_name}</strong>
            <span>{order.dispatch_summary?.items.join(" · ")}</span>
            {order.pump_confirmation==="pending"&&<small className="pump-state-label">Čerpadlo čeká na potvrzení</small>}
            <small>{[order.dispatch_summary?.address, order.plant_name].filter(Boolean).join(" · ")}</small>
          </button>)}</div>}
        {(page>1||rows?.has_next)&&<div className="crm-pages"><button disabled={page<=1||busy} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button disabled={!rows?.has_next||busy} onClick={()=>setPage(n=>n+1)}>Další</button></div>}
      </aside>
      {write&&canCreate&&<LegacyPreview key={organization} base={base} plants={plants} request={request}
        canImport={permissions.includes("orders.legacy_import")} canManageSources={permissions.includes("orders.legacy_sources.manage")}/>}
    </section>
    {(creating||selected) && <PlannerDialog title={title} busy={busy} onClose={closeOrder}>
    <article className="crm-card" id="erp-order-detail">
      {error&&<p role="alert" className="crm-error">{error}</p>}
      {creating&&canCreate&&write&&<>
        <div className="planner-view-toolbar">
          {creating==="quick" ? <button type="button" className="planner-secondary" disabled={busy}
            onClick={()=>{setCreating("calculation");setError("");}}>Použít uloženou kalkulaci</button> :
            <button type="button" className="planner-secondary" disabled={busy} onClick={()=>{setCreating("quick");setError("");}}>Zadat novou dodávku</button>}
        </div>
        {creating==="quick" && <DispatchOrderForm base={base} plants={plants} initialPlant={plant} initialWhen={when}
          request={request} busy={busy} onBusy={setBusy} onClose={closeOrder} onSaved={selectCreated} />}
      </>}
      {creating==="calculation"&&canCreate&&write?<form onSubmit={create} className="crm-form">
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
        <button type="button" disabled={busy} onClick={closeOrder}>Zrušit</button>
      </form>:staleDrop?<><p role="alert" className="crm-error">Objednávka se mezitím změnila. Přesun opakujte po obnovení plánu.</p>
        <div className="planner-dialog-actions"><button type="button" onClick={()=>{closeOrder();onRefresh();}}>Obnovit plán</button></div></>:
        openDetail&&detail?editing&&canEdit?<OrderEditor
        key={detail.id+editing} url={endpoint+detail.id+"/"} order={detail} canEditDelivery={deliveryWrite&&editing==="order"}
        canPlan={plan} quick={editing==="schedule"} moveTo={moveProposal?.when}
        moveDetails={editing==="schedule"?{
          concrete:detail.calculation.lines.filter(line=>line.category==="concrete"||(!line.category&&line.unit==="m3"))
            .map(line=>line.name).join(" · ")||"Neuvedeno",
          quantity:detail.fulfillment.ordered_m3===null?"Neuvedeno":Number(detail.fulfillment.ordered_m3).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" m³",
          pump:[pumpLabels[detail.delivery.pump_type??"none"],detail.delivery.pump_length&&detail.delivery.pump_length+" m"].filter(Boolean).join(" · "),
        }:undefined}
        request={request} onBusy={setBusy} onClose={moveProposal?closeOrder:()=>setEditing(null)} onSaved={onEdited} />:<>
        <header className="crm-header">
          <div><h3>{detail.customer_name}</h3><p>{detail.customer_code} · {statuses[detail.status]}</p></div>
          {canEdit&&!repeating&&<div className="order-header-actions">
            <button type="button" disabled={busy} onClick={()=>{setEditing("schedule");setError("");}}>Rychlý přesun</button>
            <button type="button" className="erp-button-primary" disabled={busy}
              onClick={()=>{setEditing("order");setError("");}}>Upravit</button>
          </div>}
        </header>
        {detail.legacy_origin&&<section className="crm-notes"><h4>Původ převedené objednávky</h4><p>Zdroj: {detail.legacy_origin.source_label??"Dřívější zdroj čeká na registraci"}</p><p>Převedl/a: {detail.legacy_origin.author} · {new Date(detail.legacy_origin.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</p><p>Zrušení objednávky zachová její původ a neumožní opakovaný import stejného řádku.</p><details><summary>Identifikátory pro kontrolu původu</summary><p>Zdroj: {detail.legacy_origin.namespace}</p><p style={{overflowWrap:"anywhere"}}>Otisk původního řádku: {detail.legacy_origin.source_key}</p></details></section>}
        {repeating&&write&&canCreate&&<RepeatCalculation key={detail.id} base={base} orderId={detail.id} request={request} onBusy={setBusy} onClose={()=>setRepeating(false)} onSaved={async id=>{begin("calculation");await pick(id);}}/>}
        {!repeating&&<p className="planner-note">Režim zobrazení</p>}
        <fieldset disabled className="planner-view-fields">
          <label>Zákazník<input value={detail.customer_name} readOnly /></label>
          <div className="planner-field-row">
            <label>Datum a čas dodávky<input value={detail.scheduled_local.replace("T"," · ")} readOnly /></label>
            <label>Betonárna<input value={detail.plant_name} readOnly /></label>
          </div>
          <div className="planner-field-row">
            <label>Třída betonu / Beton<input value={detail.calculation.lines.map(line=>line.name).join(" · ")} readOnly /></label>
            <label>Množství (m³)<input value={detail.fulfillment.ordered_m3??"Neuvedeno"} readOnly /></label>
          </div>
          {(detail.delivery.fraction || detail.delivery.pump_type) && <div className="planner-field-row">
            <label>Frakce<input value={detail.delivery.fraction || "Nevybráno"} readOnly /></label>
            <label>Čerpadlo<input value={[pumpLabels[detail.delivery.pump_type??"none"],
              detail.delivery.pump_length && detail.delivery.pump_length+" m"].filter(Boolean).join(" · ")} readOnly /></label>
          </div>}
          {detail.delivery.pump_notes&&<label>Poznámka k čerpadlu<textarea rows={2} value={detail.delivery.pump_notes} readOnly /></label>}
          <label>Adresa stavby<textarea rows={2} value={detail.delivery.address} readOnly /></label>
          <div className="planner-field-row">
            <label>Kontaktní osoba<input value={detail.delivery.contact_name} readOnly /></label>
            <label>Telefon<input value={detail.delivery.phone} readOnly /></label>
          </div>
          <label>E-mail<input value={detail.delivery.email} readOnly /></label>
          {detail.delivery.notes&&<label>Poznámka (obsluha / řidič)<textarea rows={2} value={detail.delivery.notes} readOnly /></label>}
        </fieldset>
        {!repeating&&detail.delivery.winter_mix&&<p className="planner-note">Zimní režim</p>}
        {!repeating&&detail.pump_confirmation!=="not_required"&&<section aria-label="Potvrzení čerpadla"
          className={"pump-state pump-state-"+detail.pump_confirmation}>
          <div><strong>Čerpadlo od dodavatele</strong>
            <p role="status">{pumpConfirmationLabels[detail.pump_confirmation]}</p>
          </div>
          {canConfirmPump&&<button type="button" disabled={busy}
            onClick={()=>void setPumpConfirmation(detail,detail.pump_confirmation==="pending")}>
            {detail.pump_confirmation==="pending"?"Zapsat potvrzení od dodavatele":"Odvolat potvrzení čerpadla"}
          </button>}
        </section>}
        {write&&canCreate&&!repeating&&<details className="planner-order-more">
          <summary>Další akce</summary>
          <button type="button" disabled={busy} onClick={()=>setRepeating(true)}>Připravit opakovanou objednávku</button>
        </details>}
        <details className="planner-order-more"><summary>Plnění, cena a historie</summary>
        <h4>Plnění dodávky betonu</h4><p>{detail.confirmed_at?"Potvrzení zákazníkem zaznamenáno":"Bez zaznamenaného potvrzení"}</p><dl>{([["Objednáno",detail.fulfillment.ordered_m3],["Rezervováno",detail.fulfillment.reserved_m3],["Naloženo celkem",detail.fulfillment.loaded_m3],["Na cestě",detail.fulfillment.in_transit_m3],["Dodáno",detail.fulfillment.delivered_m3],["Zbývá dodat",detail.fulfillment.undelivered_m3]] as [string,string|null][]).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v===null?"Neznámé":Number(v).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" m³"}</dd></div>)}</dl><p>Otevřené jízdy: {detail.fulfillment.open_trips} · {detail.fulfillment.status==="complete"?"Objem betonu dodán, všechny jízdy ukončeny":"Plnění není uzavřeno"}</p>{detail.fulfillment.underallocated&&<p role="alert">Část potvrzeného objemu není přidělena k jízdám.</p>}<small>Stavy jízd a potvrzení se spravují v modulu Doprava. Pro změnu zobrazení obnovte data.</small>
        <h4>Položky podle uložené kalkulace</h4>{detail.calculation.lines.map(l=><div key={l.product_id} className="crm-line">{l.name} · {l.quantity} {l.unit==="m3"?"m³":l.unit} · {money(l.net)}</div>)}<p><strong>Celkem bez DPH: {money(detail.total)}</strong></p>
        <section aria-labelledby="erp-order-history">
          <h4 id="erp-order-history">Historie změn</h4>
          {detail.history.length ? <ol className="planner-order-history">
            {detail.history.map((entry,index)=><li key={index}>
              <strong>{historySummary(entry)}</strong>
              <small><time dateTime={entry.created_at}>
                {new Date(entry.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}
              </time> · {entry.actor}</small>
              <OrderHistoryChanges entry={entry} />
            </li>)}
          </ol> : <p>Zatím žádné změny.</p>}
        </section>
        </details>
        <div className="planner-dialog-actions"><button type="button" disabled={busy} onClick={closeOrder}>Zavřít</button></div>
      </>:!creating&&!error&&<p role="status">Načítání objednávky…</p>}
    </article></PlannerDialog>}
  </>;
}
