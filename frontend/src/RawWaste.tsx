import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Source={id:string;code:string;name:string;product_id:string;product_name:string;sku:string;unit:string};
type Observation={id:string;storage_id:string;storage_code:string;product_name:string;sku:string;unit:string;quantity:string;reference:string;reason:string;author:string;created_at:string;reconciliation_status:string;ledger_posted_by_observation:boolean};
type LedgerMovement={id:string;sequence:number;kind:string;delta:string;balance:string;reverses:string|null;reason:string;author:string;created_at:string;is_reversed:boolean;batch_linked:boolean;purchase_linked:boolean;same_issue_quantity:boolean};
type LedgerReview={observation:Observation;book_balance:string|null;storage_unit:string;unit_matches:boolean;movements:LedgerMovement[];has_next:boolean;page:number;basis:string};
type Draft={source:Source;quantity:string;reference:string;reason:string;request_id:string;confirmed:boolean};
const unit=(u:string)=>u==="m3"?"m³":u;
const fmt=(n:string,u:string)=>Number(n).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" "+unit(u);
const movementLabels:Record<string,string>={count:"Inventura",receipt:"Příjem",issue:"Výdej",reversal:"Storno"};
function LossLedgerReview({url,observation,request}:{url:string;observation:Observation;request:Request}){
  const [page,setPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [data,setData]=useState<LedgerReview|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stop=false;setData(null);setError("");
    request<LedgerReview>(url+observation.id+"/ledger-review/?page="+page).then(v=>{if(!stop)setData(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Pohyby nelze načíst.");});
    return()=>{stop=true;};
  },[url,observation.id,page,revision]);
  return <section className="crm-notes"><h4>Porovnání skladových pohybů · {observation.reference}</h4>
    <p>Změřená ztráta: {fmt(observation.quantity,observation.unit)}. Shoda množství neprokazuje, že jde o stejnou ztrátu. Záznam čeká na vypořádání. Nic se neodepisuje ani nepotvrzuje.</p>
    <button type="button" onClick={()=>setRevision(n=>n+1)}>Obnovit porovnání</button>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {!data&&!error&&<p>Načítání pohybů…</p>}
    {data&&<><p>Evidovaná zásoba: {data.book_balance===null?"Neznámá":fmt(data.book_balance,data.storage_unit)}</p>
      {!data.unit_matches&&<p role="alert">Jednotka se neshoduje. Množství nelze přímo porovnat.</p>}
      <p>Zobrazená je pouze aktuální stránka pohybů daného místa, nikoli výsledek vypořádání.</p>
      {!data.movements.length&&<p>Na této stránce nejsou pohyby.</p>}
      {data.movements.map(m=><details key={m.id}><summary>#{m.sequence} · {movementLabels[m.kind]??m.kind} · {fmt(m.delta,data.storage_unit)}</summary><p>{new Date(m.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {m.author} · {m.reason}</p><p>Pohyb: {m.id} · Zůstatek po pohybu: {fmt(m.balance,data.storage_unit)}</p>{m.same_issue_quantity&&<p>Stejné množství výdeje — nikoli důkaz shody.</p>}{m.is_reversed&&<p>Pohyb byl stornován.</p>}{m.reverses&&<p>Stornuje pohyb: {m.reverses}</p>}{m.batch_linked&&<p>Výdej je součástí výrobní dávky.</p>}{m.purchase_linked&&<p>Příjem je součástí nákupního dokladu.</p>}</details>)}
      <div className="crm-pages"><button type="button" disabled={page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí pohyby</button><span>{page}</span><button type="button" disabled={!data.has_next} onClick={()=>setPage(n=>n+1)}>Další pohyby</button></div>
    </>}
  </section>;
}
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
  const [review,setReview]=useState<Observation|null>(null);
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
      {sources?.storages.map(s=><button type="button" className="crm-person" key={s.id} disabled={busy} onClick={()=>{setReview(null);setDraft({source:s,quantity:"",reference:"",reason:"",request_id:crypto.randomUUID(),confirmed:false});setError("");setNotice("");}}>{s.code} · {s.product_name} · {unit(s.unit)}</button>)}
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
    <h4>Historie měření</h4><button type="button" disabled={busy||!!draft} onClick={()=>{setError("");setNotice("");setReview(null);setRevision(n=>n+1);}}>Obnovit</button>
    {history&&!history.observations.length&&<p>Žádná měření ztrát.</p>}
    {history?.observations.map(w=><details key={w.id}><summary>{w.reference} · {w.storage_code} · {w.product_name} · {fmt(w.quantity,w.unit)}</summary><p>{w.author} · {new Date(w.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {w.reason}</p><p role="status">Čeká na vypořádání. Tímto záznamem nebyl proveden skladový pohyb.</p><button type="button" disabled={busy||!!draft} onClick={()=>setReview(w)}>Porovnat skladové pohyby</button></details>)}
    {review&&<><button type="button" onClick={()=>setReview(null)}>Skrýt porovnání</button><LossLedgerReview key={url+review.id} url={url} observation={review} request={request}/></>}
    <div className="crm-pages"><button type="button" disabled={busy||!!draft||page<=1} onClick={()=>{setReview(null);setPage(n=>n-1);}}>Předchozí</button><span>{page}</span><button type="button" disabled={busy||!!draft||!history?.has_next} onClick={()=>{setReview(null);setPage(n=>n+1);}}>Další</button></div>
  </section>;
}
