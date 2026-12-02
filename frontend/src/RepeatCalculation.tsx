import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Suggestions={source_order_id:string;customer:{id:string;name:string;code:string};products:{id:string;name:string;sku:string;unit:string}[]};
type Result={id?:string;fingerprint:string;snapshot:{customer_name:string;lines:{product_id:string;name:string;quantity:string;unit:string;unit_price:string;net:string}[];adjustment:string;total:string}};
type Payload={customer_id:string;lines:{product_id:string;quantity:string}[];mode:"default"};
const money=(s:string)=>s.replace(".",",")+" Kč";
export function RepeatCalculation({base,orderId,request,onBusy,onClose,onSaved}:{base:string;orderId:string;request:Request;onBusy:(busy:boolean)=>void;onClose:()=>void;onSaved:(id:string)=>Promise<void>}){
  const [suggestions,setSuggestions]=useState<Suggestions|null>(null);
  const [quantities,setQuantities]=useState<Record<string,string>>({});
  const [preview,setPreview]=useState<{result:Result;payload:Payload;key:string}|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stop=false;setSuggestions(null);setQuantities({});setPreview(null);setError("");
    request<Suggestions>(base+"orders/"+orderId+"/repeat-suggestions/").then(r=>{if(!stop)setSuggestions(r);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Podklady nelze načíst.");});
    return()=>{stop=true;};
  },[base,orderId]);
  async function calculate(e:FormEvent){
    e.preventDefault();if(!suggestions||busy)return;
    const payload:Payload={customer_id:suggestions.customer.id,lines:suggestions.products.map(p=>({product_id:p.id,quantity:quantities[p.id]??""})),mode:"default"};
    setBusy(true);onBusy(true);setError("");setPreview(null);
    try{const result=await request<Result>(base+"calculations/",{...payload,action:"preview"});setPreview({result,payload,key:crypto.randomUUID()});}
    catch(e){setError(e instanceof Error?e.message:"Kalkulaci nelze vytvořit.");}finally{setBusy(false);onBusy(false);}
  }
  async function save(){
    if(!preview||busy)return;setBusy(true);onBusy(true);setError("");
    try{const row=await request<Result>(base+"calculations/",{...preview.payload,action:"save",fingerprint:preview.result.fingerprint,request_id:preview.key});
      if(!row.id)throw new Error("Chybí identifikátor kalkulace.");await onSaved(row.id);}
    catch(e){setError(e instanceof Error?e.message:"Kalkulaci nelze uložit.");}finally{setBusy(false);onBusy(false);}
  }
  return <section className="crm-notes"><h4>Opakovaná objednávka — nová kalkulace</h4>
    <p>Pouze aktuální zákazník a produkty z předchozí objednávky. Zadejte nové množství všech položek. Použijí se aktuální standardní obchodní podmínky, nikoli dřívější ruční sleva. Datum, adresa, kontakt ani potvrzení se nepřenášejí. Uložení kalkulace nevytvoří objednávku.</p>
    <button type="button" disabled={busy} onClick={onClose}>Zavřít</button>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {!suggestions&&!error&&<p>Načítání…</p>}
    {suggestions&&<form className="crm-form" onSubmit={calculate}>
      <strong>{suggestions.customer.name} · {suggestions.customer.code}</strong>
      {suggestions.products.map(p=><label key={p.id}>{p.sku} · {p.name} ({p.unit==="m3"?"m³":p.unit})<input type="number" required min={p.unit==="ks"||p.unit==="trip"?"1":".001"} step={p.unit==="ks"||p.unit==="trip"?"1":".001"} max="999999.999" disabled={busy} value={quantities[p.id]??""} onChange={e=>{setQuantities(q=>({...q,[p.id]:e.target.value}));setPreview(null);setError("");}}/></label>)}
      <button disabled={busy}>Přepočítat aktuální ceny</button>
    </form>}
    {preview&&<section><h4>Nový cenový náhled (bez DPH)</h4>{preview.result.snapshot.lines.map(l=><p key={l.product_id}>{l.name} · {l.quantity} {l.unit} · {money(l.unit_price)} / MJ · {money(l.net)}</p>)}<p>Úprava ceny: {money(preview.result.snapshot.adjustment)}</p><p><strong>Celkem: {money(preview.result.snapshot.total)}</strong></p><button type="button" disabled={busy} onClick={()=>void save()}>Uložit novou kalkulaci a pokračovat</button></section>}
  </section>;
}
