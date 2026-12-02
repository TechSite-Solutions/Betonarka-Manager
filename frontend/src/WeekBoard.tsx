import {useEffect,useState,type FormEvent} from "react";
import "./dispatch.css";
import {PlannerNotes} from "./PlannerNotes";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Plant={id:string;name:string;timezone?:string};
type Entry={id:string;version:number;status:string;scheduled_local:string;customer_name:string;customer_code:string;items:{name:string;quantity:string;unit:string;category?:string|null}[];concrete_m3:string;unclassified:boolean;confirmed_at:string|null;fulfillment:{status:string;delivered_m3:string;ordered_m3:string|null;underallocated:boolean}};
type Day={date:string;orders:Entry[];planned_m3:string;draft_m3:string;unclassified:number};
type Week={plant_id:string;plant_name:string;timezone:string;week:string;days:Day[];count:number};
const dayNames=["Pondělí","Úterý","Středa","Čtvrtek","Pátek","Sobota","Neděle"];
const fulfillmentLabels:Record<string,string>={confirmed:"Potvrzeno",dispatched:"Na cestě",partial:"Částečně dodáno",delivered:"Beton dodán",complete:"Jízdy ukončeny",unknown:"Neúplný objem"};
const statuses:Record<string,string>={draft:"Rozpracováno",planned:"Interně naplánováno",cancelled:"Zrušeno"};
const hours=Array.from({length:16},(_,i)=>String(i+6).padStart(2,"0"));
const shift=(day:string,n:number)=>{const d=new Date(day+"T12:00:00Z");d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10);};
const monday=(day:string)=>shift(day,-((new Date(day+"T12:00:00Z").getUTCDay()+6)%7));
const today=(timezone:string)=>{const p=new Intl.DateTimeFormat("en-CA",{timeZone:timezone,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());return ["year","month","day"].map(k=>p.find(x=>x.type===k)?.value).join("-");};
const displayDate=(s:string)=>new Date(s+"T12:00:00Z").toLocaleDateString("cs-CZ",{day:"numeric",month:"numeric",timeZone:"UTC"});
const m3=(s:string)=>Number(s).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" m³";
export function WeekBoard({organization,plants,permissions,canCreate,request,revision,onOpen,onCreate,onChanged}:{organization:string;plants:Plant[];permissions:string[];canCreate:boolean;request:Request;revision:number;onOpen:(id:string)=>void;onCreate:(plant:string,when:string)=>void;onChanged:()=>void}){
  const [plantId,setPlantId]=useState(plants[0]?.id??"");
  const plant=plants.find(p=>p.id===plantId);
  const zone=plant?.timezone??"Europe/Prague";
  const [week,setWeek]=useState(()=>monday(today(plants[0]?.timezone??"Europe/Prague")));
  const [data,setData]=useState<Week|null>(null);
  const [status,setStatus]=useState("active");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [reload,setReload]=useState(0);
  const [move,setMove]=useState<{entry:Entry;when:string;reason:string}|null>(null);
  const base="/api/v1/organizations/"+organization+"/";
  const write=permissions.includes("orders.write");
  const plan=permissions.includes("orders.plan");
  useEffect(()=>{
    if(!plants.some(p=>p.id===plantId)){setPlantId(plants[0]?.id??"");setMove(null);}
  },[plants,plantId]);
  useEffect(()=>{
    let cancelled=false;setData(null);setError("");setMove(null);
    if(plantId)request<Week>(base+"dispatch/week/?"+new URLSearchParams({plant:plantId,week})).then(v=>{if(!cancelled)setData(v);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Týden nelze načíst.");});
    return()=>{cancelled=true;};
  },[base,plantId,week,revision,reload]);
  function editable(o:Entry){return write&&!o.confirmed_at&&o.status!=="cancelled"&&(o.status!=="planned"||plan);}
  function shown(o:Entry){return status==="all"||(status==="active"?o.status!=="cancelled":o.status===status);}
  async function saveMove(e:FormEvent){
    e.preventDefault();if(!move)return;setBusy(true);setError("");
    try{await request(base+"orders/"+move.entry.id+"/",{version:move.entry.version,scheduled_local:move.when,reason:move.reason});setMove(null);onChanged();}
    catch(e){setError(e instanceof Error?e.message:"Přesun se nezdařil.");}
    finally{setBusy(false);}
  }
  function card(o:Entry){return <div className={"dispatch-order "+o.status} key={o.id}><button className="dispatch-open" type="button" disabled={busy} onClick={()=>onOpen(o.id)}><strong>{o.scheduled_local.slice(11)} · {o.customer_name}</strong><small>{o.items.map(x=>x.name+" · "+x.quantity+" "+(x.unit==="m3"?"m³":x.unit)).join("; ")}</small><small>{fulfillmentLabels[o.fulfillment.status]??statuses[o.status]}{o.unclassified?" · Neúplný objem":""}</small>{Number(o.fulfillment.delivered_m3)>0&&<small>Dodáno: {m3(o.fulfillment.delivered_m3)} / {o.fulfillment.ordered_m3===null?"?":m3(o.fulfillment.ordered_m3)}</small>}{o.fulfillment.underallocated&&<small>Chybí rezervace</small>}</button>{editable(o)&&<button type="button" className="dispatch-move" disabled={busy} onClick={()=>{setMove({entry:o,when:o.scheduled_local,reason:""});setError("");}}>Přesunout</button>}</div>;}
  function header(d:Day,i:number){return <div className="dispatch-day-head"><strong>{dayNames[i]} {displayDate(d.date)}</strong><small>Plán: {m3(d.planned_m3)}</small><small>Rozpracováno: {m3(d.draft_m3)}</small>{d.unclassified>0&&<small>Neúplný objem ({d.unclassified})</small>}</div>;}
  function slot(d:Day,h:string){const entries=d.orders.filter(o=>shown(o)&&o.scheduled_local.slice(11,13)===h);return <div key={d.date+h} className="dispatch-cell">{entries.map(card)}{canCreate&&write&&<button type="button" className="dispatch-add" disabled={busy} aria-label={"Nová objednávka "+d.date+" "+h+":00"} onClick={()=>onCreate(plantId,d.date+"T"+h+":00")}>+</button>}</div>;}
  return <section className="dispatch">
    <header className="dispatch-toolbar"><div><h2>Plán betonárky</h2><p>Týdenní interní plán dodávek</p></div><button disabled={busy||!plantId} onClick={()=>setReload(n=>n+1)}>Obnovit</button></header>
    <div className="dispatch-toolbar">
      <label>Betonárna<select disabled={busy} value={plantId} onChange={e=>{setPlantId(e.target.value);setMove(null);}}>{plants.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      <button disabled={busy} onClick={()=>setWeek(w=>shift(w,-7))}>‹ Předchozí</button>
      <button disabled={busy} onClick={()=>setWeek(monday(today(zone)))}>Tento týden</button>
      <button disabled={busy} onClick={()=>setWeek(w=>shift(w,7))}>Další ›</button>
      <label>Datum<input type="date" disabled={busy} value={week} min="1900-01-01" max="2199-12-31" onChange={e=>{if(e.target.value)setWeek(monday(e.target.value));}}/></label>
      <label>Stav<select disabled={busy} value={status} onChange={e=>setStatus(e.target.value)}><option value="active">Nezrušené</option><option value="all">Všechny</option>{Object.entries(statuses).map(([k,v])=><option value={k} key={k}>{v}</option>)}</select></label>
    </div>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {move&&<form className="dispatch-edit" onSubmit={saveMove}><h3>Přesun objednávky · {move.entry.customer_name}</h3><label>Nový termín ({zone})<input type="datetime-local" required disabled={busy} value={move.when} onChange={e=>setMove({...move,when:e.target.value})}/></label><label>Důvod změny<input required maxLength={500} disabled={busy} value={move.reason} onChange={e=>setMove({...move,reason:e.target.value})}/></label><button disabled={busy}>Uložit přesun</button> <button type="button" disabled={busy} onClick={()=>setMove(null)}>Zrušit</button></form>}
    {!plantId?<p>Nemáte dostupnou betonárnu.</p>:data&&data.plant_id===plantId&&data.week===week?<><div className="dispatch-toolbar"><strong>{displayDate(week)} – {displayDate(shift(week,6))} {week.slice(0,4)}</strong><span>{data.timezone} · {data.count} objednávek</span></div>
      <p className="dispatch-note">Součty zahrnují pouze rozpoznané položky betonu v m³, podle stavu bez ohledu na filtr. Nejde o skutečnou výrobu. Starší kalkulace bez kategorie mohou mít neúplný objem.</p>
      <div className="dispatch-scroll"><div className="dispatch-layout"><div className="dispatch-weekdays"><div className="dispatch-time">Čas</div>{data.days.slice(0,5).map((d,i)=><div key={d.date}>{header(d,i)}</div>)}
      {hours.map(h=><div className="dispatch-hour-row" key={h}><div className="dispatch-time">{h}:00</div>{data.days.slice(0,5).map(d=>slot(d,h))}</div>)}
      <div className="dispatch-hour-row"><div className="dispatch-time">Mimo<br/>06–21 h</div>{data.days.slice(0,5).map(d=><div key={d.date} className="dispatch-cell">{d.orders.filter(o=>shown(o)&&!hours.includes(o.scheduled_local.slice(11,13))).map(card)}</div>)}</div></div>
      <aside className="dispatch-weekend">{data.days.slice(5).map((d,i)=><section key={d.date}>{header(d,i+5)}{d.orders.filter(shown).map(card)}{canCreate&&write&&<button disabled={busy} onClick={()=>onCreate(plantId,d.date+"T06:00")}>+ Objednávka</button>}</section>)}<section className="dispatch-note"><strong>MĚSÍC</strong><p>{new Date(week+"T12:00:00Z").toLocaleDateString("cs-CZ",{month:"long",year:"numeric",timeZone:"UTC"})}</p><small>Interní poznámky a úkoly jsou v samostatném přehledu týdne.</small></section></aside>
      </div></div>{permissions.includes("orders.planner_notes.view")&&<PlannerNotes key={organization+plantId+week} url={base+"dispatch/"+plantId+"/planner-items/"} week={week} canWrite={permissions.includes("orders.planner_notes.write")} request={request}/>}</>:!error?<p role="status">Načítání týdne…</p>:null}
  </section>;
}
