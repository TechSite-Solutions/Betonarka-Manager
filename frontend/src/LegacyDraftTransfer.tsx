import {useState,type FormEvent} from "react";
import {LegacySourcePicker} from "./LegacySourcePicker";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Mapping={plant_id:string;customer_id:string;product_id:string;quantity:string;scheduled_local:string};
type Preview={fingerprint:string;customer_name:string;product_name:string;quantity:string;current_net_total:string;delivery:{address:string;contact_name:string;phone:string;email:string};scheduled_local:string};
type Saved={order_id:string;status:string;persisted:boolean};
export function LegacyDraftTransfer({base,request,sourceId,mapping,canManageSources}:{base:string;request:Request;sourceId:string;mapping:Mapping;canManageSources:boolean}){
  const [namespace,setNamespace]=useState("");
  const [address,setAddress]=useState("");
  const [reason,setReason]=useState("");
  const [confirmed,setConfirmed]=useState(false);
  const [review,setReview]=useState<{preview:Preview;payload:object;key:string}|null>(null);
  const [saved,setSaved]=useState<Saved|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  function reset(){setConfirmed(false);setReview(null);setError("");}
  async function prepare(e:FormEvent){
    e.preventDefault();if(!namespace||!confirmed||busy||saved)return;setBusy(true);setError("");setReview(null);
    try{
      const digest=await crypto.subtle.digest("SHA-256",new TextEncoder().encode(sourceId));
      const source_key=Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,"0")).join("");
      const payload={...mapping,namespace,source_key,address,reason,confirm_concrete_only:true};
      const preview=await request<Preview>(base+"orders/legacy-draft/",{...payload,action:"preview"});
      setReview({preview,payload,key:crypto.randomUUID()});
    }catch(e){setError(e instanceof Error?e.message:"Náhled převodu nelze vytvořit.");}finally{setBusy(false);}
  }
  async function save(){
    if(!review||busy||saved)return;setBusy(true);setError("");
    try{setSaved(await request<Saved>(base+"orders/legacy-draft/",{...review.payload,action:"save",fingerprint:review.preview.fingerprint,request_id:review.key}));}
    catch(e){setError(e instanceof Error?e.message:"Převod nelze dokončit.");}finally{setBusy(false);}
  }
  return <section className="crm-notes"><h4>Převod jediného řádku do rozpracované objednávky</h4>
    <p>Vyberte registrovaný zdroj. Původní ID řádku se odesílá pouze jako SHA-256. Zadáte ověřenou adresu a použije se aktuální hlavní kontakt zákazníka. Žádné původní stavy, ceny, služby ani poznámky se nepřenášejí.</p>
    {!saved&&<LegacySourcePicker base={base} request={request} value={namespace} onChange={value=>{setNamespace(value);reset();}} disabled={busy} canManage={canManageSources}/>}
    {!saved&&<form className="crm-form" onSubmit={prepare}>
      <label>Ověřená adresa dodání<input required maxLength={500} disabled={busy} value={address} onChange={e=>{setAddress(e.target.value);reset();}}/></label>
      <label>Důvod převodu (bez osobních údajů)<input required maxLength={500} disabled={busy} value={reason} onChange={e=>{setReason(e.target.value);reset();}}/></label>
      <label className="crm-inline"><input type="checkbox" required disabled={busy} checked={confirmed} onChange={e=>{setConfirmed(e.target.checked);setReview(null);}}/> Ověřil/a jsem stabilní zdroj, jedinečnost řádku a že objednávka obsahuje pouze tento beton bez dalších služeb či historického plnění.</label>
      <button disabled={busy||!confirmed||!namespace}>Připravit náhled převodu</button>
    </form>}
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {review&&!saved&&<><p>{review.preview.customer_name} · {review.preview.product_name} · {review.preview.quantity} m³ · {review.preview.current_net_total} Kč bez DPH</p><p>{review.preview.scheduled_local} · {review.preview.delivery.address}</p><p>Aktuální hlavní kontakt: {review.preview.delivery.contact_name} · {review.preview.delivery.phone} · {review.preview.delivery.email}</p><button type="button" disabled={busy} onClick={()=>void save()}>Potvrdit vytvoření rozpracované objednávky</button></>}
    {saved&&<p role="status">Záznam převeden: {saved.order_id} · {({draft:"Rozpracováno",planned:"Interně naplánováno",cancelled:"Zrušeno"} as Record<string,string>)[saved.status]??saved.status}. Obnovte seznam objednávek. Převedený zdrojový řádek nelze znovu převést ani po zrušení objednávky.</p>}
  </section>;
}
