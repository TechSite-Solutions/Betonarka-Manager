import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Entry={id:string;category:string;period_start:string;period_end:string;source:string;document:string;line_reference:string;amount:string;reason:string;author:string;created_at:string};
type Report={entries:Entry[];page:number;has_next:boolean;from:string|null;until_exclusive:string|null};
const labels:Record<string,string>={energy:"Energie",labor:"Práce",fuel:"Palivo",external_transport:"Externí doprava",direct_service:"Služby",depreciation:"Odpisy",overhead:"Režie"};
const fresh=()=>({category:"energy",period_start:"",period_end:"",source:"",document:"",line_reference:"1",amount:"",reason:"",request_id:crypto.randomUUID(),confirm_evidence_only:false});
export function SharedCosts({base,canRecord,request}:{base:string;canRecord:boolean;request:Request}){
  const [draft,setDraft]=useState(fresh);
  const [filter,setFilter]=useState({from:"",until_exclusive:""});
  const [applied,setApplied]=useState({from:"",until_exclusive:""});
  const [report,setReport]=useState<Report|null>(null);
  const [page,setPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  const url=base+"shared-costs/";
  useEffect(()=>{
    let stop=false;setReport(null);setError("");
    const params=new URLSearchParams({page:String(page)});
    if(applied.from||applied.until_exclusive){params.set("from",applied.from);params.set("until_exclusive",applied.until_exclusive);}
    request<Report>(url+"?"+params).then(r=>{if(!stop)setReport(r);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Náklady nelze načíst.");});
    return()=>{stop=true;};
  },[url,page,applied,revision]);
  useEffect(()=>{if(!canRecord)setDraft(fresh());},[canRecord]);
  function change(key:"category"|"period_start"|"period_end"|"source"|"document"|"line_reference"|"amount"|"reason",value:string){setDraft(d=>({...d,[key]:value,request_id:crypto.randomUUID(),confirm_evidence_only:false}));setNotice("");}
  async function submit(e:FormEvent){
    e.preventDefault();if(!canRecord||busy||!draft.confirm_evidence_only)return;
    setBusy(true);setError("");setNotice("");
    try{await request<Entry>(url,draft);setDraft(fresh());setPage(1);setApplied({from:"",until_exclusive:""});setFilter({from:"",until_exclusive:""});setReport(null);setRevision(n=>n+1);setNotice("Podklad byl zaznamenán bez rozdělení nákladu.");}
    catch(e){setError(e instanceof Error?e.message:"Podklad nelze uložit.");}finally{setBusy(false);}
  }
  return <section className="crm-notes inventory"><h3>Evidence společných nákladů betonárny</h3>
    <p>Doklady za období čekají na vypořádání. Žádné automatické rozdělení, změna skutečných nákladů zakázky ani účetní zápis. Nepoužívejte osobní mzdové údaje. Konec období je výlučný (např. leden 1. 1. až 1. 2.).</p>
    <form className="crm-form" onSubmit={e=>{e.preventDefault();setPage(1);setReport(null);setApplied({...filter});}}>
      <label>Překryv od<input type="date" disabled={busy} value={filter.from} onChange={e=>setFilter({...filter,from:e.target.value})}/></label>
      <label>Překryv do (bez koncového dne)<input type="date" disabled={busy} value={filter.until_exclusive} onChange={e=>setFilter({...filter,until_exclusive:e.target.value})}/></label>
      <button disabled={busy||(!filter.from!==!filter.until_exclusive)}>Filtrovat</button>
      <button type="button" disabled={busy} onClick={()=>{setFilter({from:"",until_exclusive:""});setApplied({from:"",until_exclusive:""});setPage(1);}}>Všechny doklady</button>
    </form>
    <button type="button" disabled={busy} onClick={()=>setRevision(n=>n+1)}>Obnovit</button>
    {notice&&<p role="status">{notice}</p>}{error&&<p role="alert" className="crm-error">{error}</p>}
    {!report&&!error&&<p>Načítání…</p>}{report&&<><p>Celé částky překrývajících se dokladů, nikoli součet nákladů vybraného období.</p>
    {!report.entries.length&&<p>Žádné doklady.</p>}{report.entries.map(r=><details key={r.id}><summary>{labels[r.category]??r.category} · {r.amount.replace(".",",")} Kč bez DPH · {r.period_start} až {r.period_end} · Čeká na vypořádání</summary><p>{r.source} / {r.document} / {r.line_reference} · {r.reason} · {r.author} · {new Date(r.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</p></details>)}
    <div className="crm-pages"><button type="button" disabled={busy||page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button type="button" disabled={busy||!report.has_next} onClick={()=>setPage(n=>n+1)}>Další</button></div></>}
    {canRecord&&<form className="crm-form" onSubmit={submit}><h4>Zapsat doložený společný náklad</h4>
      <label>Kategorie<select disabled={busy} value={draft.category} onChange={e=>change("category",e.target.value)}>{Object.entries(labels).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
      <label>Období od<input type="date" required disabled={busy} value={draft.period_start} onChange={e=>change("period_start",e.target.value)}/></label>
      <label>Období do (výlučně)<input type="date" required disabled={busy} value={draft.period_end} onChange={e=>change("period_end",e.target.value)}/></label>
      <label>Zdroj<input required maxLength={80} disabled={busy} value={draft.source} onChange={e=>change("source",e.target.value)}/></label>
      <label>Doklad<input required maxLength={100} disabled={busy} value={draft.document} onChange={e=>change("document",e.target.value)}/></label>
      <label>Položka dokladu<input required maxLength={40} disabled={busy} value={draft.line_reference} onChange={e=>change("line_reference",e.target.value)}/></label>
      <label>Částka bez DPH (Kč)<input type="number" required min=".01" step=".01" disabled={busy} value={draft.amount} onChange={e=>change("amount",e.target.value)}/></label>
      <label>Důvod a vztah k betonárně<input required maxLength={500} disabled={busy} value={draft.reason} onChange={e=>change("reason",e.target.value)}/></label>
      <label className="crm-inline"><input type="checkbox" required disabled={busy} checked={draft.confirm_evidence_only} onChange={e=>setDraft(d=>({...d,confirm_evidence_only:e.target.checked}))}/> Potvrzuji pouze evidenci doloženého nákladu této betonárny bez rozdělení nebo účtování.</label>
      <button disabled={busy||!draft.confirm_evidence_only}>Zapsat podklad</button><button type="button" disabled={busy} onClick={()=>setDraft(fresh())}>Vymazat formulář</button>
    </form>}
  </section>;
}
