import {useEffect,useState,type FormEvent,type ReactNode} from "react";
import {PlannerDialog} from "./PlannerDialog";
import {PlannerSheetField, usePlannerSheet} from "./PlannerSheet";
import {regularStart, slotFor} from "./plannerSlots";
export type TimedTask = {day:string; time:string};
export type TaskForSlot = (day:string, time:string|null) => {entries:ReactNode[]; add:ReactNode};
type Request=<T>(url:string,data?:object)=>Promise<T>;
type TaskLabels={description:string;category:string;color:string};
type Item=TaskLabels&{id:string;day:string;time:string|null;kind:string;priority:string;text:string;closed:boolean;version:number;author:string;updated_by:string;updated_at:string};
type History={action:string;actor:string;reason:string;created_at:string;before:Record<string,unknown>;after:Record<string,unknown>};
type Detail=Item&{history:History[]};
type Page={items:Item[];page:number;week:string;has_next:boolean};
const taskColors:Record<string,string>={none:"Bez barvy",green:"Zelená",orange:"Oranžová",pink:"Růžová",yellow:"Žlutá"};
function TaskFields({value,busy,change}:{value:TaskLabels;busy:boolean;change:(key:keyof TaskLabels,text:string)=>void}) {
  return <>
    <label>Podrobnosti<textarea rows={2} maxLength={2000} disabled={busy} value={value.description}
      onChange={event=>change("description",event.target.value)}/></label>
    <div className="planner-field-row">
      <label>Kategorie<input maxLength={40} disabled={busy} value={value.category}
        onChange={event=>change("category",event.target.value)}/></label>
      <label>Barevné označení<select disabled={busy} value={value.color} onChange={event=>change("color",event.target.value)}>
        {Object.entries(taskColors).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select></label>
    </div>
  </>;
}
const priorities:Record<string,string>={normal:"Běžné",reminder:"NEZAPOMEŇ",urgent:"VELMI DŮLEŽITÉ"};
const actions:Record<string,string>={"planner_item.created":"Vytvořeno","planner_item.changed":"Upraveno","planner_item.closed":"Uzavřeno","planner_item.reopened":"Znovu otevřeno"};
const local=(s:string)=>new Date(s).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"});
const endOfWeek=(week:string)=>{const d=new Date(week+"T12:00:00Z");d.setUTCDate(d.getUTCDate()+6);return d.toISOString().slice(0,10);};
const dayLabel=(day:string)=>new Date(day+"T12:00:00Z").toLocaleDateString("cs-CZ",{day:"numeric",month:"numeric",timeZone:"UTC"});

export function PlannerNotes({url,week,defaultDay=week,canWrite,request,layout,notesView=false,dayView=false,onToday}:{
  url:string;week:string;defaultDay?:string;canWrite:boolean;request:Request;
  layout?:(sidebar:ReactNode,dayNotes:(day:string)=>ReactNode,taskForSlot:TaskForSlot,timedTasks:TimedTask[])=>ReactNode;
  notesView?:boolean;dayView?:boolean;onToday?:(day:string)=>void;
}){
  const fresh=()=>({day:defaultDay,time:"",kind:"task",priority:"normal",text:"",description:"",category:"",color:"none",request_id:crypto.randomUUID()});
  const [draft,setDraft]=useState(fresh);
  const [creating,setCreating]=useState(false);
  const [page,setPage]=useState(1);
  const [query,setQuery]=useState("");
  const [search,setSearch]=useState("");
  const [revision,setRevision]=useState(0);
  const [result,setResult]=useState<Page|null>(null);
  const [selected,setSelected]=useState("");
  const [detail,setDetail]=useState<Detail|null>(null);
  const [edit,setEdit]=useState<TaskLabels&{action:string;version:number;day:string;time:string;priority:string;text:string;reason:string}|null>(null);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [rollover,setRollover]=useState(false);
  const boardUrl=layout?url.replace(/planner-items\/$/,"planner-board/"):null;
  const sheet=usePlannerSheet(boardUrl,week,request,revision);

  useEffect(()=>{
    const timer=window.setTimeout(()=>{setSearch(query.trim());setPage(1);},200);
    return()=>window.clearTimeout(timer);
  },[query]);
  useEffect(()=>{
    let stopped=false;setResult(null);
    request<Page>(url+"?"+new URLSearchParams({week,page:String(page),...(notesView?{kind:"note",q:search}:{})})).then(r=>{if(!stopped)setResult(r);}).catch(e=>{if(!stopped)setError(e instanceof Error?e.message:"Položky nelze načíst.");});
    return()=>{stopped=true;};
  },[url,week,page,revision,notesView,search]);
  useEffect(()=>{
    let stopped=false;setDetail(null);
    if(selected)request<Detail>(url+selected+"/").then(r=>{if(!stopped)setDetail(r);}).catch(e=>{if(!stopped)setError(e instanceof Error?e.message:"Položku nelze načíst.");});
    return()=>{stopped=true;};
  },[url,selected,revision]);
  useEffect(()=>{if(!canWrite){setCreating(false);setEdit(null);setDraft(fresh());}},[canWrite]);
  const changeDraft=(key:"day"|"time"|"kind"|"priority"|"text"|keyof TaskLabels,value:string)=>setDraft(d=>({...d,[key]:value,...(key==="kind"&&value==="note"?{time:""}:{}),request_id:crypto.randomUUID()}));
  async function create(e:FormEvent){
    e.preventDefault();if(!canWrite||busy)return;setBusy(true);setError("");
    try{await request<Item>(url,draft);close();setDraft(fresh());setPage(1);setRevision(n=>n+1);}
    catch(e){setError(e instanceof Error?e.message:"Položku nelze uložit.");}finally{setBusy(false);}
  }
  async function save(e:FormEvent){
    e.preventDefault();if(!canWrite||busy||!edit||!detail||detail.id!==selected)return;setBusy(true);setError("");
    try{await request<Detail>(url+selected+"/",edit);close();setRevision(n=>n+1);}
    catch(e){setError(e instanceof Error?e.message:"Změnu nelze uložit.");}finally{setBusy(false);}
  }
  function close(){setCreating(false);setSelected("");setEdit(null);setError("");}
  function begin(action:string){if(detail)setEdit({action,version:detail.version,day:detail.day,time:detail.time??"",priority:detail.priority,text:detail.text,description:detail.description,category:detail.category,color:detail.color,reason:""});}
  function start(kind: string, priority: string, day = defaultDay, time = "") {
    setSelected("");
    setCreating(true);
    setDraft({ ...fresh(), kind, priority, day, time });
    setError("");
  }

  function show(row: Item) { setSelected(row.id); setError(""); }
  async function toggleTask(row:Item){
    if (!canWrite||busy)return;
    const action=row.closed?"reopen":"close";
    setBusy(true);setError("");
    try {
      const updated=await request<Detail>(url+row.id+"/",{action,version:row.version,
        reason:row.closed?"Znovu otevřeno v plánu":"Označeno jako splněné v plánu"});
      setResult(page=>page&&({...page,items:page.items.map(item=>item.id===updated.id?updated:item)}));
      sheet.reload();
    } catch(e){setError(e instanceof Error?e.message:"Stav úkolu nelze uložit.");}
    finally{setBusy(false);}
  }
  async function tomorrow(row:Item){
    if (!canWrite||busy)return;
    const next = new Date(row.day+"T12:00:00Z");
    next.setUTCDate(next.getUTCDate()+1);
    setBusy(true);setError("");
    try {
      await request<Detail>(url+row.id+"/",{action:"edit",version:row.version,day:next.toISOString().slice(0,10),
        text:row.text,priority:row.priority,reason:"Přesun na další den"});
      close();setRevision(n=>n+1);
    } catch(e){setError(e instanceof Error?e.message:"Úkol nelze přesunout.");}
    finally{setBusy(false);}
  }
  async function moveOverdue(){
    if(!boardUrl||!sheet.board||busy||!canWrite)return;
    setBusy(true);setError("");
    try {
      const result=await request<{today:string}>(boardUrl,{action:"rollover",fingerprint:sheet.board.overdue.fingerprint,
        reason:"Výslovný přesun nesplněných úkolů na dnešek"});
      setRollover(false);setRevision(n=>n+1);onToday?.(result.today);
    } catch(e){setError(e instanceof Error?e.message:"Úkoly nelze přesunout.");sheet.reload();}
    finally{setBusy(false);}
  }

  const current=result?.week===week&&result.page===page?result:null;
  const items = current?.items ?? [];
  const blocked = busy || !!edit || creating;
  const hasDetail = !!detail && detail.id === selected && !creating;
  const dialogTitle = creating ? (draft.kind === "task" ? "Nový úkol" : "Nová poznámka") :
    detail?.kind === "note" ? "Poznámka" : "Úkol";
  const editor = <>
    {error && <p role="alert" className="erp-alert">{error}</p>}
    {creating && canWrite && <form className="crm-form" onSubmit={create}>
      <label>Datum<input type="date" required min={week} max={endOfWeek(week)} disabled={busy}
        value={draft.day} onChange={event => changeDraft("day",event.target.value)} /></label>
      {!notesView&&<label>Druh<select disabled={busy} value={draft.kind} onChange={event => changeDraft("kind",event.target.value)}>
        <option value="task">Úkol</option><option value="note">Poznámka</option>
      </select></label>}
      {draft.kind==="task"&&<label>Čas úkolu<input type="time" disabled={busy} value={draft.time}
        onChange={event=>changeDraft("time",event.target.value)} /></label>}
      <label>Priorita<select disabled={busy} value={draft.priority} onChange={event => changeDraft("priority",event.target.value)}>
        {Object.entries(priorities).map(([key,label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
      <label>{draft.kind==="task"?"Název úkolu":"Text"}<textarea required rows={draft.kind==="task"?1:3} maxLength={1000} disabled={busy} value={draft.text}
        onChange={event => changeDraft("text",event.target.value)} /></label>
      {draft.kind==="task"&&<TaskFields value={draft} busy={busy} change={changeDraft} />}
      <div className="planner-dialog-actions"><button className="erp-button-primary" disabled={busy}>Uložit</button>
        <button type="button" disabled={busy} onClick={close}>Zrušit</button></div>
    </form>}
    {selected && !detail && !error && <p role="status">Načítání položky…</p>}
    {hasDetail && detail && <article className="dispatch-item-detail">
      <h4>{detail.day}{detail.time&&" · "+detail.time} · {priorities[detail.priority]} · {detail.closed ? "Uzavřeno" : "Otevřeno"}</h4>
      <p className="dispatch-note-text">{detail.text}</p>
      {detail.description&&<p className="dispatch-note-text">{detail.description}</p>}
      {detail.category&&<p>{detail.category}</p>}
      <small>Autor: {detail.author} · Verze {detail.version}</small>
      {!edit && <div className="dispatch-actions">
        {canWrite && !detail.closed && <button type="button" disabled={busy} onClick={() => begin("edit")}>Upravit</button>}
        {canWrite && !detail.closed && detail.kind==="task" && <button type="button" disabled={busy}
          onClick={()=>void tomorrow(detail)}>Na další den</button>}
        {canWrite && <button type="button" disabled={busy} onClick={() => begin(detail.closed ? "reopen" : "close")}>
          {detail.closed ? "Znovu otevřít" : detail.kind === "task" ? "Splněno" : "Uzavřít"}
        </button>}
        <button type="button" disabled={busy} onClick={close}>Zavřít</button>
      </div>}
      {edit && canWrite && <form className="crm-form" onSubmit={save}>
        <h4>{edit.action === "edit" ? "Úprava položky" : edit.action === "close" ? "Uzavření položky" : "Znovu otevřít"}</h4>
        {edit.action === "edit" && <>
          <label>Datum<input type="date" required min="1900-01-01" max="2199-12-31" disabled={busy} value={edit.day}
            onChange={event => setEdit({...edit,day:event.target.value})} /></label>
          {detail.kind==="task"&&<label>Čas úkolu<input type="time" disabled={busy} value={edit.time}
            onChange={event=>setEdit({...edit,time:event.target.value})} /></label>}
          <label>Priorita<select disabled={busy} value={edit.priority} onChange={event => setEdit({...edit,priority:event.target.value})}>
            {Object.entries(priorities).map(([key,label]) => <option key={key} value={key}>{label}</option>)}
          </select></label>
          <label>{detail.kind==="task"?"Název úkolu":"Text"}<textarea required rows={detail.kind==="task"?1:3} maxLength={1000} disabled={busy} value={edit.text}
            onChange={event => setEdit({...edit,text:event.target.value})} /></label>
          {detail.kind==="task"&&<TaskFields value={edit} busy={busy}
            change={(key,value)=>setEdit({...edit,[key]:value})} />}
        </>}
        <label>Důvod změny<input required maxLength={500} disabled={busy} value={edit.reason}
          onChange={event => setEdit({...edit,reason:event.target.value})} /></label>
        <div className="dispatch-actions"><button className="erp-button-primary" disabled={busy}>Potvrdit</button>
          <button type="button" disabled={busy} onClick={() => setEdit(null)}>Zrušit</button></div>
      </form>}
      <details><summary>Historie změn</summary>{detail.history.map((entry,index) => <p key={index}>
        {actions[entry.action]??entry.action} · {entry.actor} · {local(entry.created_at)} · {entry.reason}
        {entry.after.text_changed?" · Text změněn":""}
        {typeof entry.before.day==="string"&&entry.before.day!==entry.after.day?" · "+String(entry.before.day)+" → "+String(entry.after.day):""}
        {typeof entry.before.priority==="string"&&entry.before.priority!==entry.after.priority?" · "+String(priorities[String(entry.before.priority)])+" → "+String(priorities[String(entry.after.priority)]):""}
      </p>)}</details>
    </article>}
  </>;

  const pagination = (page > 1 || current?.has_next) && <div className="crm-pages">
    <button type="button" disabled={blocked||page<=1} onClick={() => {setSelected("");setPage(n=>n-1);}}>Předchozí</button>
    <span>{page}</span>
    <button type="button" disabled={blocked||!current?.has_next} onClick={() => {setSelected("");setPage(n=>n+1);}}>Další</button>
  </div>;

  function row(item: Item) {
    return <li className={"dispatch-note-row" + (item.closed ? " is-closed" : "")} key={item.id}>
      <button type="button" className="dispatch-note-link" disabled={blocked} onClick={() => show(item)}>
        <span>{item.text}</span><small>{dayLabel(item.day)}{item.time&&" · "+item.time}</small>
      </button>
      {item.kind === "task" && (canWrite
        ? <button type="button" className="dispatch-task-state" role="checkbox" aria-checked={item.closed}
            aria-label={"Splněno: " + item.text} disabled={blocked} onClick={() => void toggleTask(item)}>{item.closed ? "✓" : ""}</button>
        : <span className="dispatch-task-state" aria-label={item.closed ? "Splněno" : "Otevřeno"}>{item.closed ? "✓" : ""}</span>)}
    </li>;
  }

  function noteCard(title:string, slot:"important"|"reminder", priority:string, placeholder:string) {
    const notes=items.filter(item=>item.kind==="note"&&item.priority===priority);
    return <section className={"dispatch-side-card dispatch-notes-card "+priority}>
      <h3>{title}</h3>
      <PlannerSheetField sheet={sheet} day={week} slot={slot} label={title+" pro tento týden"}
        placeholder={placeholder} canWrite={canWrite}/>
      {notes.length>0&&<ul className="dispatch-notes-list">{notes.map(row)}</ul>}
    </section>;
  }

  function dayNotes(day:string) {
    const notes=items.filter(item=>item.day===day&&item.kind==="note"&&item.priority==="normal");
    return <div className="dispatch-day-notes">
      <PlannerSheetField sheet={sheet} day={day} slot="daily" label={"Poznámky na den "+day}
        placeholder="Poznámky na den…" canWrite={canWrite}/>
      {notes.length>0&&<ul>{notes.map(row)}</ul>}
    </div>;
  }

  const taskForSlot:TaskForSlot=(day,time)=>{
    const tasks=items.filter(item=>item.day===day&&item.kind==="task"&&(time
      ? item.time && slotFor(item.time)===time
      : !item.time||item.time<regularStart));
    const entries=tasks.map(task=><article key={task.id}
      className={"dispatch-task-card task-"+task.color+(task.closed?" is-closed":"")}>
      {canWrite?<input type="checkbox" checked={task.closed} disabled={blocked}
        aria-label={"Splněno: "+task.text} onChange={()=>void toggleTask(task)}/>:
        <span aria-label={task.closed?"Splněno":"Otevřeno"}>{task.closed?"✓":"○"}</span>}
      <button type="button" disabled={blocked} onClick={()=>show(task)} title={task.text}>
        {task.time&&task.time!==time?task.time+" · ":""}{task.text}
      </button>
    </article>);
    const add=current&&canWrite&&<button type="button" disabled={blocked}
      className={time?"dispatch-slot-add":"dispatch-anytime-add"}
      aria-label={time?"Nový úkol "+day+" "+time:"Přidat úkol bez času "+day}
      onClick={()=>start("task","normal",day,time??"")}>{time?"+":"+ Přidat úkol"}</button>;
    return {entries,add};
  };
  const dialog = (creating||selected) && <PlannerDialog title={dialogTitle} busy={busy} onClose={close}>
    <section className="dispatch-note-editor">{editor}</section>
  </PlannerDialog>;
  const loadMessage = !current && (error ? <p role="alert" className="erp-alert">{error}</p> : <p role="status">Načítání poznámek…</p>);

  if (layout) return <>{layout(<>
    {loadMessage}
    {error&&current&&!creating&&!selected&&!rollover&&<p role="alert" className="erp-alert">{error}</p>}
    {sheet.error&&<p role="alert" className="erp-alert">{sheet.error}
      <button type="button" onClick={sheet.reload}>Obnovit tabuli</button></p>}
    {dayView && <section className="dispatch-side-card">
      <h3>Úkoly na den</h3>
      {current&&canWrite&&<button type="button" className="dispatch-add-note" disabled={blocked}
        onClick={()=>start("task","normal")}>+ Přidat úkol</button>}
      <ul className="dispatch-notes-list">{items.filter(item=>item.kind==="task"&&item.day===defaultDay).map(item=>
        <li key={item.id}><button type="button" className="dispatch-note-link" disabled={blocked} onClick={()=>show(item)}>
          {item.closed?"✓ ":""}{item.time?item.time+" · ":""}{item.text}</button></li>)}</ul>
    </section>}
    <section className="dispatch-side-card dispatch-checklist">
      <h3>Úkoly <small>na tento týden</small></h3>
      {Array.from({length:14},(_,index)=><PlannerSheetField key={index} sheet={sheet} day={week} slot={"check-"+(index+1)}
        label={"Úkol týdne "+(index+1)} checkboxLabel={"Úkol týdne splněn "+(index+1)}
        placeholder={index===0?"Přidat úkol…":""} canWrite={canWrite}/>)}
    </section>
    {noteCard("Velmi důležité","important","urgent","Co je potřeba tento týden určitě udělat…")}
    {noteCard("Nezapomeň","reminder","reminder","Co nezapomenout…")}
    {canWrite&&sheet.board?.overdue.count ? <button type="button" className="dispatch-rollover" disabled={blocked}
      onClick={()=>{setError("");setRollover(true);}}>Přesunout nesplněné úkoly na dnešek ({sheet.board.overdue.count}{sheet.board.overdue.over_limit?"+":""})</button> : null}
    {pagination}
  </>, dayNotes, taskForSlot, items.flatMap(item=>item.kind==="task"&&item.time
    ? [{day:item.day,time:item.time}] : []))}{dialog}
    {rollover&&sheet.board&&<PlannerDialog title="Přesun nesplněných úkolů" busy={busy} onClose={()=>setRollover(false)}>
      <p>Přesunout {sheet.board.overdue.count} nesplněných úkolů na {dayLabel(sheet.board.overdue.today)}?</p>
      {sheet.board.overdue.over_limit&&<p>Ze seznamu nejprve přesuňte část úkolů jednotlivě.</p>}
      {error&&<p role="alert" className="erp-alert">{error}</p>}
      <div className="planner-dialog-actions">
        <button type="button" disabled={busy} onClick={()=>setRollover(false)}>Zrušit</button>
        <button type="button" className="erp-button-primary" disabled={busy||sheet.board.overdue.over_limit||!sheet.board.overdue.count}
          onClick={()=>void moveOverdue()}>Přesunout úkoly</button>
      </div>
    </PlannerDialog>}
  </>;

  return <section className="dispatch-notes-page">
    <div className="dispatch-toolbar">
      <label>Hledat poznámky<input type="search" maxLength={200} value={query} onChange={event=>setQuery(event.target.value)} /></label>
      {canWrite && <button className="erp-button-primary" type="button" disabled={blocked}
        onClick={() => start("note","normal")}>+ Nová poznámka</button>}
    </div>
    {loadMessage}
    {current&&!items.length&&<p className="orders-empty">V tomto týdnu nejsou žádné odpovídající poznámky.</p>}
    <div className="dispatch-notes-grid">
      {items.map(item=><button type="button" className="dispatch-note-tile" key={item.id} disabled={blocked}
        onClick={()=>show(item)}>
        <small>{dayLabel(item.day)} · {priorities[item.priority]}</small>
        <span>{item.text}</span>
      </button>)}
    </div>
    {pagination}
    {dialog}
  </section>;
}
