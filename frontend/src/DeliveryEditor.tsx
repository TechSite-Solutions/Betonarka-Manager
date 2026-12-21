import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Snapshot={address:string;site_name:string;contact_name:string;phone:string;email:string};
type Choices={sites:{id:string;name:string;address:string}[];contacts:{id:string;name:string;phone:string;email:string}[];main:{name:string;phone:string;email:string}};
type Options={order_id:string;version:number;eligible:boolean;blocked_reason:string|null;delivery:Snapshot;choices:Choices|null;source_fingerprint:string|null};
const fresh=()=>({address_mode:"keep",contact_mode:"keep",site_id:"",contact_id:"",address:"",contact_name:"",phone:"",email:"",reason:"",confirm_delivery_change:false});
export function DeliveryEditor({url,orderId,request,onBusy,onClose,onSaved}:{url:string;orderId:string;request:Request;onBusy:(busy:boolean)=>void;onClose:()=>void;onSaved:()=>void}){
  const [options,setOptions]=useState<Options|null>(null);
  const [draft,setDraft]=useState(fresh);
  const [revision,setRevision]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stop=false;setOptions(null);setError("");setDraft(fresh());
    request<Options>(url).then(r=>{if(!stop){setOptions(r);setDraft({...fresh(),address:r.delivery.address,contact_name:r.delivery.contact_name,phone:r.delivery.phone,email:r.delivery.email});}})
      .catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Údaje dodání nelze načíst.");});
    return()=>{stop=true;};
  },[url,revision]);
  const change=(key:Exclude<keyof ReturnType<typeof fresh>,"confirm_delivery_change">,value:string)=>setDraft(d=>({...d,[key]:value,confirm_delivery_change:false}));
  async function save(e:FormEvent){
    e.preventDefault();if(!options?.eligible||options.order_id!==orderId||busy||!draft.confirm_delivery_change)return;
    setBusy(true);onBusy(true);setError("");
    try{await request(url,{...draft,version:options.version,source_fingerprint:options.source_fingerprint});onSaved();}
    catch(e){setError(e instanceof Error?e.message:"Údaje dodání nelze uložit.");}
    finally{setBusy(false);onBusy(false);}
  }
  const current=options?.order_id===orderId?options:null;
  return <section className="crm-notes"><h4>Úprava údajů dodání</h4>
    <p>Nemění zákazníka, kalkulaci, cenu ani termín. Změny jsou možné pouze před potvrzením a bez nezrušené dopravy či výroby. Neupravuje adresář zákazníků.</p>
    <button type="button" disabled={busy} onClick={()=>setRevision(n=>n+1)}>Načíst znovu (zahodí rozepsané změny)</button> <button type="button" disabled={busy} onClick={onClose}>Zavřít</button>
    {error&&<p role="alert" className="crm-error">{error}</p>}{!current&&!error&&<p>Načítání…</p>}
    {current&&!current.eligible&&<p role="status">{current.blocked_reason}</p>}
    {current?.eligible&&current.choices&&<form className="crm-form" onSubmit={save}>
      <label>Adresa dodání<select disabled={busy} value={draft.address_mode} onChange={e=>change("address_mode",e.target.value)}><option value="keep">Zachovat uloženou adresu</option><option value="site">Vybrat stavbu zákazníka</option><option value="manual">Jednorázová adresa</option></select></label>
      {draft.address_mode==="keep"&&<p>{current.delivery.address}</p>}
      {draft.address_mode==="site"&&<label>Stavba<select required disabled={busy} value={draft.site_id} onChange={e=>change("site_id",e.target.value)}><option value="">Vyberte stavbu</option>{current.choices.sites.map(s=><option key={s.id} value={s.id}>{s.name} · {s.address}</option>)}</select></label>}
      {draft.address_mode==="manual"&&<label>Adresa<input required maxLength={500} disabled={busy} value={draft.address} onChange={e=>change("address",e.target.value)}/></label>}
      <label>Kontaktní údaje<select disabled={busy} value={draft.contact_mode} onChange={e=>change("contact_mode",e.target.value)}><option value="keep">Zachovat uložený kontakt</option><option value="contact">Vybrat kontakt zákazníka</option><option value="main">Aktuální hlavní kontakt</option><option value="manual">Jednorázový kontakt</option></select></label>
      {draft.contact_mode==="keep"&&<p>{current.delivery.contact_name} · {current.delivery.phone} · {current.delivery.email}</p>}
      {draft.contact_mode==="main"&&<p>{current.choices.main.name} · {current.choices.main.phone} · {current.choices.main.email}</p>}
      {draft.contact_mode==="contact"&&<label>Kontakt<select required disabled={busy} value={draft.contact_id} onChange={e=>change("contact_id",e.target.value)}><option value="">Vyberte kontakt</option>{current.choices.contacts.map(c=><option key={c.id} value={c.id}>{c.name} · {c.phone} · {c.email}</option>)}</select></label>}
      {draft.contact_mode==="manual"&&<><label>Jméno<input required maxLength={200} disabled={busy} value={draft.contact_name} onChange={e=>change("contact_name",e.target.value)}/></label><label>Telefon<input type="tel" maxLength={64} disabled={busy} value={draft.phone} onChange={e=>change("phone",e.target.value)}/></label><label>E-mail<input type="email" maxLength={254} disabled={busy} value={draft.email} onChange={e=>change("email",e.target.value)}/></label></>}
      <label>Důvod změny (bez osobních údajů)<input required maxLength={500} disabled={busy} value={draft.reason} onChange={e=>change("reason",e.target.value)}/></label>
      <label className="crm-inline"><input type="checkbox" required disabled={busy} checked={draft.confirm_delivery_change} onChange={e=>setDraft({...draft,confirm_delivery_change:e.target.checked})}/> Potvrzuji změnu pouze údajů dodání této objednávky.</label>
      <button disabled={busy||!draft.confirm_delivery_change||(draft.address_mode==="keep"&&draft.contact_mode==="keep")}>Uložit údaje dodání</button>
    </form>}
  </section>;
}
