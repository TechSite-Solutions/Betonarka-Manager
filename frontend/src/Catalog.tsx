import {useEffect,useState,type FormEvent} from "react";
import "./customers.css";

type Request=<T>(url:string,data?:object)=>Promise<T>;
type Product={id:string;sku:string;name:string;category:string;unit:string;active:boolean;version:number};
type ProductPage={products:Product[];page:number;has_next:boolean};
type Customer={id:string;name:string;code:string};
type Price={id?:number;version:number;unit_price:string|null;author?:string;reason?:string;created_at?:string};
type PricePage={current:Price;effective:Price;source:string;history:Price[];page:number;has_next:boolean};
const categories:Record<string,string>={concrete:"Beton",screed:"Potěr",material:"Materiál",precast:"Betonové výrobky",transport:"Doprava",pump:"Čerpání",service:"Služba",other:"Ostatní"};
const units:Record<string,string>={m3:"m³",t:"t",kg:"kg",ks:"ks",hod:"hod",km:"km",trip:"jízda",prms:"PRMS"};
const sources:Record<string,string>={base:"Základní ceník",individual:"Individuální cena",unavailable:"Nedostupné",unpriced:"Bez ceny"};
const money=(price:string|null,unit:string)=>price===null?"Nenastavena":price.replace(".",",")+" Kč / "+(units[unit]??unit);

