import {useState,type FormEvent} from "react";
import type {LegacyRow} from "./legacy-preview.mjs";
import {LegacyDraftTransfer} from "./LegacyDraftTransfer";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Choice={id:string;name:string;code?:string;sku?:string;category?:string;unit?:string};
type Review={customer:{name:string;code:string};product:{name:string;sku:string};quantity:string;current_net_total:string;candidates:{order_id:string;status:string;same_product_quantity:boolean}[]};
const labels:Record<string,string>={draft:"Rozpracováno",planned:"Interně naplánováno",cancelled:"Zrušeno"};
export function LegacyMappingReview({row,base,plants,request,onClose,canImport,canManageSources}:{row:LegacyRow;base:string;plants:{id:string;name:string}[];request:Request;onClose:()=>void;canImport:boolean;canManageSources:boolean}){
  const [plant,setPlant]=useState("");
  const [customerQuery,setCustomerQuery]=useState("");
  const [productQuery,setProductQuery]=useState("");
  const [customers,setCustomers]=useState<Choice[]>([]);
  const [products,setProducts]=useState<Choice[]>([]);
  const [customer,setCustomer]=useState<Choice|null>(null);
  const [product,setProduct]=useState<Choice|null>(null);
  const [confirmed,setConfirmed]=useState(false);
  const [result,setResult]=useState<Review|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [more,setMore]=useState("");
  const reset=()=>{setConfirmed(false);setResult(null);setError("");};
  async function search(kind:"customers"|"products"){
    const q=(kind==="customers"?customerQuery:productQuery).trim();if(!q||busy)return;
    setBusy(true);reset();setMore("");
    if(kind==="customers"){setCustomers([]);setCustomer(null);}else{setProducts([]);setProduct(null);}
    try{const response=await request<{customers?:Choice[];products?:Choice[];has_next:boolean}>(base+kind+"/?"+new URLSearchParams({q}));
      if(kind==="customers")setCustomers(response.customers??[]);else setProducts((response.products??[]).filter(p=>p.category==="concrete"&&p.unit==="m3"));
      if(response.has_next)setMore("Zobrazeno nejvýše prvních 50 výsledků. Upřesněte hledání.");}
    catch(e){setError(e instanceof Error?e.message:"Vyhledávání se nezdařilo.");}finally{setBusy(false);}
  }
  async function submit(e:FormEvent){
    e.preventDefault();if(!plant||!customer||!product||!confirmed||busy||row.issues.length||!row.date||!row.time||!row.quantity)return;
    setBusy(true);setError("");setResult(null);
    try{setResult(await request<Review>(base+"orders/legacy-review/",{plant_id:plant,customer_id:customer.id,product_id:product.id,
      quantity:row.quantity,scheduled_local:row.date+"T"+row.time,confirm_review_only:true}));}
    catch(e){setError(e instanceof Error?e.message:"Kontrolu nelze provést.");}finally{setBusy(false);}
  }
  return <section className="crm-notes"><h4>Ruční přiřazení řádku {row.index}</h4>
    <p>{row.customer} · {row.concrete} · {row.date} {row.time} · {row.quantity} m³</p>
    <p>Vyberte skutečné záznamy ERP. Nejde o automatickou shodu ani import. Cena je pouze aktuální náhled betonu, nezahrnuje neověřené služby, čerpadlo, frakci nebo dopravu.</p>
    <button type="button" disabled={busy} onClick={onClose}>Zavřít přiřazení</button>
    <form className="crm-form" onSubmit={submit}>
      <label>Betonárna<select required disabled={busy} value={plant} onChange={e=>{setPlant(e.target.value);reset();}}><option value="">Vyberte betonárnu</option>{plants.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      <label>Vyhledat zákazníka<input disabled={busy} value={customerQuery} onChange={e=>{setCustomerQuery(e.target.value);setCustomer(null);setCustomers([]);reset();}}/></label><button type="button" disabled={busy||!customerQuery.trim()} onClick={()=>void search("customers")}>Hledat zákazníka</button>
      {customers.map(c=><button type="button" key={c.id} disabled={busy} aria-pressed={customer?.id===c.id} onClick={()=>{setCustomer(c);reset();}}>{c.name} · {c.code}</button>)}
      <p>Vybraný zákazník: {customer?.name??"Nevybrán"}</p>
      <label>Vyhledat beton<input disabled={busy} value={productQuery} onChange={e=>{setProductQuery(e.target.value);setProduct(null);setProducts([]);reset();}}/></label><button type="button" disabled={busy||!productQuery.trim()} onClick={()=>void search("products")}>Hledat beton</button>
      {products.map(p=><button type="button" key={p.id} disabled={busy} aria-pressed={product?.id===p.id} onClick={()=>{setProduct(p);reset();}}>{p.sku} · {p.name}</button>)}
      <p>Vybraný beton: {product?.name??"Nevybrán"}</p>
      {more&&<p>{more}</p>}
      <label className="crm-inline"><input type="checkbox" required disabled={busy} checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> Potvrzuji pouze kontrolu zvolených údajů bez importu.</label>
      <button disabled={busy||!plant||!customer||!product||!confirmed}>Prověřit cenu a možné duplicity</button>
    </form>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {result&&<><h4>Výsledek kontroly</h4><p>{result.customer.name} · {result.product.name} · {result.quantity} m³</p><p>Aktuální cena samotného betonu bez DPH: <strong>{result.current_net_total.replace(".",",")} Kč</strong></p>
      <p>Objednávky stejného zákazníka na stejné betonárně a ve stejném čase: {result.candidates.length}</p>
      {result.candidates.map(c=><p key={c.order_id}>{labels[c.status]??c.status} · {c.same_product_quantity?"Shodný beton a množství":"Jiné položky nebo množství"} · {c.order_id}</p>)}
      <p>Prázdný výsledek neprokazuje, že nejde o duplicitu. Jiný čas, zákazník či betonárna nejsou porovnány. Služby, doručení, historické stavy a původ dokumentu stále vyžadují ruční kontrolu. Nic nebylo uloženo.</p>{canImport&&customer&&product&&row.id&&row.date&&row.time&&row.quantity&&row.status==="new"&&row.pump==="none"&&!row.warnings.some(w=>w!=="delivery_review")&&result.candidates.length===0&&<LegacyDraftTransfer key={plant+customer.id+product.id+row.id} base={base} request={request} canManageSources={canManageSources} sourceId={row.id} mapping={{plant_id:plant,customer_id:customer.id,product_id:product.id,quantity:row.quantity,scheduled_local:row.date+"T"+row.time}}/>}</>}
  </section>;
}
