import {useEffect,useState,type FormEvent} from "react";
import "./customers.css";
import "./inventory.css";
import {ProductionJobs} from "./ProductionJobs";
import {RawWaste} from "./RawWaste";
import {ProductionCosts} from "./ProductionCosts";
import {AllocationPreview} from "./AllocationPreview";
import {SharedCosts} from "./SharedCosts";
import {ZemanHistory} from "./ZemanHistory";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Plant={id:string;name:string;timezone?:string};
type Product={id:string;name:string;sku:string;unit:string};
type Ingredient={product_id:string;name:string;sku:string;unit:string;per_m3:string};
type Recipe={id:string;version:number;active:boolean;ingredients:Ingredient[];reason:string;author:string;created_at:string};
type History={current:Recipe|null;history:Recipe[];has_next:boolean};
type Demand={from:string;until_exclusive:string;order_count:number;complete:boolean;unknown_lines:number;products:{product_id:string;name:string;m3:string;recipe_version:number|null}[];missing_recipes:{product_id:string;name:string;m3:string}[];materials:{product_id:string;name:string;sku:string;unit:string;required:string;known_stock:string;shortage:string|null;unknown_locations:number;locations:number;stock_complete:boolean}[]};
const unit=(u:string)=>u==="m3"?"m³":u;
const fmt=(n:string|null,u:string)=>n===null?"Neznámé":Number(n).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" "+unit(u);
function Picker({base,kind,request,disabled,onSelect}:{base:string;kind:string;request:Request;disabled:boolean;onSelect:(p:Product)=>void}){
  const [q,setQ]=useState("");
  const [page,setPage]=useState(1);
  const [data,setData]=useState<{products:Product[];has_next:boolean}|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stop=false;setData(null);setError("");
    request<{products:Product[];has_next:boolean}>(base+"products/?"+new URLSearchParams({kind,q,page:String(page)})).then(v=>{if(!stop)setData(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Produkty nelze načíst.");});
    return()=>{stop=true;};
  },[base,kind,q,page]);
  return <div><label>{kind==="output"?"Vyhledat beton":"Vyhledat materiál"}<input type="search" disabled={disabled} value={q} onChange={e=>{setQ(e.target.value);setPage(1);}}/></label>{error&&<p role="alert">{error}</p>}
    {data?.products.map(p=><button type="button" className="crm-person" key={p.id} disabled={disabled} onClick={()=>onSelect(p)}>{p.sku} · {p.name} · {unit(p.unit)}</button>)}
    {data&&!data.products.length&&<p>Žádné produkty.</p>}
    <div className="crm-pages"><button type="button" disabled={disabled||page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button type="button" disabled={disabled||!data?.has_next} onClick={()=>setPage(n=>n+1)}>Další</button></div>
  </div>;
}
function RecipeEditor({base,product,manage,request,onChanged}:{base:string;product:Product;manage:boolean;request:Request;onChanged:()=>void}){
  const url=base+"recipes/"+product.id+"/";
  const [history,setHistory]=useState<History|null>(null);
  const [page,setPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [draft,setDraft]=useState<{version:number;active:boolean;ingredients:Ingredient[]}|null>(null);
  const [reason,setReason]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stop=false;setHistory(null);
    request<History>(url+"?page="+page).then(v=>{if(!stop)setHistory(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Recepturu nelze načíst.");});
    return()=>{stop=true;};
  },[url,page,revision]);
  function begin(active:boolean){if(!history)return;setDraft({version:history.current?.version??0,active,ingredients:active?(history.current?.ingredients??[]).map(x=>({...x})):[]});setReason("");setError("");}
  async function save(e:FormEvent){
    e.preventDefault();if(!draft)return;setBusy(true);setError("");
    try{await request(url,{version:draft.version,active:draft.active,ingredients:draft.ingredients.map(x=>({product_id:x.product_id,per_m3:x.per_m3})),reason});setDraft(null);setPage(1);setRevision(n=>n+1);onChanged();}
    catch(e){setError(e instanceof Error?e.message:"Recepturu nelze uložit.");}
    finally{setBusy(false);}
  }
  return <section><h3>{product.name} · {product.sku}</h3>{error&&<p role="alert" className="crm-error">{error}</p>}
    {history&&<><p>{history.current?("Verze "+history.current.version+" · "+(history.current.active?"Platná pro plánování":"Zrušená")):"Receptura dosud není zadána."}</p>
    {history.current?.active&&history.current.ingredients.map(i=><div key={i.product_id}>{i.name} · {fmt(i.per_m3,i.unit)} / m³</div>)}
    {manage&&!draft&&<><button disabled={busy} onClick={()=>begin(true)}>+ Nová verze</button> {history.current?.active&&<button disabled={busy} onClick={()=>begin(false)}>Zrušit platnost</button>}</>}
    </>}
    {draft&&manage&&<form className="crm-form" onSubmit={save}><h4>{draft.active?"Nová verze receptury":"Zrušení platnosti receptury"}</h4>
      {draft.active&&<><Picker base={base} kind="material" request={request} disabled={busy||draft.ingredients.length>=30} onSelect={p=>{if(!draft.ingredients.some(i=>i.product_id===p.id))setDraft({...draft,ingredients:[...draft.ingredients,{product_id:p.id,name:p.name,sku:p.sku,unit:p.unit,per_m3:""}]});}}/>
      {draft.ingredients.map(i=><div className="crm-line" key={i.product_id}><label>{i.name} ({unit(i.unit)} / m³ betonu)<input type="number" required min="0.001" max="1000000" step="0.001" disabled={busy} value={i.per_m3} onChange={e=>setDraft({...draft,ingredients:draft.ingredients.map(x=>x.product_id===i.product_id?{...x,per_m3:e.target.value}:x)})}/></label><button type="button" disabled={busy} onClick={()=>setDraft({...draft,ingredients:draft.ingredients.filter(x=>x.product_id!==i.product_id)})}>Odebrat</button></div>)}</>}
      <label>Důvod / odkaz na schválenou recepturu<input required maxLength={500} disabled={busy} value={reason} onChange={e=>setReason(e.target.value)}/></label>
      <p>Receptura slouží pouze k plánování potřeby. Nemění dávkování ani technologii betonárny.</p>
      <button disabled={busy||(draft.active&&!draft.ingredients.length)}>Uložit novou verzi</button><button type="button" disabled={busy} onClick={()=>setDraft(null)}>Zrušit</button></form>}
    <h4>Historie receptur</h4>{history?.history.map(r=><details key={r.id}><summary>Verze {r.version} · {r.active?"Platná":"Zrušená"} · {r.author}</summary><p>{new Date(r.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {r.reason}</p>{r.ingredients.map(i=><div key={i.product_id}>{i.name} · {fmt(i.per_m3,i.unit)} / m³</div>)}</details>)}
    <div className="crm-pages"><button disabled={busy||!!draft||page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button disabled={busy||!!draft||!history?.has_next} onClick={()=>setPage(n=>n+1)}>Další</button></div>
  </section>;
}
const localDay=(zone:string)=>{const p=new Intl.DateTimeFormat("en-CA",{timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());return ["year","month","day"].map(k=>p.find(x=>x.type===k)?.value).join("-");};
function PlantProduction({organization,plant,permissions,modules,isCurrent,request}:{organization:string;plant:Plant;permissions:string[];modules:string[];isCurrent:boolean;request:Request}){
  const base="/api/v1/organizations/"+organization+"/production/"+plant.id+"/";
  const manage=permissions.includes("production.manage");
  const plan=["production.plan","orders.view","inventory.view"].every(p=>permissions.includes(p))&&["orders","inventory"].every(m=>modules.includes(m));
  const [product,setProduct]=useState<Product|null>(null);
  const [costRevision,setCostRevision]=useState(0);
  const [day,setDay]=useState(()=>localDay(plant.timezone??"Europe/Prague"));
  const [days,setDays]=useState("7");
  const [result,setResult]=useState<Demand|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  async function calculate(e:FormEvent){e.preventDefault();setBusy(true);setError("");setResult(null);
    try{setResult(await request<Demand>(base+"demand/?"+new URLSearchParams({from:day,days})));}
    catch(e){setError(e instanceof Error?e.message:"Plán nelze vypočítat.");}
    finally{setBusy(false);}
  }
  return <><div className="crm-layout"><aside className="crm-directory"><h3>Receptury betonu</h3><Picker base={base} kind="output" request={request} disabled={busy} onSelect={setProduct}/></aside><article className="crm-card">{product?<RecipeEditor key={product.id} base={base} product={product} manage={manage} request={request} onChanged={()=>{setResult(null);setCostRevision(n=>n+1);}}/>:<p>Vyberte beton z katalogu.</p>}</article></div>
    <ZemanHistory base={base} request={request}/>
    {product&&modules.includes("inventory")&&["production.cost.view","inventory.view","inventory.purchase.view"].every(p=>permissions.includes(p))&&<ProductionCosts key={product.id+":"+costRevision} base={base} productId={product.id} request={request}/>}
    {["orders.view","inventory.view"].every(p=>permissions.includes(p))&&["orders","inventory"].every(m=>modules.includes(m))&&<ProductionJobs base={base} organization={organization} isCurrent={isCurrent} plantId={plant.id} canPlan={plan} canRecord={permissions.includes("production.record")&&permissions.includes("inventory.move")} canViewCosts={permissions.includes("production.actual_cost.view")&&permissions.includes("inventory.valuation.view")} canViewDirectCosts={permissions.includes("production.direct_cost.view")} canRecordDirectCosts={permissions.includes("production.direct_cost.record")} canCorrect={["production.correct","inventory.move","inventory.adjust"].every(p=>permissions.includes(p))} canClose={permissions.includes("production.close")} canWaste={permissions.includes("production.waste.record")} request={request}/>}
    {permissions.includes("inventory.view")&&modules.includes("inventory")&&<RawWaste base={base} canRecord={permissions.includes("production.raw_waste.record")} request={request}/>}
    {["production.direct_cost.view","orders.view","inventory.view"].every(p=>permissions.includes(p))&&["orders","inventory"].every(m=>modules.includes(m))&&<AllocationPreview base={base} day={day} request={request}/>}
    {["production.shared_cost.view","orders.view","inventory.view"].every(p=>permissions.includes(p))&&["orders","inventory"].every(m=>modules.includes(m))&&<SharedCosts base={base} canRecord={permissions.includes("production.shared_cost.record")} request={request}/>}
    {plan&&<section className="crm-notes inventory"><h3>Plán potřeby materiálu</h3>
      <p>Hrubá potřeba všech interně naplánovaných objednávek v období podle aktuálních receptur. Nejde o zbývající výrobu, rezervaci ani výdej; již dodané objednávky mohou být zahrnuty.</p>
      <form className="crm-form" onSubmit={calculate}><label>Od data<input type="date" required min="1900-01-01" max="2199-12-31" disabled={busy} value={day} onChange={e=>{setDay(e.target.value);setResult(null);}}/></label><label>Počet dní<input type="number" required min="1" max="31" step="1" disabled={busy} value={days} onChange={e=>{setDays(e.target.value);setResult(null);}}/></label><button disabled={busy}>Vypočítat potřebu</button></form>
      {error&&<p role="alert" className="crm-error">{error}</p>}
      {result&&<><p>Objednávky: {result.order_count} · {result.from} až {result.until_exclusive} (bez koncového dne)</p>
        {!result.complete&&<p role="alert" className="crm-error">Výpočet je neúplný. Ověřte chybějící receptury, staré položky a neznámé zásoby.</p>}
        {result.unknown_lines>0&&<p>Nezařazené starší položky v m³: {result.unknown_lines}</p>}
        <h4>Objem podle produktu</h4>{result.products.map(p=><div key={p.product_id}>{p.name} · {fmt(p.m3,"m3")} · {p.recipe_version===null?"Chybí receptura":"Receptura v"+p.recipe_version}</div>)}
        <h4>Potřeba a evidovaná zásoba</h4><div className="inventory-table"><table><thead><tr><th>Materiál</th><th>Potřeba</th><th>Známá zásoba</th><th>Rozdíl / nedostatek</th></tr></thead><tbody>{result.materials.map(m=><tr key={m.product_id}><td>{m.name}<small>{m.sku}</small></td><td>{fmt(m.required,m.unit)}</td><td>{fmt(m.known_stock,m.unit)}{!m.stock_complete&&<small>Neúplné údaje ({m.unknown_locations} neznámých míst, celkem {m.locations})</small>}</td><td>{m.shortage===null?"Nelze určit":Number(m.shortage)>0?<strong role="status">{fmt(m.shortage,m.unit)} chybí</strong>:"Bez vypočteného nedostatku"}</td></tr>)}</tbody></table></div>
        <small>Jde o porovnání s aktuální evidovanou zásobou bez budoucích příjmů a dalších závazků. Nedostatek při neúplném plánu je pouze dílčí odhad. Výsledky nejsou uloženy.</small>
      </>}
    </section>}
  </>;
}
export function Production({organization,plants,permissions,modules,isCurrent,request}:{organization:string;plants:Plant[];permissions:string[];modules:string[];isCurrent:boolean;request:Request}){
  const [id,setId]=useState(plants[0]?.id??"");
  const plant=plants.find(p=>p.id===id)??plants[0];
  return <section className="crm"><h2>Výroba a receptury</h2><p>Plánování s materiálovými normami, nikoli řízení technologie.</p>{plant?<><label>Betonárna<select value={plant.id} onChange={e=>setId(e.target.value)}>{plants.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label><PlantProduction key={organization+plant.id} organization={organization} plant={plant} permissions={permissions} modules={modules} isCurrent={isCurrent} request={request}/></>:<p>Nemáte dostupnou betonárnu.</p>}</section>;
}