function PriceEditor({url,unit,canWrite,individual,request,refreshKey=0,onSaved}:{url:string;unit:string;canWrite:boolean;individual:boolean;request:Request;refreshKey?:number;onSaved?:()=>void}){
  const [result,setResult]=useState<PricePage|null>(null);
  const [page,setPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [draft,setDraft]=useState<{version:number;unit_price:string;withdraw:boolean}|null>(null);
  const [reason,setReason]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let cancelled=false;
    request<PricePage>(url+"?page="+page).then(v=>{if(!cancelled)setResult(v);})
      .catch(e=>{if(!cancelled){setResult(null);setDraft(null);setError(e instanceof Error?e.message:"Cenu nelze načíst.");}});
    return()=>{cancelled=true;};
  },[url,page,revision,refreshKey]);
  async function save(e:FormEvent){
    e.preventDefault();if(!draft)return;setBusy(true);setError("");
    try{await request(url,{version:draft.version,unit_price:draft.withdraw?null:draft.unit_price,reason});setDraft(null);setReason("");setPage(1);setRevision(n=>n+1);onSaved?.();}
    catch(e){setError(e instanceof Error?e.message:"Cenu nelze uložit.");}
    finally{setBusy(false);}
  }
  return <section className="crm-notes">
    <header className="crm-header"><h4>{individual?"Individuální cena":"Základní cena"}</h4>
      {canWrite&&result&&!draft&&<button onClick={()=>{setDraft({version:result.current.version,unit_price:result.current.unit_price??"",withdraw:false});setReason("");setError("");}}>Upravit cenu</button>}</header>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {result&&<><p>Aktuální pravidlo: <strong>{money(result.current.unit_price,unit)}</strong></p><p>Použitelná jednotková cena: <strong>{money(result.effective.unit_price,unit)}</strong> · {sources[result.source]}</p></>}
    {draft&&canWrite&&<form className="crm-form" onSubmit={save}>
      <label className="crm-inline"><input type="checkbox" checked={draft.withdraw} onChange={e=>setDraft({...draft,withdraw:e.target.checked})}/>{individual?"Zrušit individuální cenu (návrat k ceníku)":"Zrušit základní cenu"}</label>
      {!draft.withdraw&&<label>Cena bez DPH (Kč / {units[unit]})<input required type="number" step="0.01" min="0" max="9999999999.99" value={draft.unit_price} onChange={e=>setDraft({...draft,unit_price:e.target.value})}/></label>}
      <label>Důvod změny<input required maxLength={500} value={reason} onChange={e=>setReason(e.target.value)}/></label>
      <div><button disabled={busy}>Uložit novou verzi</button> <button type="button" disabled={busy} onClick={()=>setDraft(null)}>Zrušit</button></div>
    </form>}
    {result&&<><h4>Historie cen</h4>{!result.history.length&&<p>Bez záznamů.</p>}{result.history.map(p=><details key={p.version}><summary>Verze {p.version} · {money(p.unit_price,unit)} · {p.author}</summary><p>{new Date(p.created_at??"").toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {p.reason}</p></details>)}<div className="crm-pages"><button disabled={page<=1||busy} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button disabled={!result.has_next||busy} onClick={()=>setPage(n=>n+1)}>Další</button></div></>}
  </section>;
}
function IndividualPrices({orgBase,product,canWrite,request,refreshKey}:{orgBase:string;product:Product;canWrite:boolean;request:Request;refreshKey:number}){
  const [query,setQuery]=useState("");
  const [customers,setCustomers]=useState<Customer[]>([]);
  const [selected,setSelected]=useState<Customer|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    let cancelled=false;setCustomers([]);setError("");
    if(query.trim())request<{customers:Customer[]}>(orgBase+"customers/?"+new URLSearchParams({q:query})).then(v=>{if(!cancelled)setCustomers(v.customers);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Zákazníky nelze načíst.");});
    return()=>{cancelled=true;};
  },[orgBase,query]);
  return <section className="crm-notes"><h4>Cena pro konkrétního zákazníka</h4><label>Vyhledat zákazníka<input type="search" value={query} placeholder="Jméno, IČO, kód…" onChange={e=>{setQuery(e.target.value);setSelected(null);}}/></label>
    {error&&<p role="alert">{error}</p>}
    {query.trim()&&!selected&&customers.map(c=><button key={c.id} className="crm-person" onClick={()=>setSelected(c)}>{c.name} · {c.code}</button>)}
    {selected&&<><p><strong>{selected.name}</strong> · {selected.code}</p><PriceEditor key={product.id+selected.id} url={orgBase+"products/"+product.id+"/prices/"+selected.id+"/"} unit={product.unit} canWrite={canWrite&&product.active} individual={true} request={request} refreshKey={refreshKey}/></>}
  </section>;
}
export function Catalog({organization,permissions,modules,request}:{organization:string;permissions:string[];modules:string[];request:Request}){
  const orgBase="/api/v1/organizations/"+organization+"/";
  const base=orgBase+"products/";
  const write=permissions.includes("catalog.write");
  const priceRead=modules.includes("pricing")&&permissions.includes("pricing.view");
  const priceWrite=permissions.includes("pricing.write");
  const individual=priceRead&&modules.includes("crm")&&permissions.includes("crm.view")&&permissions.includes("crm.terms.view");
  const [query,setQuery]=useState("");
  const [archived,setArchived]=useState(false);
  const [category,setCategory]=useState("");
  const [page,setPage]=useState(1);
  const [rows,setRows]=useState<ProductPage|null>(null);
  const [selected,setSelected]=useState("");
  const [detail,setDetail]=useState<Product|null>(null);
  const [basePriceRevision,setBasePriceRevision]=useState(0);
  const [draft,setDraft]=useState<Product|null>(null);
  const [reason,setReason]=useState("");
  const [revision,setRevision]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let cancelled=false;setRows(null);
    request<ProductPage>(base+"?"+new URLSearchParams({q:query,page:String(page),archived:archived?"1":"0",category})).then(v=>{if(!cancelled)setRows(v);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Produkty nelze načíst.");});
    return()=>{cancelled=true;};
  },[base,query,page,archived,category,revision]);
  useEffect(()=>{
    let cancelled=false;setDetail(null);
    if(selected)request<Product>(base+selected+"/").then(v=>{if(!cancelled)setDetail(v);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Produkt nelze načíst.");});
    return()=>{cancelled=true;};
  },[base,selected,revision]);
  async function save(e:FormEvent){
    e.preventDefault();if(!draft)return;setBusy(true);setError("");
    try{const p=await request<Product>(draft.id?base+draft.id+"/":base,{...draft,reason});setDraft(null);setSelected(p.id);setRevision(n=>n+1);}
    catch(e){setError(e instanceof Error?e.message:"Produkt nelze uložit.");}
    finally{setBusy(false);}
  }
  return <section className="crm"><header className="crm-header"><div><h2>Produkty a ceníky</h2><p>Beton, materiály, výrobky a služby</p></div>
    {write&&<button disabled={busy} onClick={()=>{setDraft({id:"",sku:"",name:"",category:"concrete",unit:"m3",active:true,version:0});setReason("");setError("");}}>+ Nový produkt</button>}</header>
    {error&&<p className="crm-error" role="alert">{error}</p>}
    <div className="crm-layout"><aside className="crm-directory"><label>Hledat produkt<input type="search" value={query} onChange={e=>{setQuery(e.target.value);setPage(1);}} placeholder="Název nebo kód"/></label>
      <label>Kategorie produktů<select value={category} onChange={event=>{setCategory(event.target.value);setPage(1);}}>
        <option value="">Všechny kategorie</option>{Object.entries(categories).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select></label>
      <label className="crm-inline"><input type="checkbox" checked={archived} onChange={e=>{setArchived(e.target.checked);setPage(1);}}/> Včetně archivovaných</label>
      {rows===null?<p>Načítání…</p>:rows.products.length===0?<p>Žádné produkty.</p>:rows.products.map(p=><button className={"crm-person"+(selected===p.id?" selected":"")} key={p.id} disabled={busy} onClick={()=>{setSelected(p.id);setDraft(null);setError("");}}><span><strong>{p.name}</strong><small>{p.sku} · {categories[p.category]} · {units[p.unit]}{!p.active?" · Archivováno":""}</small></span></button>)}
      <div className="crm-pages"><button disabled={page<=1||busy} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button disabled={!rows?.has_next||busy} onClick={()=>setPage(n=>n+1)}>Další</button></div>
    </aside><article className="crm-card">
      {draft&&write?<form className="crm-form" onSubmit={save}>
        <h3>{draft.id?"Upravit produkt":"Nový produkt"}</h3>
        <label>Kód produktu<input required maxLength={40} disabled={!!draft.id} value={draft.sku} onChange={e=>setDraft({...draft,sku:e.target.value.toUpperCase()})}/></label>
        <label>Název<input required maxLength={200} value={draft.name} onChange={e=>setDraft({...draft,name:e.target.value})}/></label>
        <label>Kategorie<select value={draft.category} onChange={e=>setDraft({...draft,category:e.target.value})}>{Object.entries(categories).map(([k,v])=><option value={k} key={k}>{v}</option>)}</select></label>
        <label>Měrná jednotka<select disabled={!!draft.id} value={draft.unit} onChange={e=>setDraft({...draft,unit:e.target.value})}>{Object.entries(units).map(([k,v])=><option value={k} key={k}>{v}</option>)}</select></label>
        {draft.id&&<><label className="crm-inline"><input type="checkbox" checked={draft.active} onChange={e=>setDraft({...draft,active:e.target.checked})}/> Aktivní produkt</label><label>Důvod změny<input required maxLength={500} value={reason} onChange={e=>setReason(e.target.value)}/></label></>}
        <div><button disabled={busy}>Uložit</button> <button type="button" disabled={busy} onClick={()=>setDraft(null)}>Zrušit</button></div>
      </form>:detail&&detail.id===selected?<><header className="crm-header"><div><h3>{detail.name}</h3><p>{detail.sku} · {categories[detail.category]} · {units[detail.unit]}</p><small>{detail.active?"Aktivní":"Archivováno"}</small></div>{write&&<button onClick={()=>{setDraft({...detail});setReason("");}}>Upravit</button>}</header>
        {priceRead?<PriceEditor key={detail.id} url={base+detail.id+"/prices/"} unit={detail.unit} canWrite={priceWrite&&detail.active} individual={false} request={request} onSaved={()=>setBasePriceRevision(n=>n+1)}/>:<p>Ceník není dostupný nebo nemáte oprávnění.</p>}
        {individual&&<IndividualPrices key={detail.id} orgBase={orgBase} product={detail} canWrite={priceWrite&&permissions.includes("crm.terms.write")} request={request} refreshKey={basePriceRevision}/>}
        <small>Všechny ceny jsou v Kč bez DPH za měrnou jednotku. Zatím nejde o kalkulaci objednávky.</small>
      </>:<p>Vyberte produkt.</p>}
    </article></div>
  </section>;
}
