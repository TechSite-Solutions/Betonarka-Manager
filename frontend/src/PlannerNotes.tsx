import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Item={id:string;day:string;kind:string;priority:string;text:string;closed:boolean;version:number;author:string;updated_by:string;updated_at:string};
type History={action:string;actor:string;reason:string;created_at:string;before:Record<string,unknown>;after:Record<string,unknown>};
type Detail=Item&{history:History[]};
type Page={items:Item[];page:number;week:string;has_next:boolean};
const priorities:Record<string,string>={normal:"Běžné",reminder:"NEZAPOMEŇ",urgent:"VELMI DŮLEŽITÉ"};
const actions:Record<string,string>={"planner_item.created":"Vytvořeno","planner_item.changed":"Upraveno","planner_item.closed":"Uzavřeno","planner_item.reopened":"Znovu otevřeno"};
const local=(s:string)=>new Date(s).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"});
const endOfWeek=(week:string)=>{const d=new Date(week+"T12:00:00Z");d.setUTCDate(d.getUTCDate()+6);return d.toISOString().slice(0,10);};
export function PlannerNotes({url,week,canWrite,request}:{url:string;week:string;canWrite:boolean;request:Request}){
  const fresh=()=>({day:week,kind:"task",priority:"normal",text:"",request_id:crypto.randomUUID()});
  const [draft,setDraft]=useState(fresh);
  const [creating,setCreating]=useState(false);
  const [page,setPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [result,setResult]=useState<Page|null>(null);
  const [selected,setSelected]=useState("");
  const [detail,setDetail]=useState<Detail|null>(null);
  const [edit,setEdit]=useState<{action:string;version:number;day:string;priority:string;text:string;reason:string}|null>(null);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  useEffect(()=>{
    let stopped=false;setResult(null);
    request<Page>(url+"?"+new URLSearchParams({week,page:String(page)})).then(r=>{if(!stopped)setResult(r);}).catch(e=>{if(!stopped)setError(e instanceof Error?e.message:"Položky nelze načíst.");});
    return()=>{stopped=true;};
  },[url,week,page,revision]);
  useEffect(()=>{
    let stopped=false;setDetail(null);
    if(selected)request<Detail>(url+selected+"/").then(r=>{if(!stopped)setDetail(r);}).catch(e=>{if(!stopped)setError(e instanceof Error?e.message:"Položku nelze načíst.");});
    return()=>{stopped=true;};
  },[url,selected,revision]);
  useEffect(()=>{if(!canWrite){setCreating(false);setEdit(null);setDraft(fresh());}},[canWrite]);
  const changeDraft=(key:"day"|"kind"|"priority"|"text",value:string)=>setDraft(d=>({...d,[key]:value,request_id:crypto.randomUUID()}));
  async function create(e:FormEvent){
    e.preventDefault();if(!canWrite||busy)return;setBusy(true);setError("");
    try{const row=await request<Item>(url,draft);setCreating(false);setDraft(fresh());setSelected(row.id);setPage(1);setRevision(n=>n+1);}
    catch(e){setError(e instanceof Error?e.message:"Položku nelze uložit.");}finally{setBusy(false);}
  }
  async function save(e:FormEvent){
    e.preventDefault();if(!canWrite||busy||!edit||!detail||detail.id!==selected)return;setBusy(true);setError("");
    try{await request<Detail>(url+selected+"/",edit);setEdit(null);setRevision(n=>n+1);}
    catch(e){setError(e instanceof Error?e.message:"Změnu nelze uložit.");}finally{setBusy(false);}
  }
  function begin(action:string){if(detail)setEdit({action,version:detail.version,day:detail.day,priority:detail.priority,text:detail.text,reason:""});}
  const current=result?.week===week&&result.page===page?result:null;
  return <section className="dispatch-edit"><h3>Poznámky a úkoly týdne</h3><p>Interní položky betonárny. Nemění termíny, objednávky ani výrobu. Neuvádějte citlivé údaje; do historie se nekopíruje text poznámky.</p>
    <div className="dispatch-toolbar"><button type="button" disabled={busy} onClick={()=>{setEdit(null);setCreating(false);setError("");setRevision(n=>n+1);}}>Obnovit</button>{canWrite&&<button type="button" disabled={busy||!!edit||creating} onClick={()=>{setSelected("");setCreating(true);setDraft(fresh());setError("");}}>+ Nová položka</button>}</div>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {creating&&canWrite&&<form className="crm-form" onSubmit={create}>
      <label>Datum<input type="date" required min={week} max={endOfWeek(week)} disabled={busy} value={draft.day} onChange={e=>changeDraft("day",e.target.value)}/></label>
      <label>Druh<select disabled={busy} value={draft.kind} onChange={e=>changeDraft("kind",e.target.value)}><option value="task">Úkol</option><option value="note">Poznámka</option></select></label>
      <label>Priorita<select disabled={busy} value={draft.priority} onChange={e=>changeDraft("priority",e.target.value)}>{Object.entries(priorities).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
      <label>Text<textarea required maxLength={1000} disabled={busy} value={draft.text} onChange={e=>changeDraft("text",e.target.value)}/></label>
      <button disabled={busy}>Uložit</button><button type="button" disabled={busy} onClick={()=>setCreating(false)}>Zrušit</button></form>}
    {!current&&!error&&<p>Načítání…</p>}{current&&!current.items.length&&<p>Žádné položky na této stránce.</p>}
    {current?.items.map(row=><div className={"dispatch-order "+(row.closed?"cancelled":"")} key={row.id}><button type="button" className="dispatch-open" disabled={busy||!!edit||creating} onClick={()=>{setSelected(row.id);setError("");}}><strong>{row.day} · {priorities[row.priority]} · {row.kind==="task"?"Úkol":"Poznámka"}{row.closed?" · Uzavřeno":""}</strong><span style={{whiteSpace:"pre-wrap"}}>{row.text}</span><small>{row.updated_by} · {local(row.updated_at)}</small></button></div>)}
    <div className="crm-pages"><button type="button" disabled={busy||!!edit||creating||page<=1} onClick={()=>{setSelected("");setPage(n=>n-1);}}>Předchozí</button><span>{page}</span><button type="button" disabled={busy||!!edit||creating||!current?.has_next} onClick={()=>{setSelected("");setPage(n=>n+1);}}>Další</button></div>
    {detail&&detail.id===selected&&!creating&&<article className="crm-notes"><h4>{detail.day} · {priorities[detail.priority]} · {detail.closed?"Uzavřeno":"Otevřeno"}</h4><p style={{whiteSpace:"pre-wrap"}}>{detail.text}</p><small>Autor: {detail.author} · Verze {detail.version}</small>
      {!edit&&<div>{canWrite&&!detail.closed&&<button type="button" disabled={busy} onClick={()=>begin("edit")}>Upravit</button>}{canWrite&&<button type="button" disabled={busy} onClick={()=>begin(detail.closed?"reopen":"close")}>{detail.closed?"Znovu otevřít":detail.kind==="task"?"Splněno":"Uzavřít"}</button>}<button type="button" disabled={busy} onClick={()=>setSelected("")}>Skrýt detail</button></div>}
      {edit&&canWrite&&<form className="crm-form" onSubmit={save}><h4>{edit.action==="edit"?"Úprava položky":edit.action==="close"?"Uzavření položky":"Znovu otevřít"}</h4>
        {edit.action==="edit"&&<><label>Datum<input type="date" required min={week} max={endOfWeek(week)} disabled={busy} value={edit.day} onChange={e=>setEdit({...edit,day:e.target.value})}/></label><label>Priorita<select disabled={busy} value={edit.priority} onChange={e=>setEdit({...edit,priority:e.target.value})}>{Object.entries(priorities).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label><label>Text<textarea required maxLength={1000} disabled={busy} value={edit.text} onChange={e=>setEdit({...edit,text:e.target.value})}/></label></>}
        <label>Důvod změny<input required maxLength={500} disabled={busy} value={edit.reason} onChange={e=>setEdit({...edit,reason:e.target.value})}/></label><button disabled={busy}>Potvrdit</button><button type="button" disabled={busy} onClick={()=>setEdit(null)}>Zrušit</button></form>}
      <details><summary>Historie změn</summary>{detail.history.map((h,i)=><p key={i}>{actions[h.action]??h.action} · {h.actor} · {local(h.created_at)} · {h.reason}{h.after.text_changed?" · Text změněn":""}{typeof h.before.day==="string"&&h.before.day!==h.after.day?" · "+String(h.before.day)+" → "+String(h.after.day):""}{typeof h.before.priority==="string"&&h.before.priority!==h.after.priority?" · "+String(priorities[String(h.before.priority)])+" → "+String(priorities[String(h.after.priority)]):""}</p>)}</details>
    </article>}
  </section>;
}
