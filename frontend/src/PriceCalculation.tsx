import {useEffect,useState,type FormEvent} from "react";
import "./customers.css";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Customer={id:string;name:string;code:string};
type Product={id:string;name:string;sku:string;unit:string};
type Line={product:Product;quantity:string};
type ResultLine={product_id:string;name:string;sku:string;unit:string;quantity:string;price_source:string;unit_price:string;net:string};
type Snapshot={customer_name:string;customer_code:string;lines:ResultLine[];subtotal:string;eligible_subtotal:string;discount_kind:string;discount_value:string;adjustment:string;total:string;reason:string};
type Calculation={id?:string;fingerprint:string;snapshot:Snapshot;created_at?:string};
type SavedPage={calculations:{id:string;customer_name:string;total:string;created_at:string}[];page:number;has_next:boolean};
const units:Record<string,string>={m3:"m³",trip:"jízda",ks:"ks",hod:"hod"};
const money=(s:string)=>s.replace(".",",")+" Kč";

function Search<T extends {id:string}>({url,field,request,label,render,onPick,disabled}:{url:string;field:string;request:Request;label:string;render:(v:T)=>string;onPick:(v:T)=>void;disabled:boolean}){
  const [query,setQuery]=useState("");
  const [rows,setRows]=useState<T[]>([]);
  const [error,setError]=useState("");
  useEffect(()=>{
    let cancelled=false;setRows([]);setError("");
    if(query.trim())request<Record<string,T[]>>(url+"?"+new URLSearchParams({q:query})).then(v=>{if(!cancelled)setRows(v[field]??[]);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Vyhledávání se nezdařilo.");});
    return()=>{cancelled=true;};
  },[url,field,query]);
  return <div><label>{label}<input disabled={disabled} type="search" value={query} onChange={e=>setQuery(e.target.value)}/></label>
    {error&&<p role="alert">{error}</p>}{rows.map(r=><button disabled={disabled} type="button" className="crm-person" key={r.id} onClick={()=>{onPick(r);setQuery("");setRows([]);}}>{render(r)}</button>)}</div>;
}

function Summary({snapshot:s}:{snapshot:Snapshot}){
  return <section className="crm-notes"><h4>{s.customer_name} · {s.customer_code}</h4>
    <div style={{overflowX:"auto"}}><table style={{width:"100%"}}><thead><tr><th>Produkt</th><th>Množství</th><th>Cena / MJ</th><th>Bez DPH</th></tr></thead>
    <tbody>{s.lines.map(l=><tr key={l.product_id}><td>{l.name}<small style={{display:"block"}}>{l.price_source==="individual"?"Individuální cena":"Ceník"}</small></td><td>{l.quantity} {units[l.unit]??l.unit}</td><td>{money(l.unit_price)}</td><td>{money(l.net)}</td></tr>)}</tbody></table></div>
    <dl><div><dt>Mezisoučet</dt><dd>{money(s.subtotal)}</dd></div><div><dt>Základ pro slevu</dt><dd>{money(s.eligible_subtotal)}</dd></div><div><dt>Úprava ceny</dt><dd>{money(s.adjustment)}</dd></div><div><dt>Celkem bez DPH</dt><dd><strong>{money(s.total)}</strong></dd></div></dl>
    {s.reason&&<p>Důvod ruční úpravy: {s.reason}</p>}
  </section>;
}
export function PriceCalculation({organization,canOverride,request}:{organization:string;canOverride:boolean;request:Request}){
  const base="/api/v1/organizations/"+organization+"/";
  const endpoint=base+"calculations/";
  const [customer,setCustomer]=useState<Customer|null>(null);
  const [lines,setLines]=useState<Line[]>([]);
  const [mode,setMode]=useState("default");
  const [value,setValue]=useState("");
  const [reason,setReason]=useState("");
  const [preview,setPreview]=useState<{result:Calculation;payload:object;key:string}|null>(null);
  const [saved,setSaved]=useState<Calculation|null>(null);
  const [history,setHistory]=useState<SavedPage|null>(null);
  const [historyPage,setHistoryPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  function changed(){setPreview(null);setSaved(null);setError("");}
  useEffect(()=>{
    let cancelled=false;
    request<SavedPage>(endpoint+"?page="+historyPage).then(v=>{if(!cancelled)setHistory(v);}).catch(e=>{if(!cancelled){setHistory(null);setError(e instanceof Error?e.message:"Historii nelze načíst.");}});
    return()=>{cancelled=true;};
  },[endpoint,historyPage,revision]);
  async function calculate(e:FormEvent){
    e.preventDefault();if(!customer||!lines.length)return;
    const payload={customer_id:customer.id,lines:lines.map(l=>({product_id:l.product.id,quantity:l.quantity})),mode:canOverride?mode:"default",value,reason};
    setBusy(true);setError("");setPreview(null);setSaved(null);
    try{const result=await request<Calculation>(endpoint,{...payload,action:"preview"});setPreview({result,payload,key:crypto.randomUUID()});}
    catch(e){setError(e instanceof Error?e.message:"Kalkulaci nelze vytvořit.");}
    finally{setBusy(false);}
  }
  async function save(){
    if(!preview)return;setBusy(true);setError("");
    try{const result=await request<Calculation>(endpoint,{...preview.payload,action:"save",fingerprint:preview.result.fingerprint,request_id:preview.key});setSaved(result);setPreview(null);setHistoryPage(1);setRevision(n=>n+1);}
    catch(e){setError(e instanceof Error?e.message:"Kalkulaci nelze uložit.");}
    finally{setBusy(false);}
  }
  async function open(id:string){
    setBusy(true);setError("");
    try{setSaved(await request<Calculation>(endpoint+id+"/"));setPreview(null);}
    catch(e){setError(e instanceof Error?e.message:"Kalkulaci nelze načíst.");}
    finally{setBusy(false);}
  }
  return <section className="crm"><h2>Cenová kalkulace objednávky</h2><p>Nezávazná kalkulace bez DPH. Uložení není potvrzením objednávky ani rezervací termínu.</p>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    <form className="crm-form" onSubmit={calculate}>
      <Search<Customer> url={base+"customers/"} field="customers" request={request} label="Vyhledat zákazníka" render={c=>c.name+" · "+c.code} disabled={busy} onPick={c=>{setCustomer(c);changed();}}/>
      <p>Zákazník: <strong>{customer?customer.name+" · "+customer.code:"Nevybrán"}</strong></p>
      <Search<Product> url={base+"products/"} field="products" request={request} label="Přidat produkt" render={p=>p.name+" · "+p.sku} disabled={busy||lines.length>=50} onPick={p=>{if(!lines.some(l=>l.product.id===p.id)){setLines([...lines,{product:p,quantity:"1"}]);changed();}}}/>
      {lines.map(l=><div className="crm-line" key={l.product.id}><strong>{l.product.name}</strong><label>Množství ({units[l.product.unit]??l.product.unit})<input disabled={busy} required type="number" step={["ks","trip"].includes(l.product.unit)?"1":"0.001"} min={["ks","trip"].includes(l.product.unit)?"1":"0.001"} max="999999.999" value={l.quantity} onChange={e=>{setLines(old=>old.map(x=>x.product.id===l.product.id?{...x,quantity:e.target.value}:x));changed();}}/></label><button type="button" disabled={busy} onClick={()=>{setLines(old=>old.filter(x=>x.product.id!==l.product.id));changed();}}>Odebrat položku</button></div>)}
      <label>Způsob výpočtu<select disabled={busy} value={canOverride?mode:"default"} onChange={e=>{setMode(e.target.value);setValue("");setReason("");changed();}}><option value="default">Podmínky zákazníka</option>{canOverride&&<><option value="none">Bez dodatečné slevy</option><option value="percent">Ruční sleva (%)</option><option value="fixed">Ruční sleva (Kč)</option><option value="agreed_total">Dohodnutá celková cena (Kč)</option></>}</select></label>
      {canOverride&&["percent","fixed","agreed_total"].includes(mode)&&<label>{mode==="percent"?"Sleva (%)":mode==="fixed"?"Sleva (Kč)":"Celkem bez DPH (Kč)"}<input disabled={busy} required type="number" step="0.01" min="0" max={mode==="percent"?"100":"9999999999.99"} value={value} onChange={e=>{setValue(e.target.value);changed();}}/></label>}
      {canOverride&&mode!=="default"&&<label>Důvod ruční úpravy<input disabled={busy} required maxLength={500} value={reason} onChange={e=>{setReason(e.target.value);changed();}}/></label>}
      <small>Sleva se vztahuje pouze na položky se základní cenou. Individuální ceny se automaticky nekombinují s další slevou. Dohodnutá celková cena nahrazuje celý mezisoučet.</small>
      <button disabled={busy||!customer||!lines.length}>Vypočítat cenu</button>
    </form>
    {preview&&<><Summary snapshot={preview.result.snapshot}/><button disabled={busy} onClick={()=>void save()}>Uložit kalkulaci</button></>}
    {saved&&<><p role="status">Uložená kalkulace: {saved.id}</p><Summary snapshot={saved.snapshot}/></>}
    <h3>Historie kalkulací</h3>{history?.calculations.map(c=><button type="button" disabled={busy} className="crm-person" key={c.id} onClick={()=>void open(c.id)}>{c.customer_name} · {money(c.total)} · {new Date(c.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</button>)}
    <div className="crm-pages"><button disabled={busy||historyPage<=1} onClick={()=>setHistoryPage(n=>n-1)}>Předchozí</button><span>{historyPage}</span><button disabled={busy||!history?.has_next} onClick={()=>setHistoryPage(n=>n+1)}>Další</button></div>
  </section>;
}
