import {useEffect,useState,type FormEvent} from "react";
import "./customers.css";
import "./inventory.css";
import {Purchases} from "./Purchases";
import {InventoryValuation} from "./InventoryValuation";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Plant={id:string;name:string};
type Product={id:string;name:string;sku:string;unit:string};
type Storage={id:string;name:string;code:string;kind:string;product_name:string;sku:string;unit:string;product_active:boolean;capacity:string|null;balance:string|null;free:string|null;over:string|null;sequence:number};
type Movement={id:string;sequence:number;kind:string;delta:string;balance:string;reverses:string|null;reason:string;author:string;created_at:string};
type Material={product_id:string;name:string;sku:string;unit:string;known_stock:string;reserved:string;available:string|null;deficit:string|null;stock_complete:boolean;capacity:string|null;free_capacity:string|null;known_over_capacity:string;product_active:boolean;places:Storage[]};
type Page={materials:Material[];has_next:boolean};
type Ledger={storage:Storage;movements:Movement[];has_next:boolean};
const kinds:Record<string,string>={silo:"Silo",tank:"Nádrž",yard:"Venkovní plocha",warehouse:"Běžné místo"};
const movementKinds:Record<string,string>={count:"Inventura",receipt:"Příjem",issue:"Výdej",reversal:"Storno pohybu"};
const unit=(u:string)=>u==="m3"?"m³":u==="prms"?"PRMS":u;
const fmt=(n:string|null,u:string)=>n===null?"Neznámé":Number(n).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" "+unit(u);
function PlantInventory({organization,plant,permissions,isCurrent,request}:{organization:string;plant:Plant;permissions:string[];isCurrent:boolean;request:Request}){
  const base="/api/v1/organizations/"+organization+"/inventory/"+plant.id+"/";
  const manage=permissions.includes("inventory.manage");
  const move=permissions.includes("inventory.move");
  const adjust=move&&permissions.includes("inventory.adjust");
  const [page,setPage]=useState(1);
  const [records,setRecords]=useState<Page|null>(null);
  const [selected,setSelected]=useState("");
  const [material,setMaterial]=useState("");
  const [filter,setFilter]=useState("");
  const group=records?.materials.find(m=>m.product_id===material);
  const [ledger,setLedger]=useState<Ledger|null>(null);
  const [historyPage,setHistoryPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const [creating,setCreating]=useState(false);
  const [query,setQuery]=useState("");
  const [productPage,setProductPage]=useState(1);
  const [products,setProducts]=useState<{products:Product[];has_next:boolean}|null>(null);
  const [product,setProduct]=useState<Product|null>(null);
  const [storage,setStorage]=useState({code:"",name:"",kind:"warehouse",capacity:""});
  const [draft,setDraft]=useState<{kind:string;quantity:string;reason:string;reverses?:string;sequence:number;request_id:string}|null>(null);
  useEffect(()=>{
    if(!isCurrent)return;
    let stop=false;setRecords(null);
    request<Page>(base+"overview/?"+new URLSearchParams({page:String(page),q:filter})).then(v=>{if(!stop)setRecords(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Zásoby nelze načíst.");});
    return()=>{stop=true;};
  },[base,page,filter,revision,isCurrent]);
  useEffect(()=>{
    if(!isCurrent)return;
    let stop=false;setLedger(null);
    if(selected)request<Ledger>(base+"storages/"+selected+"/movements/?page="+historyPage).then(v=>{if(!stop)setLedger(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Pohyby nelze načíst.");});
    return()=>{stop=true;};
  },[base,selected,historyPage,revision,isCurrent]);
  useEffect(()=>{
    let stop=false;setProducts(null);
    if(creating&&manage)request<{products:Product[];has_next:boolean}>(base+"products/?"+new URLSearchParams({q:query,page:String(productPage)})).then(v=>{if(!stop)setProducts(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Produkty nelze načíst.");});
    return()=>{stop=true;};
  },[base,creating,manage,query,productPage]);
  function select(id:string){setSelected(id);setHistoryPage(1);setDraft(null);setCreating(false);setError("");}
  function selectMaterial(m:Material){setMaterial(m.product_id);select(m.places.length===1?m.places[0].id:"");}
  function changePage(next:number){setPage(next);setMaterial("");select("");}
  function begin(kind:string,reverses?:string){if(!ledger)return;setDraft({kind,quantity:"",reason:"",reverses,sequence:ledger.storage.sequence,request_id:crypto.randomUUID()});setError("");setNotice("");}
  async function create(e:FormEvent){
    e.preventDefault();if(!product)return;
    setBusy(true);setError("");setNotice("");
    try{const s=await request<Storage>(base+"storages/",{...storage,product_id:product.id,capacity:storage.capacity||null});setFilter(product.sku);setPage(1);setMaterial(product.id);select(s.id);setRevision(n=>n+1);setNotice("Materiál / místo bylo přidáno do skladu betonárny. Proveďte počáteční inventuru.");}
    catch(e){setError(e instanceof Error?e.message:"Místo nelze uložit.");}
    finally{setBusy(false);}
  }
  async function save(e:FormEvent){
    e.preventDefault();if(!draft||!selected)return;
    setBusy(true);setError("");setNotice("");
    try{await request(base+"storages/"+selected+"/movements/",draft);setDraft(null);setHistoryPage(1);setRevision(n=>n+1);setNotice("Pohyb byl zaznamenán.");}
    catch(e){setError(e instanceof Error?e.message:"Pohyb nelze uložit.");}
    finally{setBusy(false);}
  }
  return <section className="crm inventory">
    <header className="crm-header"><div><h3>Sklad betonárny — {plant.name}</h3><p>Jeden sklad, přehled podle materiálů</p></div><div><button disabled={busy} onClick={()=>{setDraft(null);setRevision(n=>n+1);}}>Obnovit</button> {manage&&<button disabled={busy} onClick={()=>{setCreating(true);setMaterial("");setSelected("");setDraft(null);setProduct(null);setQuery("");setProductPage(1);setStorage({code:"",name:"",kind:"warehouse",capacity:""});setError("");}}>+ Přidat materiál / místo</button>}</div></header>
    {error&&<p role="alert" className="crm-error">{error}</p>}{notice&&<p role="status">{notice}</p>}
    <div className="crm-layout"><aside className="crm-directory">
      <label>Vyhledat materiál<input type="search" disabled={busy} value={filter} onChange={e=>{setFilter(e.target.value);changePage(1);}}/></label>
      {records?.materials.map(m=><button type="button" className={"crm-person"+(material===m.product_id?" selected":"")} disabled={busy} key={m.product_id} onClick={()=>selectMaterial(m)}><span><strong>{m.name}</strong><small>{m.sku}{!m.product_active?" · Archivováno":""}</small><small>Zásoba: {m.stock_complete?fmt(m.known_stock,m.unit):"Neúplná · známá "+fmt(m.known_stock,m.unit)}</small><small>Rezervováno: {fmt(m.reserved,m.unit)} · Dostupné: {fmt(m.available,m.unit)}</small><small>Kapacita: {fmt(m.capacity,m.unit)} · Volná kapacita: {fmt(m.free_capacity,m.unit)}</small>{Number(m.deficit)>0&&<small>Nekryté rezervace: {fmt(m.deficit,m.unit)}</small>}{Number(m.known_over_capacity)>0&&<small>Překročení kapacity některého místa</small>}</span></button>)}
      {records&&!records.materials.length&&<p>Žádné materiály.</p>}
      <div className="crm-pages"><button disabled={busy||page<=1} onClick={()=>changePage(page-1)}>Předchozí</button><span>{page}</span><button disabled={busy||!records?.has_next} onClick={()=>changePage(page+1)}>Další</button></div>
    </aside><article className="crm-card">
      {!creating&&group&&<section><h3>{group.name} — souhrn materiálu</h3><div className="inventory-metrics">{([["Známá zásoba",group.known_stock],["Rezervováno",group.reserved],["Dostupné",group.available],["Jmenovitá kapacita",group.capacity],["Volná kapacita",group.free_capacity]] as [string,string|null][]).map(([k,v])=><div key={k}><small>{k}</small><strong>{fmt(v,group.unit)}</strong></div>)}</div>{!group.stock_complete&&<p role="alert">Evidence zásob není úplná. Známá zásoba není celková zásoba.</p>}{Number(group.deficit)>0&&<p role="alert">Nekryté rezervace: {fmt(group.deficit,group.unit)}</p>}{Number(group.known_over_capacity)>0&&<p role="alert">Zjištěné překročení jednotlivých míst: {fmt(group.known_over_capacity,group.unit)}</p>}{group.places.length>1&&<label>Upřesnit místo pro pohyb / inventuru<select disabled={busy} value={selected} onChange={e=>select(e.target.value)}><option value="">Vyberte skutečné místo</option>{group.places.map(p=><option key={p.id} value={p.id}>{p.code} · {p.name} · {fmt(p.balance,p.unit)}</option>)}</select></label>}<small>Volná kapacita je fyzický prostor v evidovaných místech; dostupné množství zohledňuje výrobní rezervace.</small></section>}
      {creating&&manage?<form className="crm-form" onSubmit={create}><h3>Přidat materiál do skladu betonárny</h3><label>Vyhledat skladovatelný produkt<input value={query} disabled={busy} onChange={e=>{setQuery(e.target.value);setProductPage(1);setProduct(null);}}/></label>
      {products?.products.map(p=><button type="button" disabled={busy} className={"crm-person"+(product?.id===p.id?" selected":"")} key={p.id} onClick={()=>{setProduct(p);setStorage(s=>({...s,code:p.sku,name:p.name}));}}>{p.sku} · {p.name} · {unit(p.unit)}</button>)}
      <div className="crm-pages"><button type="button" disabled={busy||productPage<=1} onClick={()=>setProductPage(n=>n-1)}>Předchozí</button><span>{productPage}</span><button type="button" disabled={busy||!products?.has_next} onClick={()=>setProductPage(n=>n+1)}>Další</button></div>
      <p>Vybráno: {product?product.name:"—"}</p><label>Kód evidenčního místa<input required maxLength={40} disabled={busy} value={storage.code} onChange={e=>setStorage({...storage,code:e.target.value.toUpperCase()})}/></label>
      <label>Název evidenčního místa<input required maxLength={200} disabled={busy} value={storage.name} onChange={e=>setStorage({...storage,name:e.target.value})}/></label>
      <label>Upřesnění místa<select disabled={busy} value={storage.kind} onChange={e=>setStorage({...storage,kind:e.target.value})}>{Object.entries(kinds).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
      <label>Jmenovitá kapacita ({product?unit(product.unit):"MJ"}, nepovinná)<input type="number" min={product?.unit==="ks"?"1":"0.001"} max="999999999999.999" step={product?.unit==="ks"?"1":"0.001"} disabled={busy} value={storage.capacity} onChange={e=>setStorage({...storage,capacity:e.target.value})}/></label>
      <p>Pokud materiál evidujete souhrnně, ponechte běžné místo. Další místo přidávejte pouze při samostatném měření zásob, nikoli jako nový sklad. Kapacita je v jednotce materiálu.</p><button disabled={busy||!product}>Přidat do skladu</button><button type="button" disabled={busy} onClick={()=>setCreating(false)}>Zrušit</button></form>
      :ledger&&ledger.storage.id===selected?<><h3>{group&&group.places.length===1?"Pohyby materiálu":ledger.storage.name}</h3><p>{ledger.storage.sku} · {ledger.storage.product_name} · {kinds[ledger.storage.kind]}</p>
      {!ledger.storage.product_active&&<p role="alert">Produkt je archivován; evidence fyzické zásoby zůstává dostupná.</p>}
      <div className="inventory-metrics">{([["Evidovaná zásoba",ledger.storage.balance],["Jmenovitá kapacita",ledger.storage.capacity],["Volná kapacita",ledger.storage.free]] as [string,string|null][]).map(([k,v])=><div key={k}><small>{k}</small><strong>{fmt(v,ledger.storage.unit)}</strong></div>)}</div>
      {ledger.storage.balance!==null&&ledger.storage.capacity!==null&&<><progress max={100} value={Math.min(100,Number(ledger.storage.balance)/Number(ledger.storage.capacity)*100)}/><small>{(Number(ledger.storage.balance)/Number(ledger.storage.capacity)*100).toLocaleString("cs-CZ",{maximumFractionDigits:1})} % kapacity</small></>}
      {Number(ledger.storage.over)>0&&<p role="alert" className="crm-error">Překročena jmenovitá kapacita o {fmt(ledger.storage.over,ledger.storage.unit)}. Ověřte měření a kapacitu.</p>}
      {ledger.storage.balance===null&&<p role="alert">Zásoba dosud nebyla zjištěna. Nejprve proveďte inventuru.</p>}
      {!draft&&<div className="inventory-actions">{move&&ledger.storage.balance!==null&&<><button disabled={busy} onClick={()=>begin("receipt")}>+ Příjem</button><button disabled={busy} onClick={()=>begin("issue")}>− Výdej</button></>}{adjust&&<button disabled={busy} onClick={()=>begin("count")}>Inventura</button>}</div>}
      {draft&&move&&<form className="crm-form" onSubmit={save}><h4>{movementKinds[draft.kind]}</h4>{draft.kind!=="reversal"&&<label>{draft.kind==="count"?"Skutečně zjištěná zásoba":"Množství"} ({unit(ledger.storage.unit)})<input required type="number" min={draft.kind==="count"?"0":ledger.storage.unit==="ks"?"1":"0.001"} max="999999999999.999" step={ledger.storage.unit==="ks"?"1":"0.001"} disabled={busy} value={draft.quantity} onChange={e=>setDraft({...draft,quantity:e.target.value})}/></label>}
      <label>Důvod / doklad<input required maxLength={500} disabled={busy} value={draft.reason} onChange={e=>setDraft({...draft,reason:e.target.value})}/></label><p>Uložený pohyb nelze přepsat. Oprava se zaznamená samostatně.</p><button disabled={busy}>Zapsat pohyb</button><button type="button" disabled={busy} onClick={()=>setDraft(null)}>Zrušit</button></form>}
      <h4>Historie pohybů</h4><div className="inventory-table"><table><thead><tr><th>Čas / uživatel</th><th>Pohyb</th><th>Změna</th><th>Zásoba</th><th>Důvod</th><th/></tr></thead><tbody>{ledger.movements.map(m=><tr key={m.id}><td>{new Date(m.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}<small>{m.author} · #{m.sequence}</small></td><td>{movementKinds[m.kind]}</td><td>{Number(m.delta)>0?"+":""}{fmt(m.delta,ledger.storage.unit)}</td><td>{fmt(m.balance,ledger.storage.unit)}</td><td>{m.reason}{m.reverses&&<small>Storno: {m.reverses}</small>}</td><td>{adjust&&["receipt","issue"].includes(m.kind)&&!draft&&<button disabled={busy} onClick={()=>begin("reversal",m.id)}>Storno</button>}</td></tr>)}</tbody></table></div>
      <div className="crm-pages"><button disabled={busy||!!draft||historyPage<=1} onClick={()=>setHistoryPage(n=>n-1)}>Předchozí</button><span>{historyPage}</span><button disabled={busy||!!draft||!ledger.has_next} onClick={()=>setHistoryPage(n=>n+1)}>Další</button></div>
      <small>Zásoba je účetní evidence pohybů, nikoli živé měření hladiny. Nadlimitní množství vyžaduje kontrolu. Storno po novější inventuře není povoleno.</small>
      </>:<p>Vyberte materiál, případně jeho evidenční místo.</p>}
    </article></div>
    {permissions.includes("inventory.valuation.view")&&<InventoryValuation key={revision} base={base} permissions={permissions} request={request}/>}
    {permissions.includes("inventory.purchase.view")&&<Purchases base={base} permissions={permissions} request={request} onChanged={()=>{setDraft(null);setRevision(n=>n+1);}}/>}
  </section>;
}
export function Inventory({organization,plants,permissions,isCurrent,request}:{organization:string;plants:Plant[];permissions:string[];isCurrent:boolean;request:Request}){
  const [id,setId]=useState(plants[0]?.id??"");
  const plant=plants.find(p=>p.id===id)??plants[0];
  return <section className="crm"><h2>Skladové hospodářství</h2><p>Jeden společný sklad pro každou betonárnu.</p>{plant?<>{plants.length>1&&<label>Betonárna<select value={plant.id} onChange={e=>setId(e.target.value)}>{plants.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>}<PlantInventory key={organization+plant.id} organization={organization} plant={plant} permissions={permissions} isCurrent={isCurrent} request={request}/></>:<p>Nemáte dostupnou betonárnu.</p>}</section>;
}
