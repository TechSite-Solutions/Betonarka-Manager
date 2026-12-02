import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Source={id:string;code:string;name:string;product_id:string;product_name:string;sku:string;unit:string};
type Observation={id:string;storage_id:string;storage_code:string;product_name:string;sku:string;unit:string;quantity:string;reference:string;reason:string;author:string;created_at:string;reconciliation_status:string;ledger_posted_by_observation:boolean};
type Draft={source:Source;quantity:string;reference:string;reason:string;request_id:string;confirmed:boolean};
const unit=(u:string)=>u==="m3"?"m³":u;
const fmt=(n:string,u:string)=>Number(n).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" "+unit(u);
export function RawWaste({base,canRecord,request}:{base:string;canRecord:boolean;request:Request}){
  const url=base+"raw-waste/";
  const [history,setHistory]=useState<{observations:Observation[];has_next:boolean}|null>(null);
  const [sources,setSources]=useState<{storages:Source[];has_next:boolean}|null>(null);
  const [page,setPage]=useState(1);
  const [sourcePage,setSourcePage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [draft,setDraft]=useState<Draft|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [sourceError,setSourceError]=useState("");
  const [notice,setNotice]=useState("");
  useEffect(()=>{
    let stop=false;setHistory(null);
    request<{observations:Observation[];has_next:boolean}>(url+"?page="+page)
      .then(v=>{if(!stop)setHistory(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Evidenci nelze načíst.");});
    return()=>{stop=true;};
  },[url,page,revision]);
  useEffect(()=>{
    let stop=false;setSources(null);setSourceError("");
    if(canRecord)request<{storages:Source[];has_next:boolean}>(url+"options/?page="+sourcePage)
      .then(v=>{if(!stop)setSources(v);}).catch(e=>{if(!stop)setSourceError(e instanceof Error?e.message:"Místa surovin nelze načíst.");});
    else setDraft(null);
    return()=>{stop=true;};
  },[url,sourcePage,canRecord,revision]);
  function edit(changes:Partial<Draft>){if(draft)setDraft({...draft,...changes,request_id:crypto.randomUUID()});}
  async function save(e:FormEvent){
    e.preventDefault();if(!draft||!draft.confirmed||!canRecord)return;
    setBusy(true);setError("");setNotice("");
    try{
      await request<Observation>(url,{storage_id:draft.source.id,unit:draft.source.unit,quantity:draft.quantity,
        reference:draft.reference,reason:draft.reason,request_id:draft.request_id,confirm_measured:true});
      setDraft(null);setPage(1);setRevision(n=>n+1);setNotice("Měření uloženo. Sklad se nezměnil.");
    }catch(e){setError(e instanceof Error?e.message:"Ztrátu nelze evidovat.");}
    finally{setBusy(false);}
  }
  return <section className="crm-notes inventory">
    <h3>Evidence ztrát surovin</h3>
    <p>Pouze skutečně změřené ztráty surovin čekající na vypořádání. Zápis není výdej ani inventura, nemění stav skladu, ocenění či výrobní dávku. Zatím není ověřeno, zda byla ztráta již zaúčtována jinou operací.</p>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {notice&&<p role="status">{notice}</p>}
    {canRecord&&!draft&&<><h4>Vyberte místo měření</h4>
      {sourceError&&<p role="alert">{sourceError}</p>}
      {sources?.storages.map(s=><button type="button" className="crm-person" key={s.id} disabled={busy} onClick={()=>{setDraft({source:s,quantity:"",reference:"",reason:"",request_id:crypto.randomUUID(),confirmed:false});setError("");setNotice("");}}>{s.code} · {s.product_name} · {unit(s.unit)}</button>)}
      {sources&&!sources.storages.length&&<p>Žádné vhodné místo surovin.</p>}
      <div className="crm-pages"><button type="button" disabled={busy||sourcePage<=1} onClick={()=>setSourcePage(n=>n-1)}>Předchozí místa</button><span>{sourcePage}</span><button type="button" disabled={busy||!sources?.has_next} onClick={()=>setSourcePage(n=>n+1)}>Další místa</button></div>
    </>}
    {canRecord&&draft&&<form className="crm-form" onSubmit={save}>
      <h4>{draft.source.code} · {draft.source.product_name}</h4>
      <label>Změřená ztráta ({unit(draft.source.unit)})<input type="number" min=".001" max="999999999999.999" step=".001" required disabled={busy} value={draft.quantity} onChange={e=>edit({quantity:e.target.value})}/></label>
      <label>Jedinečné číslo dokladu měření (v rámci betonárny)<input required maxLength={80} disabled={busy} value={draft.reference} onChange={e=>edit({reference:e.target.value})}/></label>
      <label>Důvod / popis měření<input required maxLength={500} disabled={busy} value={draft.reason} onChange={e=>edit({reason:e.target.value})}/></label>
      <label className="crm-inline"><input type="checkbox" required disabled={busy} checked={draft.confirmed} onChange={e=>setDraft({...draft,confirmed:e.target.checked})}/> Potvrzuji skutečné měření, nikoli odhad.</label>
      <p>Neprovádějte další výdej jen na základě tohoto záznamu. Nejdříve ověřte předchozí pohyby a schválený postup vypořádání.</p>
      <button disabled={busy||!draft.confirmed}>Uložit evidenci ztráty</button><button type="button" disabled={busy} onClick={()=>setDraft(null)}>Zpět</button>
    </form>}
    <h4>Historie měření</h4><button type="button" disabled={busy||!!draft} onClick={()=>{setError("");setNotice("");setRevision(n=>n+1);}}>Obnovit</button>
    {history&&!history.observations.length&&<p>Žádná měření ztrát.</p>}
    {history?.observations.map(w=><details key={w.id}><summary>{w.reference} · {w.storage_code} · {w.product_name} · {fmt(w.quantity,w.unit)}</summary><p>{w.author} · {new Date(w.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {w.reason}</p><p role="status">Čeká na vypořádání. Tímto záznamem nebyl proveden skladový pohyb.</p></details>)}
    <div className="crm-pages"><button type="button" disabled={busy||!!draft||page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button type="button" disabled={busy||!!draft||!history?.has_next} onClick={()=>setPage(n=>n+1)}>Další</button></div>
  </section>;
}
