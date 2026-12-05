import {useEffect,useRef,useState,type DragEvent,type ReactNode} from "react";
import "./dispatch.css";
import {WeatherWidget} from "./WeatherWidget";
import {PlannerNotes, type TaskForSlot, type TimedTask} from "./PlannerNotes";
import {regularStart, regularEnd, regularSlots, slotFor} from "./plannerSlots";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Plant={id:string;name:string;timezone?:string};
type Entry={pump_confirmation?:"not_required"|"pending"|"confirmed";pump_type?:string|null;pump_length?:number|null;id:string;version:number;status:string;scheduled_local:string;customer_name:string;customer_code:string;items:{name:string;quantity:string;unit:string;category?:string|null}[];concrete_m3:string;unclassified:boolean;confirmed_at:string|null;fulfillment:{status:string;delivered_m3:string;ordered_m3:string|null;underallocated:boolean}};
type Day={date:string;orders?:Entry[];planned_m3:string;draft_m3:string;unclassified:number;order_counts:Record<string,number>};
type Mode="day"|"week"|"month";
export type PlannerView="calendar"|"day"|"notes";
export type OrderMoveProposal={when:string;version:number};
type Preference={mode:Mode;status:string;plant_id:string|null;version:number};
type Period={plant_id:string;plant_name:string;timezone:string;view:Mode;start:string;until_exclusive:string;days:Day[];count:number};
const dayNames=["Pondělí","Úterý","Středa","Čtvrtek","Pátek","Sobota","Neděle"];
const fulfillmentLabels:Record<string,string>={confirmed:"Potvrzeno",dispatched:"Na cestě",partial:"Částečně dodáno",delivered:"Beton dodán",complete:"Jízdy ukončeny",unknown:"Neúplný objem"};
const statuses:Record<string,string>={draft:"Rozpracováno",planned:"Interně naplánováno",cancelled:"Zrušeno"};
const shift=(day:string,n:number)=>{const d=new Date(day+"T12:00:00Z");d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10);};
const monday=(day:string)=>shift(day,-((new Date(day+"T12:00:00Z").getUTCDay()+6)%7));
const today=(timezone:string)=>{const p=new Intl.DateTimeFormat("en-CA",{timeZone:timezone,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());return ["year","month","day"].map(k=>p.find(x=>x.type===k)?.value).join("-");};
const displayDate=(s:string)=>new Date(s+"T12:00:00Z").toLocaleDateString("cs-CZ",{day:"numeric",month:"numeric",timeZone:"UTC"});
const m3=(s:string|number)=>Number(s).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" m³";
const longDay=(value:string,year=false)=>new Date(value+"T12:00:00Z").toLocaleDateString("cs-CZ",
  {day:"numeric",month:"long",year:year?"numeric":undefined,timeZone:"UTC"});
const monthName=(value:string)=>new Date(value+"T12:00:00Z").toLocaleDateString("cs-CZ",
  {month:"long",year:"numeric",timeZone:"UTC"});
const rangeLabel=(from:string,to:string)=>longDay(from,from.slice(0,4)!==to.slice(0,4))+" — "+longDay(to,true);
const monthStart=(d:string)=>d.slice(0,7)+"-01";
const moveMonth=(d:string,n:number)=>{const a=new Date(monthStart(d)+"T12:00:00Z");a.setUTCMonth(a.getUTCMonth()+n);return a.toISOString().slice(0,10);};
const weekday=(d:string)=>(new Date(d+"T12:00:00Z").getUTCDay()+6)%7;
const inRange=(d:string)=>d>="1900-01-01"&&d<="2199-12-31";
const modeLabels:Record<Mode,string>={day:"Den",week:"Týden",month:"Měsíc"};
export function WeekBoard({organization,plants,permissions,canCreate,request,revision,view,focusDay,onOpen,onDropOrder,onCreate}:{organization:string;plants:Plant[];permissions:string[];canCreate:boolean;request:Request;revision:number;view?:PlannerView;focusDay?:{date:string};onOpen:(id:string,move?:boolean)=>void;onDropOrder:(id:string,proposal:OrderMoveProposal)=>void;onCreate:(plant:string,when:string)=>void}){
  const [plantId,setPlantId]=useState(plants[0]?.id??"");
  const plant=plants.find(p=>p.id===plantId);
  const zone=plant?.timezone??"Europe/Prague";
  const [anchor,setAnchor]=useState(()=>today(plants[0]?.timezone??"Europe/Prague"));
  const [chosenMode,setMode]=useState<Mode>("week");
  const mode=view==="notes"?"week":chosenMode;
  const week=monday(anchor);
  const start=mode==="week"?week:mode==="month"?monthStart(anchor):anchor;
  const [data,setData]=useState<Period|null>(null);
  const [status,setStatus]=useState("active");
  const [pref,setPref]=useState<Preference|null>(null);
  const [prefBusy,setPrefBusy]=useState(true);
  const [prefError,setPrefError]=useState("");
  const [prefNotice,setPrefNotice]=useState("");
  const [prefReload,setPrefReload]=useState(0);
  const [error,setError]=useState("");
  const busy=prefBusy;
  const [reload,setReload]=useState(0);
  const previousView=useRef<PlannerView | undefined>(undefined);
  const dayFromBoard=useRef<string|null>(null);
  const draggedOrder=useRef<Entry|null>(null);
  const [dropTarget,setDropTarget]=useState("");
  const base="/api/v1/organizations/"+organization+"/";
  const write=permissions.includes("orders.write");
  const plan=permissions.includes("orders.plan");
  useEffect(()=>{
    let stop=false;setPrefBusy(true);setPrefError("");setPrefNotice("");setPref(null);
    request<Preference>(base+"dispatch/preferences/").then(r=>{if(!stop){setPref(r);setMode(r.mode);setStatus(r.status);if(r.plant_id)setPlantId(r.plant_id);setAnchor(today(plants.find(p=>p.id===r.plant_id)?.timezone??plants[0]?.timezone??"Europe/Prague"));}})
      .catch(e=>{if(!stop)setPrefError(e instanceof Error?e.message:"Nastavení nelze načíst.");}).finally(()=>{if(!stop)setPrefBusy(false);});
    return()=>{stop=true;};
  },[base,prefReload]);
  async function savePreference(){
    if(!pref||prefBusy||busy)return;
    setPrefBusy(true);setPrefError("");setPrefNotice("");
    try{const r=await request<Preference>(base+"dispatch/preferences/",{version:pref.version,mode,status,plant_id:plantId||null});setPref(r);setPrefNotice("Výchozí zobrazení bylo uloženo.");}
    catch(e){setPrefError(e instanceof Error?e.message:"Nastavení nelze uložit.");}finally{setPrefBusy(false);}
  }
  useEffect(()=>{
    if(!plants.some(p=>p.id===plantId)){setPlantId(plants[0]?.id??"");}
  },[plants,plantId]);
  useEffect(()=>{
    let cancelled=false;setError("");
    if(plantId&&!prefBusy)request<Period>(base+"dispatch/calendar/?"+new URLSearchParams({plant:plantId,date:start,view:mode})).then(v=>{if(!cancelled)setData(v);})
      .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Plán nelze načíst.");});
    return()=>{cancelled=true;};
  },[base,plantId,start,mode,revision,reload,prefBusy]);
  useEffect(()=>{
    if(!view||prefBusy||previousView.current===view)return;
    const previous=previousView.current;
    previousView.current=view;
    if(view==="day"){
      setAnchor(dayFromBoard.current ?? today(zone));setMode("day");dayFromBoard.current=null;
    }
    if(view==="notes"||(view==="calendar"&&previous)){setMode("week");}
  },[view,prefBusy,zone]);
  useEffect(()=>{
    if(focusDay&&inRange(focusDay.date))setAnchor(focusDay.date);
  },[focusDay]);
  const navigate=(n:number)=>{const next=mode==="month"?moveMonth(start,n):shift(start,n*(mode==="week"?7:1));if(inRange(next)){setAnchor(next);}};
  function selectMode(next:Mode){setMode(next);}
  function openDay(day:string){
    setAnchor(day);setMode("day");
    if (view!=="day") {
      dayFromBoard.current=day;
      window.location.hash="plan/den";
    }
  }
  function visibleCount(d:Day){return status==="all"?Object.values(d.order_counts).reduce((a,b)=>a+b,0):status==="active"?(d.order_counts.draft+d.order_counts.planned):(d.order_counts[status]??0);}
  function editable(o:Entry){return write&&!o.confirmed_at&&o.status!=="cancelled"&&(o.status!=="planned"||plan);}
  function shown(o:Entry){return status==="all"||(status==="active"?o.status!=="cancelled":o.status===status);}
  function startOrderDrag(event:DragEvent,order:Entry){
    draggedOrder.current=order;
    event.dataTransfer.effectAllowed="move";
    event.dataTransfer.setData("application/x-betonarka-order",order.id);
  }

  function endOrderDrag(){
    draggedOrder.current=null;
    setDropTarget("");
  }

  function orderDropZone(day:string,time?:string){
    const target=day+"T"+(time??"");
    return {
      onDragOver(event:DragEvent){
        if(!draggedOrder.current)return;
        event.preventDefault();
        event.dataTransfer.dropEffect="move";
        setDropTarget(target);
      },
      onDragLeave(event:DragEvent){
        if(event.relatedTarget instanceof Node&&event.currentTarget.contains(event.relatedTarget))return;
        setDropTarget(current=>current===target?"":current);
      },
      onDrop(event:DragEvent){
        const order=draggedOrder.current;
        if(!order)return;
        event.preventDefault();
        endOrderDrag();
        if(event.dataTransfer.getData("application/x-betonarka-order")!==order.id||!editable(order))return;
        const when=day+"T"+(time??order.scheduled_local.slice(11));
        if(when!==order.scheduled_local)onDropOrder(order.id,{when,version:order.version});
      },
    };
  }

  function card(order: Entry) {
    const movable=editable(order)&&!busy;
    const tone = order.status === "cancelled" ? "cancelled" : order.status === "draft" ? "draft"
      : order.confirmed_at ? "confirmed" : "planned";
    const statusLabel = fulfillmentLabels[order.fulfillment.status] ?? statuses[order.status];
    return <article className={"dispatch-order " + tone} key={order.id} title={statusLabel}>
      <button className="dispatch-open" type="button" disabled={busy} draggable={movable}
        onDragStart={movable?event=>startOrderDrag(event,order):undefined} onDragEnd={endOrderDrag}
        onClick={() => onOpen(order.id)}>
        <span className="dispatch-order-heading">
          <time dateTime={order.scheduled_local}>{order.scheduled_local.slice(11)}</time>
          <strong>{order.customer_name}</strong>
        </span>
        {order.items.map((item,index)=><span className="dispatch-order-item" key={index}>
          <b>{item.unit==="m3"?m3(item.quantity):item.quantity+" "+item.unit}</b> {item.name}
        </span>)}
        {(order.pump_type==="small"||order.pump_type==="large")&&<small
          className={order.pump_confirmation==="pending"?"pump-state-label":undefined}>
          {order.pump_type==="small"?"Malé čerpadlo":"Čerpadlo "+(order.pump_length??"36+")+" m"}
          {order.pump_confirmation==="pending"?" · čeká na potvrzení":""}
        </small>}
        <small className="dispatch-order-state">{statusLabel}{order.unclassified ? " · Neúplný objem" : ""}</small>
      </button>
      {editable(order) && <button type="button" className="dispatch-move" disabled={busy} aria-label="Přesunout" title="Přesunout" onClick={() => onOpen(order.id, true)}>↔</button>}
    </article>;
  }

  const currentDay = today(zone);
  const calendar = data?.plant_id === plantId && data.view === mode && data.start === start ? data : null;
  const canWriteOrder = canCreate && write && !!plantId;
  const canSeeNotes = permissions.includes("orders.planner_notes.view");
  const orderCount = calendar?.days.reduce((total, day) => total + visibleCount(day), 0);
  const knownVolume = calendar && mode !== "month" ? calendar.days
    .flatMap(day => day.orders ?? []).filter(shown)
    .reduce((total, order) => total + Math.round(Number(order.concrete_m3) * 1000), 0) / 1000 : null;
  const weekLabel = rangeLabel(week, shift(week, 6));
  const periodLabel = mode === "week" ? weekLabel : mode === "day" ? longDay(anchor, true) : monthName(start);
  const openNewOrder = (day:string,time="") => onCreate(plantId,day+"T"+time);
  function slotsFor(day:Day,tasks:TimedTask[]){
    const orderTimes=(day.orders??[]).filter(shown).map(order=>order.scheduled_local.slice(11));
    const taskTimes=tasks.filter(task=>task.day===day.date).map(task=>task.time);
    const lateSlots=new Set([...orderTimes,...taskTimes].filter(time=>time>regularEnd));
    return [...regularSlots,...Array.from(lateSlots).sort()];
  }

  function dayHeading(day: Day) {
    return <div className={"dispatch-day-heading"+(day.date===currentDay?" is-today":"")} {...orderDropZone(day.date)}>
      <button type="button" className={"dispatch-column-heading" + (day.date === currentDay ? " is-today" : "") +
          (dropTarget===day.date+"T"?" dispatch-drop-target":"")}
        disabled={busy} aria-label={dayNames[weekday(day.date)] + " " + displayDate(day.date)}
        aria-current={day.date === currentDay ? "date" : undefined} onClick={() => openDay(day.date)}>
        <strong>{dayNames[weekday(day.date)]}</strong><time dateTime={day.date}>{displayDate(day.date)}</time>
      </button>
      <WeatherWidget key={plantId+day.date} date={day.date} plantName={plant?.name??"Betonárna"}/>
    </div>;
  }

  function timeCell(day: Day, time: string, renderTask?: TaskForSlot) {
    const entries = (day.orders ?? []).filter(order => shown(order) && slotFor(order.scheduled_local.slice(11)) === time);
    const tasks=renderTask?.(day.date,time);
    const contents=[...entries.map(card),...(tasks?.entries??[])];
    const dayTime=day.date+"T"+time;
    const classes=["dispatch-time-slot",time>regularEnd?"is-late":"",
      dropTarget===dayTime?"dispatch-drop-target":""].filter(Boolean).join(" ");
    return <div key={time} className={classes} data-day={day.date} data-slot={time} {...orderDropZone(day.date,time)}>
      {(!entries.length||canWriteOrder||tasks?.add) && <div className="dispatch-slot-header">
        {!entries.length && <time dateTime={dayTime}>{time}</time>}
        {canWriteOrder && <button type="button" className="dispatch-slot-order" disabled={busy}
          aria-label={"Nová objednávka " + day.date + " " + time} title="Nová objednávka betonu"
          onClick={() => openNewOrder(day.date,time)}>▣</button>}
        {tasks?.add}
      </div>}
      {contents.length > 0 && <div className="dispatch-slot-entries">{contents}</div>}
    </div>;
  }

  function dayColumn(day: Day, times:string[], renderNotes?: (date: string) => ReactNode, renderTask?: TaskForSlot) {
    const orders=(day.orders??[]).filter(order=>shown(order)&&order.scheduled_local.slice(11)<regularStart);
    const tasks = renderTask?.(day.date,null);
    return <section className="dispatch-column" key={day.date} data-date={day.date}>
      {dayHeading(day)}
      <div className="dispatch-column-slots">{times.map(time => timeCell(day,time,renderTask))}</div>
      {(orders.length>0 || canWriteOrder || tasks?.entries.length || tasks?.add) && <div className="dispatch-outside">
        <h3>Mimo běžný rozvrh</h3>
        {orders.map(card)}{tasks?.entries}
        {canWriteOrder && <button type="button" className="dispatch-anytime-add" disabled={busy}
          aria-label={"Nová objednávka mimo rozvrh "+day.date} onClick={() => openNewOrder(day.date)}>+ Objednávka mimo rozvrh</button>}
        {tasks?.add}
      </div>}
      {renderNotes?.(day.date)}
    </section>;
  }

  function weekLayout(sidebar?: ReactNode, renderNotes?: (day: string) => ReactNode, renderTask?: TaskForSlot, tasks:TimedTask[]=[]){
    if (!calendar) return null;
    return <div className="dispatch-scroll" tabIndex={0} role="region" aria-label="Týdenní plán">
      <div className="dispatch-week">
        {calendar.days.slice(0,5).map(day => dayColumn(day,slotsFor(day,tasks),renderNotes,renderTask))}
        <div className="dispatch-weekend">{calendar.days.slice(5)
          .map(day => dayColumn(day,slotsFor(day,tasks),renderNotes,renderTask))}</div>
        <aside className="dispatch-sidebar" id="erp-week-notes" tabIndex={-1} aria-label="Přehled týdne">
          <section className="dispatch-side-card">
            <h3>Měsíc</h3>
            <div className="dispatch-month-label"><strong>{monthName(week)}</strong><small>{weekLabel}</small></div>
          </section>
          {sidebar}
        </aside>
      </div>
    </div>;
  }

  const returnToToday = (day:string) => setAnchor(day);
  const anchorInWeek = anchor >= week && anchor <= shift(week, 6) ? anchor : week;

  function dayLayout(sidebar?: ReactNode, renderNotes?: (day: string) => ReactNode, renderTask?: TaskForSlot, tasks:TimedTask[]=[]){
    return <div className="dispatch-day-layout">
      {calendar?.days.map(day => dayColumn(day,slotsFor(day,tasks),renderNotes,renderTask))}
      {sidebar && <aside className="dispatch-day-sidebar">{sidebar}</aside>}
    </div>;
  }
  const heading = view === "notes" ? "Poznámky" : view === "day" ? "Můj den" : "Plán betonárky";
  return <section className="dispatch" aria-labelledby="erp-dispatch-title">
    <header className="dispatch-intro">
      <div>
        <span className="dispatch-period-kind">{mode === "week" ? "Týden od " + longDay(week) : modeLabels[mode]}</span>
        <h1 id="erp-dispatch-title">{heading}</h1>
        <p>{view === "notes" ? "Interní poznámky a úkoly betonárny." : "Objednávky betonu a úkoly."}</p>
      </div>
      <div className="dispatch-actions">
        <button type="button" disabled={busy} onClick={() => { setAnchor(currentDay);}}>Dnes</button>
        {canWriteOrder && view !== "notes" && <button type="button" className="erp-button-primary" disabled={busy}
          onClick={() => openNewOrder(anchor)}>+ Objednávka betonu</button>}
      </div>
    </header>

    <div className="dispatch-toolbar">
      <div className="dispatch-navigation">
        <button type="button" disabled={busy} aria-label="Předchozí období" onClick={() => navigate(-1)}>‹</button>
        <strong>{periodLabel}</strong>
        <button type="button" disabled={busy} aria-label="Následující období" onClick={() => navigate(1)}>›</button>
        <button type="button" disabled={busy} onClick={() => {selectMode("week"); setAnchor(currentDay);}}>Tento týden</button>
      </div>
      <div className="dispatch-actions">
        {plant && <span className="dispatch-summary">{plant.name}
          {orderCount !== undefined && <> · {orderCount} objedn.</>}
          {knownVolume !== null && <> · <span title="Součet rozpoznaného objemu zobrazených objednávek">{m3(knownVolume)}</span></>}
        </span>}
        <a className="erp-button" href="#objednavky">Všechny objednávky</a>
        {view!=="notes" && calendar && !busy && <a className="erp-button" target="_blank" rel="noopener noreferrer"
          href={base+"dispatch/print/?"+new URLSearchParams({plant:plantId,date:start,view:mode,status})}>Tisk / PDF</a>}
        <details className="dispatch-settings">
          <summary className="erp-button">Nastavení plánu</summary>
          <div className="dispatch-settings-body">
            <label>Betonárna<select disabled={busy} value={plantId} onChange={event => {
              setPlantId(event.target.value);
            }}>{plants.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
            <label>Datum<input type="date" disabled={busy} value={anchor} min="1900-01-01" max="2199-12-31"
              onChange={event => { if (inRange(event.target.value)) {  setAnchor(event.target.value); } }} /></label>
            {view!=="notes"&&<label>Stav<select disabled={busy} value={status} onChange={event => setStatus(event.target.value)}>
              <option value="active">Nezrušené</option><option value="all">Všechny</option>
              {Object.entries(statuses).map(([key,value]) => <option value={key} key={key}>{value}</option>)}
            </select></label>}
            {view!=="notes"&&<div className="dispatch-modes" role="group" aria-label="Zobrazení plánu">
              {(Object.keys(modeLabels) as Mode[]).map(value => <button type="button" key={value} disabled={busy}
                aria-pressed={mode === value} onClick={() => selectMode(value)}>{modeLabels[value]}</button>)}
            </div>}
            <div className="dispatch-actions dispatch-settings-actions">
              <button type="button" disabled={busy||!pref} onClick={() => void savePreference()}>Uložit výchozí zobrazení</button>
              <button type="button" disabled={busy} onClick={() => setPrefReload(n=>n+1)}>Načíst uložené nastavení</button>
              <button type="button" disabled={busy||!plantId} onClick={() => setReload(n=>n+1)}>Obnovit</button>
              {canSeeNotes&&calendar&&mode!=="month"&&view!=="notes"&&<a className="erp-button" target="_blank" rel="noopener noreferrer"
                href={base+"dispatch/print/?"+new URLSearchParams({plant:plantId,date:start,view:mode,status,planner:"1"})}>
                Tisk včetně úkolů a poznámek</a>}
            </div>
          </div>
        </details>
      </div>
    </div>
    {prefNotice && <p role="status">{prefNotice}</p>}
    {prefError && <p role="alert" className="erp-alert">{prefError}</p>}
    {error && <p role="alert" className="erp-alert">{error}</p>}
    {!plantId ? <p>Nemáte dostupnou betonárnu.</p> : !calendar ? !error && <p role="status">Načítání plánu…</p> : <>
      {view === "notes" && canSeeNotes && <PlannerNotes key={organization+plantId+week+"notes"}
        url={base+"dispatch/"+plantId+"/planner-items/"} week={week} defaultDay={anchorInWeek}
        canWrite={permissions.includes("orders.planner_notes.write")} request={request} notesView />}
      {view !== "notes" && mode === "week" && (canSeeNotes ? <PlannerNotes key={organization+plantId+week}
        url={base+"dispatch/"+plantId+"/planner-items/"} week={week} defaultDay={anchorInWeek}
        canWrite={permissions.includes("orders.planner_notes.write")} request={request} layout={weekLayout} onToday={returnToToday} /> : weekLayout())}
      {view !== "notes" && mode === "day" && (canSeeNotes ? <PlannerNotes key={organization+plantId+week}
        url={base+"dispatch/"+plantId+"/planner-items/"} week={week} defaultDay={anchorInWeek}
        canWrite={permissions.includes("orders.planner_notes.write")} request={request} layout={dayLayout} dayView onToday={returnToToday} /> : dayLayout())}
      {view !== "notes" && mode === "month" && <div className="dispatch-scroll" tabIndex={0} role="region" aria-label="Měsíční plán">
        <div className="dispatch-month-grid">
          {dayNames.map(name => <div key={name} className="dispatch-month-heading">{name}</div>)}
          {Array.from({length:weekday(start)},(_,index) => <div className="dispatch-month-empty" key={index} />)}
          {calendar.days.map(day => <button type="button" className="dispatch-month-day" disabled={busy}
            key={day.date} onClick={() => openDay(day.date)}>
            <strong>{displayDate(day.date)}</strong><span>Objednávky: {visibleCount(day)}</span>
            <small>Plán: {m3(day.planned_m3)}</small><small>Rozpracováno: {m3(day.draft_m3)}</small>
            {day.unclassified > 0 && <small>Neúplný objem ({day.unclassified})</small>}
          </button>)}
        </div>
      </div>}
    </>}
  </section>;
}
