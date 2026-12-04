import {useEffect, useRef, useState} from "react";

type Request = <T>(url:string, data?:object) => Promise<T>;
type Cell = {day:string; slot:string; text:string; done:boolean; version:number};
type Overdue = {today:string; count:number; fingerprint:string; over_limit:boolean};
type Board = {week:string; cells:Cell[]; overdue:Overdue};
type Draft = {saved:Cell; value:Cell; pending:boolean; error:string; timer?:number};
const keyOf = (day:string, slot:string) => day+"/"+slot;
const blank = (day:string, slot:string):Cell => ({day,slot,text:"",done:false,version:0});
const unchanged = (draft:Draft) => draft.saved.text===draft.value.text.trim() && draft.saved.done===draft.value.done;

export function usePlannerSheet(url:string|null, week:string, request:Request, revision:number) {
  const drafts=useRef(new Map<string,Draft>());
  const mounted=useRef(false);
  const [board,setBoard]=useState<Board|null>(null);
  const [error,setError]=useState("");
  const [reload,setReload]=useState(0);
  const [,render]=useState(0);
  const refresh=()=>{if(mounted.current)render(n=>n+1);};
  const source=url ? url+"?"+new URLSearchParams({week}) : "";

  async function save(draft:Draft) {
    window.clearTimeout(draft.timer);
    if (!url || draft.pending || draft.error || unchanged(draft)) return;
    const value={...draft.value,version:draft.saved.version};
    draft.pending=true;
    refresh();
    try {draft.saved=await request<Cell>(url,value);}
    catch(e){draft.error=e instanceof Error?e.message:"Položku nelze uložit.";}
    finally {
      draft.pending=false;
      refresh();
      if (!draft.error && !unchanged(draft)) void save(draft);
    }
  }

  useEffect(()=>{
    mounted.current=true;
    function beforeUnload(event:BeforeUnloadEvent) {
      if ([...drafts.current.values()].some(draft=>draft.pending||!unchanged(draft))) {
        event.preventDefault();
        event.returnValue="";
      }
    }
    window.addEventListener("beforeunload",beforeUnload);
    return ()=>{
      mounted.current=false;
      window.removeEventListener("beforeunload",beforeUnload);
      for(const draft of drafts.current.values()) void save(draft);
    };
  },[url,week]);

  useEffect(()=>{
    if(!source)return;
    let active=true;
    setError("");
    request<Board>(source).then(result=>{
      if(!active)return;
      for(const cell of result.cells){
        const key=keyOf(cell.day,cell.slot);
        const draft=drafts.current.get(key);
        if(!draft || (cell.version>=draft.saved.version&&!draft.pending&&!draft.error&&unchanged(draft))){
          drafts.current.set(key,{saved:cell,value:cell,pending:false,error:""});
        }
      }
      setBoard(result);
    }).catch(e=>{if(active)setError(e instanceof Error?e.message:"Tabuli nelze načíst.");});
    return ()=>{active=false;};
  },[source,revision,reload,request]);

  function get(day:string,slot:string):Draft {
    return drafts.current.get(keyOf(day,slot)) ?? {
      saved:blank(day,slot),value:blank(day,slot),pending:false,error:"",
    };
  }
  function change(day:string,slot:string,text:string,done:boolean){
    const draft=get(day,slot);
    drafts.current.set(keyOf(day,slot),draft);
    draft.value={...draft.value,text,done:!!text.trim()&&done};
    draft.error="";
    refresh();
    window.clearTimeout(draft.timer);
    draft.timer=window.setTimeout(()=>void save(draft),300);
  }
  async function reloadCell(day:string,slot:string){
    const draft=get(day,slot);
    try {
      const current=await request<Board>(source);
      const cell=current.cells.find(item=>item.day===day&&item.slot===slot)??blank(day,slot);
      drafts.current.set(keyOf(day,slot),{saved:cell,value:cell,pending:false,error:""});
      refresh();
    } catch(e) {draft.error=e instanceof Error?e.message:"Položku nelze načíst.";refresh();}
  }
  return {board,error,get,change,flush:(day:string,slot:string)=>void save(get(day,slot)),
    reloadCell, reload:()=>setReload(n=>n+1)};
}

export function PlannerSheetField({sheet,day,slot,label,placeholder,checkboxLabel,canWrite}:{
  sheet:ReturnType<typeof usePlannerSheet>; day:string; slot:string;
  label:string; placeholder:string; checkboxLabel?:string; canWrite:boolean;
}) {
  const {value,pending,error}=sheet.get(day,slot);
  const writable=canWrite&&!!sheet.board;
  const props={value:value.text, "aria-label":label, placeholder, readOnly:!writable,
    onBlur:()=>sheet.flush(day,slot)};
  return <div className={"dispatch-sheet-field"+(checkboxLabel?" dispatch-checkline":"")+(value.done?" is-done":"")}>
    {checkboxLabel ? <>
      <input {...props} type="text" maxLength={200} onChange={event=>sheet.change(day,slot,event.target.value,value.done)} />
      <input type="checkbox" aria-label={checkboxLabel} checked={value.done} disabled={!writable||!value.text.trim()}
        onChange={event=>{sheet.change(day,slot,value.text,event.target.checked);sheet.flush(day,slot);}} />
    </> : <textarea {...props} rows={3} maxLength={4000} onChange={event=>sheet.change(day,slot,event.target.value,false)} />}
    {pending&&<small className="dispatch-sheet-status" role="status">Ukládání…</small>}
    {error&&<div className="dispatch-sheet-status"><p role="alert">{error}</p>
      <button type="button" onClick={()=>void sheet.reloadCell(day,slot)}>Načíst uložené znění</button></div>}
  </div>;
}
