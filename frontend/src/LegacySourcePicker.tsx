import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Source={id:string;namespace:string;label:string;author:string;created_at:string};
type Page={sources:Source[];unregistered_namespaces:string[];page:number;has_next:boolean};

export function LegacySourcePicker({base,request,value,onChange,disabled,canManage}:{base:string;request:Request;value:string;onChange:(value:string)=>void;disabled:boolean;canManage:boolean}){
  const [page,setPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [result,setResult]=useState<Page|null>(null);
  const [created,setCreated]=useState<Source|null>(null);
  const [form,setForm]=useState<{existing_namespace:string|null;request_id:string}|null>(null);
  const [label,setLabel]=useState("");
  const [reason,setReason]=useState("");
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const url=base+"orders/legacy-sources/";
  useEffect(()=>{
    let active=true;setResult(null);setError("");
    request<Page>(url+"?page="+page).then(v=>{if(active)setResult(v);})
      .catch(e=>{if(active)setError(e instanceof Error?e.message:"Zdroje nelze načíst.");});
    return()=>{active=false;};
  },[url,page,revision]);
  function begin(namespace:string|null){
    onChange("");setCreated(null);setForm({existing_namespace:namespace,request_id:crypto.randomUUID()});
    setLabel("");setReason("");setConfirmed(false);setError("");
  }
  function changed(){setConfirmed(false);if(form)setForm({...form,request_id:crypto.randomUUID()});}
  async function save(e:FormEvent){
    e.preventDefault();if(!form||!confirmed||busy||disabled)return;setBusy(true);setError("");
    try{
      const source=await request<Source>(url,{...form,label,reason,confirm_identity:true});
      setCreated(source);onChange(source.namespace);setForm(null);setPage(1);setRevision(n=>n+1);
    }catch(e){setError(e instanceof Error?e.message:"Zdroj nelze registrovat.");}finally{setBusy(false);}
  }
  const sources=[...(result?.sources??[])];
  if(created&&!sources.some(s=>s.namespace===created.namespace))sources.push(created);
  return <section className="crm-notes"><h5>Zdroj původního plánovače</h5>
    <p>Pro všechny zálohy stejného plánovače vyberte stejný zdroj. Registrace potvrzuje ruční kontrolu správcem; neověřuje pravost souboru.</p>
    {!form&&<><label>Registrovaný zdroj<select required value={value} disabled={disabled||busy||!result} onChange={e=>onChange(e.target.value)}><option value="">Vyberte zdroj</option>{sources.map(s=><option key={s.id} value={s.namespace}>{s.label}</option>)}</select></label>
      {value&&<small>Identifikátor zdroje: {value}</small>}
      {result&&!sources.length&&<p>Žádný registrovaný zdroj na této stránce. Registraci provádí oprávněný správce.</p>}
      <div className="crm-pages"><button type="button" disabled={disabled||busy||!result||page<=1} onClick={()=>{onChange("");setCreated(null);setPage(n=>n-1);}}>Předchozí zdroje</button><span>{page}</span><button type="button" disabled={disabled||busy||!result?.has_next} onClick={()=>{onChange("");setCreated(null);setPage(n=>n+1);}}>Další zdroje</button><button type="button" disabled={disabled||busy} onClick={()=>{onChange("");setCreated(null);setRevision(n=>n+1);}}>Obnovit zdroje</button></div>
      {!!result?.unregistered_namespaces.length&&<><p>Dříve použité zdroje čekající na registraci. Jejich původní identifikátor musí zůstat zachován:</p>{result.unregistered_namespaces.map(n=><p key={n}>{n} {canManage&&<button type="button" disabled={disabled||busy} onClick={()=>begin(n)}>Prověřit a registrovat tento zdroj</button>}</p>)}</>}
      {canManage&&<button type="button" disabled={disabled||busy||!result} onClick={()=>begin(null)}>Registrovat jiný původní plánovač</button>}
    </>}
    {form&&canManage&&<form className="crm-form" onSubmit={save}>
      <p>{form.existing_namespace?"Zachová se dřívější identifikátor: "+form.existing_namespace:"Nový identifikátor přidělí server. Nevytvářejte nový zdroj pro další zálohu stejného plánovače."}</p>
      <label>Název zdroje (bez osobních údajů)<input required maxLength={120} disabled={disabled||busy} value={label} onChange={e=>{setLabel(e.target.value);changed();}}/></label>
      <label>Důvod registrace<input required maxLength={500} disabled={disabled||busy} value={reason} onChange={e=>{setReason(e.target.value);changed();}}/></label>
      <label className="crm-inline"><input type="checkbox" required disabled={disabled||busy} checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> Zkontroloval/a jsem všechny stávající zdroje a ověřil/a identitu původního plánovače. Registraci nelze běžně přepsat ani odstranit.</label>
      <button disabled={disabled||busy||!confirmed}>Potvrdit registraci zdroje</button><button type="button" disabled={disabled||busy} onClick={()=>setForm(null)}>Zpět k výběru</button>
    </form>}
    {error&&<p role="alert" className="crm-error">{error}</p>}
  </section>;
}
