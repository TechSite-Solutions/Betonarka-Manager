import {useEffect,useState,type FormEvent} from "react";
import {ProductionBatches} from "./ProductionBatches";
import {ActualMaterialCosts} from "./ActualMaterialCosts";
import {DirectCosts} from "./DirectCosts";
import {CostReview} from "./CostReview";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Order={id:string;customer_name:string;scheduled_local:string};
type Option={product_id:string;name:string;quantity_m3:string;recipe_id:string|null;recipe_version:number|null;job_id:string|null};
type Options={order_id:string;order_version:number;eligible:boolean;lines:Option[]};
type Job={id:string;order_id:string;product_name:string;sku:string;recipe_version:number;quantity_m3:string;produced_m3:string;remaining_m3:string;unmet_m3:string;closure_eligible:boolean;closure:{id:string;reason:string;author:string;created_at:string;planned_m3:string;produced_m3:string}|null;cancelled:boolean;version:number;reason:string;author:string;created_at:string;materials:{product_id:string;name:string;unit:string;quantity:string;remaining_reserved:string}[]};
type Material={product_id:string;name:string;sku:string;unit:string;known_stock:string;reserved:string;available:string|null;deficit:string|null;stock_complete:boolean;locations:number;unknown_locations:number};
const fmt=(n:string|null,u:string)=>n===null?"Neznámé":Number(n).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" "+(u==="m3"?"m³":u);
export function ProductionJobs({base,organization,plantId,isCurrent,canPlan,canRecord,canViewCosts,canViewDirectCosts,canRecordDirectCosts,canCorrect,canClose,canWaste,request}:{base:string;organization:string;plantId:string;isCurrent:boolean;canPlan:boolean;canRecord:boolean;canViewCosts:boolean;canViewDirectCosts:boolean;canRecordDirectCosts:boolean;canCorrect:boolean;canClose:boolean;canWaste:boolean;request:Request}){
  const [batchJob,setBatchJob]=useState("");
  const [costOrder,setCostOrder]=useState("");
  const [orders,setOrders]=useState<{orders:Order[];has_next:boolean}|null>(null);
  const [orderPage,setOrderPage]=useState(1);
  const [selected,setSelected]=useState<Order|null>(null);
  const [options,setOptions]=useState<Options|null>(null);
  const [draft,setDraft]=useState<{line:Option;orderVersion:number;reason:string;request_id:string}|null>(null);
  const [jobs,setJobs]=useState<{jobs:Job[];has_next:boolean}|null>(null);
  const [page,setPage]=useState(1);
  const [active,setActive]=useState(true);
  const [materials,setMaterials]=useState<Material[]|null>(null);
  const [cancellation,setCancellation]=useState<{job:Job;reason:string}|null>(null);
  const [closure,setClosure]=useState<{job:Job;reason:string;request_id:string;confirmed:boolean}|null>(null);
  const [revision,setRevision]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  useEffect(()=>{
    if(!isCurrent)return;
    let stop=false;setOrders(null);
    if(canPlan)request<{orders:Order[];has_next:boolean}>("/api/v1/organizations/"+organization+"/orders/?"+new URLSearchParams({plant:plantId,status:"planned",page:String(orderPage)})).then(v=>{if(!stop)setOrders(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Objednávky nelze načíst.");});
    return()=>{stop=true;};
  },[organization,plantId,orderPage,revision,canPlan,isCurrent]);
  useEffect(()=>{
    if(!isCurrent)return;
    let stop=false;setOptions(null);
    if(selected&&canPlan)request<Options>(base+"jobs/options/"+selected.id+"/").then(v=>{if(!stop)setOptions(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Položky nelze načíst.");});
    return()=>{stop=true;};
  },[base,selected?.id,revision,canPlan,isCurrent]);
  useEffect(()=>{
    if(!isCurrent)return;
    let stop=false;setJobs(null);
    request<{jobs:Job[];has_next:boolean}>(base+"jobs/?"+new URLSearchParams({page:String(page),active:active?"1":"0"})).then(v=>{if(!stop)setJobs(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Úkoly nelze načíst.");});
    return()=>{stop=true;};
  },[base,page,active,revision,isCurrent]);
  useEffect(()=>{
    if(!isCurrent)return;
    let stop=false;setMaterials(null);
    request<{materials:Material[]}>(base+"availability/").then(v=>{if(!stop)setMaterials(v.materials);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Dostupnost nelze načíst.");});
    return()=>{stop=true;};
  },[base,revision,isCurrent]);
  useEffect(()=>{if(!canClose)setClosure(null);},[canClose]);
  function refresh(){setDraft(null);setCancellation(null);setClosure(null);setError("");setNotice("");setRevision(n=>n+1);}
  async function reserve(e:FormEvent){
    e.preventDefault();if(!selected||!draft||!draft.line.recipe_id)return;
    setBusy(true);setError("");setNotice("");
    try{await request<Job>(base+"jobs/",{order_id:selected.id,order_version:draft.orderVersion,product_id:draft.line.product_id,recipe_id:draft.line.recipe_id,reason:draft.reason,request_id:draft.request_id});setDraft(null);setPage(1);setActive(true);setRevision(n=>n+1);setNotice("Výrobní úkol a rezervace byly vytvořeny.");}
    catch(e){setError(e instanceof Error?e.message:"Rezervaci nelze vytvořit.");}
    finally{setBusy(false);}
  }
  async function cancel(e:FormEvent){
    e.preventDefault();if(!cancellation)return;setBusy(true);setError("");setNotice("");
    try{await request<Job>(base+"jobs/"+cancellation.job.id+"/cancel/",{version:cancellation.job.version,reason:cancellation.reason});setCancellation(null);setRevision(n=>n+1);setNotice("Úkol byl zrušen a rezervace uvolněna.");}
    catch(e){setError(e instanceof Error?e.message:"Úkol nelze zrušit.");}
    finally{setBusy(false);}
  }
  async function closePartial(e:FormEvent){
    e.preventDefault();if(!closure||!closure.confirmed||!canClose)return;
    setBusy(true);setError("");setNotice("");
    try{await request<Job>(base+"jobs/"+closure.job.id+"/close/",{version:closure.job.version,reason:closure.reason,request_id:closure.request_id,confirm_partial:true});setClosure(null);setBatchJob("");setActive(false);setPage(1);setRevision(n=>n+1);setNotice("Výrobní úkol byl částečně uzavřen. Zbývající rezervace byly uvolněny.");}
    catch(e){setError(e instanceof Error?e.message:"Úkol nelze uzavřít.");}
    finally{setBusy(false);}
  }
  return <section className="crm-notes inventory">
    <header className="crm-header"><div><h3>Výrobní úkoly a rezervace</h3><p>Rezervace jsou plán, nikoli výdej materiálu nebo pokyn k výrobě.</p></div><button disabled={busy} onClick={refresh}>Obnovit</button></header>
    {error&&<p role="alert" className="crm-error">{error}</p>}{notice&&<p role="status">{notice}</p>}
    <h4>Dostupnost materiálů</h4>
    <div className="inventory-table"><table><thead><tr><th>Materiál</th><th>Evidovaná zásoba</th><th>Rezervováno</th><th>Volné pro další úkol</th><th>Nekryté rezervace</th></tr></thead><tbody>{materials?.map(m=><tr key={m.product_id}><td>{m.name}<small>{m.sku}</small></td><td>{fmt(m.known_stock,m.unit)}{!m.stock_complete&&<small>Neúplná evidence</small>}</td><td>{fmt(m.reserved,m.unit)}</td><td>{fmt(m.available,m.unit)}</td><td>{m.deficit===null?"Nelze určit":Number(m.deficit)>0?<strong role="alert">{fmt(m.deficit,m.unit)}</strong>:fmt(m.deficit,m.unit)}</td></tr>)}</tbody></table></div>
    <small>Součet v rámci betonárny. Skutečná inventura nebo výdej mohou snížit zásobu pod rezervace; takový nedostatek se zobrazí zde. Konkrétní silo zatím není rezervováno.</small>
    {canPlan&&<><h4>Nový výrobní úkol</h4><p>Vyberte naplánovanou objednávku před vypravením první jízdy.</p>
      {orders?.orders.map(o=><button type="button" className={"crm-person"+(selected?.id===o.id?" selected":"")} key={o.id} disabled={busy||!!closure} onClick={()=>{setSelected(o);setDraft(null);setCancellation(null);setError("");}}>{o.scheduled_local.replace("T"," ")} · {o.customer_name}</button>)}
      <div className="crm-pages"><button disabled={busy||!!closure||orderPage<=1} onClick={()=>setOrderPage(n=>n-1)}>Předchozí</button><span>{orderPage}</span><button disabled={busy||!!closure||!orders?.has_next} onClick={()=>setOrderPage(n=>n+1)}>Další</button></div>
      {options&&options.order_id===selected?.id&&<><h4>{selected.customer_name}</h4>{!options.eligible&&<p>Objednávka již není způsobilá pro nový úkol.</p>}{options.lines.map(l=><div key={l.product_id} className="crm-line"><span>{l.name} · {fmt(l.quantity_m3,"m3")} · {l.recipe_version===null?"Chybí receptura":"Receptura v"+l.recipe_version}</span>{l.job_id?<small>Výrobní úkol již existuje</small>:<button disabled={busy||!!closure||!options.eligible||!l.recipe_id} onClick={()=>{setDraft({line:l,orderVersion:options.order_version,reason:"",request_id:crypto.randomUUID()});setCancellation(null);setError("");}}>Rezervovat materiál</button>}</div>)}</>}
      {draft&&<form className="crm-form" onSubmit={reserve}><h4>{draft.line.name} · {fmt(draft.line.quantity_m3,"m3")} · receptura v{draft.line.recipe_version}</h4><label>Důvod rezervace<input required maxLength={500} disabled={busy} value={draft.reason} onChange={e=>setDraft({...draft,reason:e.target.value,request_id:crypto.randomUUID()})}/></label><p>Rezervuje se celý objem položky. Server znovu ověří verze a dostupnost všech materiálů.</p><button disabled={busy}>Potvrdit rezervaci</button><button type="button" disabled={busy} onClick={()=>setDraft(null)}>Zpět</button></form>}
    </>}
    <h4>Výrobní úkoly</h4><label className="crm-inline"><input type="checkbox" checked={active} disabled={busy||!!closure} onChange={e=>{setActive(e.target.checked);setPage(1);setCancellation(null);}}/> Pouze aktivní</label>
    {jobs?.jobs.map(j=><details key={j.id}><summary>{j.product_name} · {fmt(j.quantity_m3,"m3")} · v{j.recipe_version} · {j.cancelled?"Zrušeno":j.closure?"Částečně uzavřeno":Number(j.remaining_m3)===0?"Vyrobeno":Number(j.produced_m3)>0?"Částečně vyrobeno":"Rezervováno"}</summary><p>Objednávka: {j.order_id}</p><p>Vyrobeno: {fmt(j.produced_m3,"m3")} / {fmt(j.quantity_m3,"m3")} · Zbývá vyrobit: {fmt(j.remaining_m3,"m3")}</p>{j.closure&&<p role="status">Nesplněný plán: {fmt(j.unmet_m3,"m3")} · {j.closure.author} · {new Date(j.closure.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {j.closure.reason}</p>}{canClose&&j.closure_eligible&&!closure&&<button type="button" disabled={busy} onClick={()=>{setDraft(null);setCancellation(null);setBatchJob("");setCostOrder("");setNotice("");setClosure({job:j,reason:"",request_id:crypto.randomUUID(),confirmed:false});setError("");}}>Uzavřít částečně vyrobený úkol</button>}<button type="button" disabled={busy||!!closure} onClick={()=>setBatchJob(j.id)}>Výrobní dávky</button>{(canViewCosts||canViewDirectCosts)&&<button type="button" disabled={busy||!!closure} onClick={()=>setCostOrder(j.order_id)}>Náklady zakázky</button>}<p>{j.author} · {new Date(j.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {j.reason}</p>{j.materials.map(m=><div key={m.product_id}>{m.name} · {fmt(m.quantity,m.unit)}</div>)}{canPlan&&!closure&&!j.cancelled&&Number(j.produced_m3)===0&&<button disabled={busy} onClick={()=>{setDraft(null);setCancellation({job:j,reason:""});setError("");}}>Uvolnit rezervaci</button>}</details>)}
    {jobs&&!jobs.jobs.length&&<p>Žádné úkoly.</p>}
    {batchJob&&<><button type="button" onClick={()=>setBatchJob("")}>Skrýt výrobní dávky</button><ProductionBatches key={batchJob} base={base} jobId={batchJob} canRecord={canRecord} canCorrect={canCorrect} canWaste={canWaste} request={request} onChanged={()=>setRevision(n=>n+1)}/></>}
    {(canViewCosts||canViewDirectCosts)&&costOrder&&<><button type="button" onClick={()=>setCostOrder("")}>Skrýt náklady</button>{canViewCosts&&canViewDirectCosts&&<CostReview key={"review-"+costOrder} base={base} orderId={costOrder} revision={revision} request={request}/>}{canViewCosts&&<ActualMaterialCosts key={costOrder} base={base} orderId={costOrder} revision={revision} request={request}/>}{canViewDirectCosts&&<DirectCosts key={costOrder} base={base} orderId={costOrder} revision={revision} canRecord={canRecordDirectCosts} request={request} onChanged={()=>setRevision(n=>n+1)}/>}</>}
    {closure&&canClose&&<form className="crm-form" onSubmit={closePartial}><h4>Částečně uzavřít · {closure.job.product_name}</h4><p>Objednávka: {closure.job.order_id} · Úkol: {closure.job.id}</p><p>Plán {fmt(closure.job.quantity_m3,"m3")} · skutečnost {fmt(closure.job.produced_m3,"m3")} · nesplněno {fmt(closure.job.unmet_m3,"m3")}</p><p>Uvolněné plánovací rezervace:</p>{closure.job.materials.map(m=><div key={m.product_id}>{m.name} · {fmt(m.remaining_reserved,m.unit)}</div>)}<p>Fyzické zásoby ani náklady se nemění. Objednávka nebude automaticky potvrzena ani dodána; další vypořádání je nutné.</p><label>Důvod<input required maxLength={500} disabled={busy} value={closure.reason} onChange={e=>setClosure({...closure,reason:e.target.value,request_id:crypto.randomUUID()})}/></label><label className="crm-inline"><input type="checkbox" required disabled={busy} checked={closure.confirmed} onChange={e=>setClosure({...closure,confirmed:e.target.checked})}/> Potvrzuji ukončení zbývající výroby.</label><button disabled={busy||!closure.confirmed}>Potvrdit částečné uzavření</button><button type="button" disabled={busy} onClick={()=>setClosure(null)}>Zpět</button></form>}
    {cancellation&&canPlan&&<form className="crm-form" onSubmit={cancel}><h4>Zrušit úkol · {cancellation.job.product_name}</h4><label>Důvod<input required maxLength={500} disabled={busy} value={cancellation.reason} onChange={e=>setCancellation({...cancellation,reason:e.target.value})}/></label><p>Uvolní se rezervace, fyzická zásoba se nezmění. Historie zůstane zachována.</p><button disabled={busy}>Potvrdit zrušení</button><button type="button" disabled={busy} onClick={()=>setCancellation(null)}>Zpět</button></form>}
    <div className="crm-pages"><button disabled={busy||!!closure||page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button disabled={busy||!!closure||!jobs?.has_next} onClick={()=>setPage(n=>n+1)}>Další</button></div>
  </section>;
}
