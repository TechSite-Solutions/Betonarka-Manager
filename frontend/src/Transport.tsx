import {useEffect,useState,type FormEvent} from "react";
import "./customers.css";
import {RoutePreview} from "./RoutePreview";
import {ResourceSchedule} from "./ResourceSchedule";
import {GradeReview,type GradeResult} from "./GradeReview";
import type {PumpConfirmation} from "./DispatchFields";
import {ReservationResourceSelect,TripReservationEditor,type EditableTrip} from "./TripReservationEditor";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Plant={id:string;name:string;timezone?:string};
type Resource={id:string;kind:string;code:string;name:string;capacity_m3:string|null;boom_m:string|null;active:boolean;version:number};
type Order={id:string;version:number;status:string;customer_name:string;scheduled_local:string;confirmed_at:string|null;pump_confirmation:PumpConfirmation};
type ReturnObservation={id:string;quantity_m3:string;unexplained_m3:string;reference:string;reason:string;author:string;created_at:string;reconciliation_status:string};
type Trip=EditableTrip&{delivery_discrepancy_m3:string|null;return_observation:ReturnObservation|null;customer_name:string;mixer:string;driver:string;pump:string|null;cancelled:boolean;stage:string;loaded_m3:string|null;delivered_m3:string|null;departed_at:string|null;delivered_at:string|null;returned_at:string|null};
type Totals={ordered_m3:string|null;booked_m3:string;remaining_m3:string|null;reserved_m3:string;loaded_m3:string;delivered_m3:string;in_transit_m3:string;undelivered_m3:string|null;status:string;underallocated:boolean};
type TripPage={trips:Trip[];page:number;has_next:boolean;totals:Totals|null};
type OrderPage={orders:Order[];has_next:boolean};
const stages:Record<string,string>={reserved:"Rezervováno",dispatched:"Na cestě",delivered:"Dodáno – čeká na návrat",returned:"Ukončeno",cancelled:"Zrušeno"};
const actions:Record<string,string>={reserved:"Vypravit",dispatched:"Zapsat dodání",delivered:"Zapsat návrat"};
const kinds:Record<string,string>={mixer:"Autodomíchávač",driver:"Řidič",pump:"Čerpadlo"};
const fmt=(v:string|null)=>v===null?"Neznámé":Number(v).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" m³";
const localDay=(zone:string)=>{const p=new Intl.DateTimeFormat("en-CA",{timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());return ["year","month","day"].map(k=>p.find(x=>x.type===k)?.value).join("-");};
function PlantTransport({organization,plant,permissions,revision,onRefresh,request}:{
  organization:string;plant:Plant;permissions:string[];revision:number;onRefresh:()=>void;request:Request;
}){
  const base="/api/v1/organizations/"+organization+"/";
  const url=base+"transport/"+plant.id+"/";
  const manage=permissions.includes("transport.manage");
  const orderView=permissions.includes("orders.view");
  const plan=orderView&&permissions.includes("orders.plan")&&permissions.includes("transport.plan");
  const canConfirm=orderView&&permissions.includes("orders.confirm");
  const canExecute=orderView&&permissions.includes("transport.execute");
  const canRecordReturn=orderView&&permissions.includes("transport.return.record");
  const [returnDraft,setReturnDraft]=useState<{trip:Trip;quantity_m3:string;reference:string;reason:string;request_id:string;confirmed:boolean}|null>(null);
  useEffect(()=>{if(!canRecordReturn)setReturnDraft(null);},[canRecordReturn]);
  const [confirmation,setConfirmation]=useState(false);
  const [confirmReason,setConfirmReason]=useState("");
  const [execution,setExecution]=useState<{trip:Trip;action:string;quantity:string;reason:string}|null>(null);
  const [resources,setResources]=useState<Resource[]>([]);
  const [resource,setResource]=useState({kind:"mixer",code:"",name:"",capacity_m3:"8",boom_m:"36"});
  const [edit,setEdit]=useState<Resource|null>(null);
  const [reason,setReason]=useState("");
  const [orders,setOrders]=useState<OrderPage|null>(null);
  const [orderPage,setOrderPage]=useState(1);
  const [selected,setSelected]=useState<Order|null>(null);
  const [gradeData,setGradeData]=useState<{data:GradeResult;revision:number}|null>(null);
  const [gradeChoice,setGradeChoice]=useState("");
  const [day,setDay]=useState(()=>localDay(plant.timezone??"Europe/Prague"));
  const [page,setPage]=useState(1);
  const [trips,setTrips]=useState<TripPage|null>(null);
  const [showRoute,setShowRoute]=useState(false);
  const [booking,setBooking]=useState({mixer_id:"",driver_id:"",pump_id:"",starts_local:"",ends_local:"",quantity_m3:""});
  const [tripEdit,setTripEdit]=useState<Trip|null>(null);
  const [cancel,setCancel]=useState<Trip|null>(null);
  const [cancelReason,setCancelReason]=useState("");
  const selectedOrderId=selected?.id;
  const currentGrades=gradeData&&gradeData.data.order_id===selected?.id&&gradeData.revision===revision?gradeData.data:null;
  const selectedGrade=currentGrades?.grades.length===1?currentGrades.grades[0].product_id:gradeChoice;
  const [showReturnReview,setShowReturnReview]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  useEffect(()=>{
    let stopped=false;setResources([]);
    request<{resources:Resource[]}>(url+"resources/").then(r=>{if(!stopped)setResources(r.resources);}).catch(e=>{if(!stopped)setError(e instanceof Error?e.message:"Zdroje nelze načíst.");});
    return()=>{stopped=true;};
  },[url,revision]);
  useEffect(()=>{
    let stopped=false;setOrders(null);
    if(plan||canConfirm)request<OrderPage>(base+"orders/?"+new URLSearchParams({plant:plant.id,status:"planned",page:String(orderPage)})).then(r=>{if(!stopped)setOrders(r);}).catch(e=>{if(!stopped)setError(e instanceof Error?e.message:"Objednávky nelze načíst.");});
    return()=>{stopped=true;};
  },[base,plant.id,plan,canConfirm,orderPage,revision]);
  useEffect(()=>{
    if(!orderView||!selectedOrderId)return;
    let stopped=false;
    request<Order>(base+"orders/"+selectedOrderId+"/").then(order=>{
      if(stopped)return;
      if(order.status!=="planned"){
        select(null);
        return;
      }
      setSelected(current=>current?.id===order.id&&current.version<order.version?order:current);
    }).catch(e=>{if(!stopped)setError(e instanceof Error?e.message:"Objednávku nelze načíst.");});
    return()=>{stopped=true;};
  },[base,orderView,selectedOrderId,revision]);
  useEffect(()=>{
    let stopped=false;setTrips(null);
    if(orderView)request<TripPage>(url+"trips/?"+new URLSearchParams({...(selected?{order:selected.id}:{day}),page:String(page)})).then(r=>{if(!stopped)setTrips(r);}).catch(e=>{if(!stopped)setError(e instanceof Error?e.message:"Jízdy nelze načíst.");});
    return()=>{stopped=true;};
  },[url,orderView,day,selected?.id,page,revision]);
  async function mutate(fn:()=>Promise<unknown>,done:()=>void,message:string){
    setBusy(true);setError("");setNotice("");
    try{await fn();done();onRefresh();setNotice(message);}
    catch(e){setError(e instanceof Error?e.message:"Operaci nelze provést.");}
    finally{setBusy(false);}
  }
  function select(o:Order|null){if(o&&o.id===selected?.id)onRefresh();setGradeData(null);setGradeChoice("");setReturnDraft(null);setTripEdit(null);setShowRoute(false);setSelected(o);setPage(1);setCancel(null);setExecution(null);setConfirmation(false);setBooking({mixer_id:"",driver_id:"",pump_id:"",starts_local:o?.scheduled_local??"",ends_local:"",quantity_m3:""});}
  const chosen=resources.find(r=>r.id===booking.mixer_id&&r.active);
  const remaining=trips?.totals?.remaining_m3;
  const gradeRemaining=currentGrades?.grades.find(g=>g.product_id===selectedGrade)?.remaining_m3??null;
  const milli=(v:string)=>Math.round(Number(v)*1000);
  const capacity=chosen?.capacity_m3;
  const suggestion=capacity&&remaining!=null&&gradeRemaining!==null&&currentGrades?.classification_complete
    ?Math.max(0,Math.min(milli(capacity),milli(remaining),milli(gradeRemaining))):null;
  const estimate=capacity&&gradeRemaining!==null?Math.ceil(milli(gradeRemaining)/milli(capacity)):null;
  const selector=(field:"mixer_id"|"driver_id"|"pump_id")=><ReservationResourceSelect field={field}
    resources={resources} value={booking[field]} disabled={busy||!!tripEdit}
    onChange={value=>setBooking(current=>({...current,[field]:value}))}/>;
  return <div>
    {error&&<p role="alert" className="crm-error">{error}</p>}{notice&&<p role="status">{notice}</p>}
    <h3>Technika a řidiči</h3><div style={{overflowX:"auto"}}><table style={{width:"100%"}}><thead><tr><th>Typ</th><th>Kód</th><th>Název</th><th>Kapacita / dosah</th><th>Stav</th>{manage&&<th>Akce</th>}</tr></thead><tbody>{resources.map(r=><tr key={r.id}><td>{kinds[r.kind]}</td><td>{r.code}</td><td>{r.name}</td><td>{r.capacity_m3?fmt(r.capacity_m3):r.boom_m?r.boom_m+" m · "+(Number(r.boom_m)>=36?"Velké":"Malé"):"—"}</td><td>{r.active?"Aktivní":"Archivováno"}</td>{manage&&<td><button disabled={busy} onClick={()=>{setEdit({...r});setReason("");}}>Upravit</button></td>}</tr>)}</tbody></table></div>
    {edit&&manage&&<form className="crm-form" onSubmit={e=>{e.preventDefault();void mutate(()=>request(url+"resources/"+edit.id+"/",{version:edit.version,name:edit.name,active:edit.active,reason}),()=>setEdit(null),"Zdroj byl upraven.");}}>
      <h4>Upravit {edit.code}</h4><label>Název<input required maxLength={200} disabled={busy} value={edit.name} onChange={e=>setEdit({...edit,name:e.target.value})}/></label><label className="crm-inline"><input type="checkbox" checked={edit.active} disabled={busy} onChange={e=>setEdit({...edit,active:e.target.checked})}/> Aktivní</label><label>Důvod změny<input required maxLength={500} disabled={busy} value={reason} onChange={e=>setReason(e.target.value)}/></label><button disabled={busy}>Uložit</button><button type="button" disabled={busy} onClick={()=>setEdit(null)}>Zrušit</button>
    </form>}
    {manage&&<details><summary>+ Nový zdroj</summary><form className="crm-form" onSubmit={e=>{e.preventDefault();void mutate(()=>request(url+"resources/",resource),()=>setResource(r=>({...r,code:"",name:""})),"Zdroj byl vytvořen.");}}>
      <label>Typ<select value={resource.kind} disabled={busy} onChange={e=>setResource({...resource,kind:e.target.value})}>{Object.entries(kinds).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
      <label>Kód<input required maxLength={40} disabled={busy} value={resource.code} onChange={e=>setResource({...resource,code:e.target.value.toUpperCase()})}/></label><label>Název<input required maxLength={200} disabled={busy} value={resource.name} onChange={e=>setResource({...resource,name:e.target.value})}/></label>
      {resource.kind==="mixer"&&<label>Kapacita (m³)<input required type="number" min=".001" max="9999.999" step=".001" disabled={busy} value={resource.capacity_m3} onChange={e=>setResource({...resource,capacity_m3:e.target.value})}/></label>}
      {resource.kind==="pump"&&<label>Délka výložníku (m)<input required type="number" min=".1" max="9999.9" step=".1" disabled={busy} value={resource.boom_m} onChange={e=>setResource({...resource,boom_m:e.target.value})}/></label>}<button disabled={busy}>Přidat zdroj</button>
    </form></details>}
    {orderView&&<ResourceSchedule url={url+"resource-schedule/"} request={request} revision={revision} zone={plant.timezone??"Europe/Prague"}/>}
    {(plan||canConfirm)&&<section className="crm-notes"><h3>Naplánované objednávky</h3>
      <p>Vyberte objednávku pro rozdělení objemu na jízdy.</p>
      {orders?.orders.map(o=><button type="button" key={o.id} disabled={busy||!!returnDraft} className={"crm-person"+(selected?.id===o.id?" selected":"")} onClick={()=>select(o)}>{o.scheduled_local.replace("T"," ")} · {o.customer_name}</button>)}
      <div className="crm-pages"><button disabled={busy||!!returnDraft||orderPage<=1} onClick={()=>setOrderPage(n=>n-1)}>Předchozí</button><span>{orderPage}</span><button disabled={busy||!!returnDraft||!orders?.has_next} onClick={()=>setOrderPage(n=>n+1)}>Další</button></div>
      {selected&&<><h4>{selected.customer_name}</h4><GradeReview key={selected.id} url={url+"grade-review/"} orderId={selected.id} revision={revision} request={request} onResult={(data,loadedRevision)=>setGradeData({data,revision:loadedRevision})}/>{trips?.totals&&<p>Objednáno: {fmt(trips.totals.ordered_m3)} · Rezervováno před vypravením: {fmt(trips.totals.reserved_m3)} · Na cestě: {fmt(trips.totals.in_transit_m3)} · Dodáno: {fmt(trips.totals.delivered_m3)} · Zbývá rozdělit: {fmt(trips.totals.remaining_m3)} · Zbývá dodat: {fmt(trips.totals.undelivered_m3)}</p>}
      <p>{selected.confirmed_at?"Potvrzení zákazníkem zaznamenáno":"Čeká na potvrzení zákazníkem"}</p>
      {selected.pump_confirmation==="pending"&&<p className="pump-state-label">
        Čerpadlo čeká na potvrzení. Potvrzení dodavatele zapište v detailu objednávky.
      </p>}
      {trips?.totals?.underallocated&&<p role="alert">Potvrzená objednávka nemá celý objem rozdělen do jízd.</p>}
      {canConfirm&&!confirmation&&<button disabled={busy||!!returnDraft||!!tripEdit||(!selected.confirmed_at&&(selected.pump_confirmation==="pending"||!trips?.totals||Number(trips.totals.ordered_m3)<=0||trips.totals.remaining_m3===null||Number(trips.totals.remaining_m3)!==0))} onClick={()=>{setConfirmation(true);setConfirmReason("");}}>{selected.confirmed_at?"Odvolat potvrzení":"Zaznamenat potvrzení zákazníkem"}</button>}
      {canConfirm&&confirmation&&<form className="crm-form" onSubmit={e=>{e.preventDefault();const o=selected;void mutate(async()=>{const result=await request<Order>(base+"orders/"+o.id+"/confirmation/",{version:o.version,confirmed:!o.confirmed_at,reason:confirmReason});setSelected(result);},()=>setConfirmation(false),"Potvrzení objednávky bylo změněno.");}}><p>Potvrzení zaznamenejte pouze po skutečné dohodě se zákazníkem. Neověřuje sklad ani výrobní kapacitu.</p><label>Důvod / záznam dohody<input required maxLength={500} disabled={busy} value={confirmReason} onChange={e=>setConfirmReason(e.target.value)}/></label><button disabled={busy}>Uložit potvrzení</button><button type="button" disabled={busy} onClick={()=>setConfirmation(false)}>Zpět</button></form>}
      {plan&&<form className="crm-form" onSubmit={(e:FormEvent)=>{e.preventDefault();void mutate(()=>request(url+"trips/",{...booking,product_id:selectedGrade,order_id:selected.id,order_version:selected.version}),()=>setBooking(b=>({...b,quantity_m3:"",ends_local:""})),"Jízda byla rezervována.");}}>
        <label>Druh betonu<select required disabled={busy||!currentGrades} value={selectedGrade} onChange={e=>setGradeChoice(e.target.value)}><option value="">Vyberte druh betonu</option>{currentGrades?.grades.map(g=><option key={g.product_id} value={g.product_id}>{g.sku} · {g.name}</option>)}</select></label>
        {selector("mixer_id")}{selector("driver_id")}{selector("pump_id")}
        {selectedGrade&&<p>Zbývá rozdělit vybraný druh: {fmt(gradeRemaining)}.</p>}
        {estimate!==null&&<small>Teoretické minimum zbývajících jízd pro vybraný druh: {estimate} (bez posouzení trasy a času).</small>}
        <button type="button" disabled={busy||suggestion===null||suggestion<=0} onClick={()=>{if(suggestion!==null&&suggestion>0)setBooking(b=>({...b,quantity_m3:(suggestion/1000).toString()}));}}>Doplnit množství podle kapacity</button>
        <label>Množství betonu (m³)<input required type="number" min=".001" max={chosen?.capacity_m3??"9999.999"} step=".001" disabled={busy} value={booking.quantity_m3} onChange={e=>setBooking({...booking,quantity_m3:e.target.value})}/></label>
        <label>Začátek rezervace<input type="datetime-local" required disabled={busy} value={booking.starts_local} onChange={e=>setBooking({...booking,starts_local:e.target.value})}/></label>
        <button type="button" disabled={busy} onClick={()=>setShowRoute(v=>!v)}>{showRoute?"Skrýt odhad trasy":"Odhad trasy Mapy.com"}</button>
        {showRoute&&<RoutePreview key={selected.id+":"+booking.starts_local} url={url+"route-preview/"} orderId={selected.id} starts={booking.starts_local} request={request}/>}
        <label>Konec rezervace<input type="datetime-local" required disabled={busy} value={booking.ends_local} onChange={e=>setBooking({...booking,ends_local:e.target.value})}/></label>
        <p>Časové pásmo: {plant.timezone??"Europe/Prague"}. Všechny vybrané zdroje jsou rezervovány na celý interval.</p>
        <button disabled={busy||!!returnDraft||!!tripEdit||!trips?.totals||remaining==null||Number(remaining)<=0||!currentGrades?.classification_complete||!selectedGrade||(currentGrades.grades.length>1&&currentGrades.unattributed.trip_count>0)}>Rezervovat jízdu</button>
      </form>}<button disabled={busy||!!returnDraft} onClick={()=>select(null)}>Zpět na všechny jízdy</button></>}
    </section>}
    {orderView&&<section className="crm-notes"><h3>{selected?"Jízdy vybrané objednávky":"Rozpis jízd – 7 dní"}</h3>
      {!selected&&<label>Od data<input type="date" disabled={busy||!!returnDraft||!!tripEdit} value={day} onChange={e=>{if(e.target.value){setDay(e.target.value);setPage(1);}}}/></label>}
      {trips?.trips.map(t=><div className="crm-line" key={t.id}><strong>{t.starts_local.replace("T"," ")} – {t.ends_local.replace("T"," ")} · {fmt(t.quantity_m3)}</strong><span>{t.customer_name} · {t.planned_grade?t.planned_grade.sku+" (plán)":"Druh nepřiřazen"} · {t.mixer} · {t.driver}{t.pump?" · "+t.pump:""} · {stages[t.stage]}</span>{t.loaded_m3!==null&&<span>Naloženo: {fmt(t.loaded_m3)} · Dodáno: {fmt(t.delivered_m3)}</span>}{t.departed_at&&<small>Vypravení: {new Date(t.departed_at).toLocaleString("cs-CZ",{timeZone:plant.timezone??"Europe/Prague"})}</small>}{t.delivered_at&&<small>Dodání: {new Date(t.delivered_at).toLocaleString("cs-CZ",{timeZone:plant.timezone??"Europe/Prague"})}</small>}{t.returned_at&&<small>Návrat: {new Date(t.returned_at).toLocaleString("cs-CZ",{timeZone:plant.timezone??"Europe/Prague"})}</small>}{t.delivery_discrepancy_m3!==null&&Number(t.delivery_discrepancy_m3)>0&&<div><span>Rozdíl mezi naloženým a dodaným objemem: {fmt(t.delivery_discrepancy_m3)}</span>{t.return_observation?<p role="status">Změřený návrat betonu: {fmt(t.return_observation.quantity_m3)} · Nevysvětlený rozdíl: {fmt(t.return_observation.unexplained_m3)} · Čeká na vypořádání. {t.return_observation.reference} · {t.return_observation.author} · {new Date(t.return_observation.created_at).toLocaleString("cs-CZ",{timeZone:plant.timezone??"Europe/Prague"})} · {t.return_observation.reason}</p>:<p>Vrácený objem není změřen nebo evidován. Rozdíl sám o sobě neprokazuje návrat betonu.</p>}{canRecordReturn&&t.stage==="returned"&&!t.return_observation&&!returnDraft&&!execution&&!cancel&&!confirmation&&!tripEdit&&<button type="button" disabled={busy} onClick={()=>{setReturnDraft({trip:t,quantity_m3:"",reference:"",reason:"",request_id:crypto.randomUUID(),confirmed:false});setError("");setNotice("");}}>Zapsat změřený návrat betonu</button>}</div>}{plan&&t.stage==="reserved"&&(!t.order_confirmed||t.planned_grade)&&
        <button type="button" disabled={busy||!!returnDraft||!!tripEdit||!!execution||!!cancel||confirmation}
          onClick={()=>{setTripEdit(t);setError("");setNotice("");}}>Upravit rezervaci jízdy</button>}
        {canExecute&&actions[t.stage]&&<button disabled={busy||!!returnDraft||!!tripEdit} onClick={()=>{setCancel(null);setExecution({trip:t,action:t.stage==="reserved"?"depart":t.stage==="dispatched"?"deliver":"return",quantity:t.stage==="dispatched"?(t.loaded_m3??""):t.quantity_m3,reason:""});}}>{actions[t.stage]}</button>}{plan&&t.stage==="reserved"&&<button disabled={busy||!!returnDraft||!!tripEdit} onClick={()=>{setExecution(null);setCancel(t);setCancelReason("");}}>Zrušit rezervaci</button>}</div>)}
      {tripEdit&&plan&&<TripReservationEditor key={tripEdit.id} trip={tripEdit} resources={resources}
        gradeUrl={url+"grade-review/"} request={request} busy={busy}
        onSave={data=>void mutate(()=>request(url+"trips/"+tripEdit.id+"/edit/",data),
          ()=>setTripEdit(null),"Rezervace jízdy byla upravena.")}
        onCancel={()=>{setTripEdit(null);setError("");}}
        onReload={()=>{setTripEdit(null);setError("");onRefresh();}}/>}
      {returnDraft&&canRecordReturn&&<form className="crm-form" onSubmit={e=>{e.preventDefault();if(!returnDraft.confirmed)return;void mutate(()=>request(url+"trips/"+returnDraft.trip.id+"/return-observation/",{version:returnDraft.trip.version,quantity_m3:returnDraft.quantity_m3,reference:returnDraft.reference,reason:returnDraft.reason,request_id:returnDraft.request_id,confirm_measured:true}),()=>setReturnDraft(null),"Měření návratu bylo zaznamenáno. Čeká na vypořádání.");}}><h4>Změřený návrat betonu · {returnDraft.trip.mixer}</h4><p>Jízda: {returnDraft.trip.id} · {returnDraft.trip.customer_name}</p><p>Evidovaný rozdíl: {fmt(returnDraft.trip.delivery_discrepancy_m3)}. Zadejte pouze skutečně změřený objem, včetně výslovně změřené nuly. Pokud měření převyšuje rozdíl, je nutné samostatné vypořádání.</p><label>Skutečně vráceno (m³)<input type="number" min="0" max={returnDraft.trip.delivery_discrepancy_m3??"0"} step=".001" required disabled={busy} value={returnDraft.quantity_m3} onChange={e=>setReturnDraft({...returnDraft,quantity_m3:e.target.value,request_id:crypto.randomUUID()})}/></label><label>Doklad měření<input required maxLength={80} disabled={busy} value={returnDraft.reference} onChange={e=>setReturnDraft({...returnDraft,reference:e.target.value,request_id:crypto.randomUUID()})}/></label><label>Důvod<input required maxLength={500} disabled={busy} value={returnDraft.reason} onChange={e=>setReturnDraft({...returnDraft,reason:e.target.value,request_id:crypto.randomUUID()})}/></label><label className="crm-inline"><input type="checkbox" required disabled={busy} checked={returnDraft.confirmed} onChange={e=>setReturnDraft({...returnDraft,confirmed:e.target.checked})}/> Potvrzuji skutečné měření, nikoli odhad.</label><p>Bez skladového pohybu, změny dodaného objemu nebo účetního vypořádání. Záznam nelze přímo přepsat.</p><button disabled={busy||!returnDraft.confirmed}>Zapsat měření</button><button type="button" disabled={busy} onClick={()=>setReturnDraft(null)}>Zpět</button></form>}
      {execution&&canExecute&&<form className="crm-form" onSubmit={e=>{e.preventDefault();void mutate(()=>request(url+"trips/"+execution.trip.id+"/execute/",{version:execution.trip.version,action:execution.action,loaded_m3:execution.quantity,delivered_m3:execution.quantity,reason:execution.reason}),()=>setExecution(null),"Skutečný stav jízdy byl zaznamenán.");}}><h4>{actions[execution.trip.stage]} · {execution.trip.mixer}</h4>{execution.action!=="return"&&<label>{execution.action==="depart"?"Skutečně naloženo (m³)":"Skutečně dodáno (m³)"}<input type="number" min={execution.action==="depart"?".001":"0"} max={execution.action==="depart"?execution.trip.quantity_m3:execution.trip.loaded_m3??"0"} step=".001" required disabled={busy} value={execution.quantity} onChange={e=>setExecution({...execution,quantity:e.target.value})}/></label>}<label>Důvod / poznámka k záznamu<input required maxLength={500} disabled={busy} value={execution.reason} onChange={e=>setExecution({...execution,reason:e.target.value})}/></label><small>Čas zaznamená server při uložení. Ověřte skutečný stav; nejde o telemetrii.</small><button disabled={busy}>Zaznamenat</button><button type="button" disabled={busy} onClick={()=>setExecution(null)}>Zpět</button></form>}
      {cancel&&plan&&<form onSubmit={e=>{e.preventDefault();void mutate(()=>request(url+"trips/"+cancel.id+"/cancel/",{version:cancel.version,reason:cancelReason}),()=>setCancel(null),"Rezervace byla zrušena.");}}><h4>Zrušit rezervaci · {cancel.mixer}</h4><label>Důvod<input required maxLength={500} disabled={busy} value={cancelReason} onChange={e=>setCancelReason(e.target.value)}/></label><button disabled={busy}>Potvrdit zrušení</button> <button type="button" disabled={busy} onClick={()=>setCancel(null)}>Zpět</button></form>}
      <div className="crm-pages"><button disabled={busy||!!returnDraft||!!tripEdit||page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button disabled={busy||!!returnDraft||!!tripEdit||!trips?.has_next} onClick={()=>setPage(n=>n+1)}>Další</button></div>
    </section>}
    {orderView&&<section className="crm-notes"><h3>Návraty betonu k vypořádání</h3><button type="button" disabled={busy} onClick={()=>setShowReturnReview(v=>!v)}>{showReturnReview?"Skrýt přehled":"Zobrazit všechny nevyřešené návraty"}</button>{showReturnReview&&<ReturnReview url={url+"return-review/"} request={request} revision={revision} zone={plant.timezone??"Europe/Prague"}/>}</section>}
    <button disabled={busy} onClick={()=>{select(null);onRefresh();}}>Obnovit</button>
  </div>;
}
export function Transport({organization,plants,permissions,revision,onRefresh,request}:{
  organization:string;plants:Plant[];permissions:string[];revision:number;onRefresh:()=>void;request:Request;
}){
  const [id,setId]=useState(plants[0]?.id??"");
  const plant=plants.find(p=>p.id===id)??plants[0];
  return <section className="crm"><h2>Doprava a čerpadla</h2><p>Interní rezervace a ruční evidence vypravení, dodání a návratu. Nejde o telemetrii ani doklad o výrobě.</p>
    {plant?<><label>Betonárna<select value={plant.id} onChange={e=>setId(e.target.value)}>{plants.map(p=><option value={p.id} key={p.id}>{p.name}</option>)}</select></label>
    <PlantTransport key={organization+plant.id} organization={organization} plant={plant} permissions={permissions}
      revision={revision} onRefresh={onRefresh} request={request}/></>:<p>Nemáte dostupnou betonárnu.</p>}
  </section>;
}


function ReturnReview({url,request,revision,zone}:{url:string;request:Request;revision:number;zone:string}){
  const [kind,setKind]=useState("all");
  const [page,setPage]=useState(1);
  const [refresh,setRefresh]=useState(0);
  const [result,setResult]=useState<{trips:Trip[];has_next:boolean;kind:string;page:number}|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stopped=false;setResult(null);setError("");
    request<{trips:Trip[];has_next:boolean;kind:string;page:number}>(url+"?"+new URLSearchParams({kind,page:String(page)})).then(r=>{if(!stopped)setResult(r);}).catch(e=>{if(!stopped)setError(e instanceof Error?e.message:"Návraty nelze načíst.");});
    return()=>{stopped=true;};
  },[url,kind,page,revision,refresh]);
  const current=result?.kind===kind&&result.page===page?result:null;
  return <div><p>Přehled vrácených vozidel s kladným rozdílem mezi naloženým a dodaným objemem, bez omezení na vybraný týden. Pouze ke kontrole: žádné automatické vypořádání ani skladový pohyb.</p>
    <label>Stav měření<select value={kind} onChange={e=>{setKind(e.target.value);setPage(1);}}><option value="all">Všechny</option><option value="missing">Chybí měření</option><option value="measured">Změřeno, čeká na vypořádání</option></select></label>
    <button type="button" onClick={()=>{setResult(null);setRefresh(n=>n+1);}}>Obnovit přehled</button>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {!current&&!error&&<p>Načítání…</p>}
    {current&&!current.trips.length&&<p>Na této stránce nejsou žádné záznamy.</p>}
    {current?.trips.map(t=><details key={t.id}><summary>{t.returned_at?new Date(t.returned_at).toLocaleString("cs-CZ",{timeZone:zone}):"—"} · {t.customer_name} · {t.mixer} · {t.return_observation?"Čeká na vypořádání":"Chybí měření"}</summary><p>Jízda: {t.id} · Objednávka: {t.order_id}</p><p>Naloženo: {fmt(t.loaded_m3)} · Dodáno: {fmt(t.delivered_m3)} · Rozdíl: {fmt(t.delivery_discrepancy_m3)}</p>{t.return_observation?<><p>Změřený návrat: {fmt(t.return_observation.quantity_m3)} · Nevysvětlený rozdíl: {fmt(t.return_observation.unexplained_m3)}</p><p>Doklad: {t.return_observation.reference} · {t.return_observation.author} · {new Date(t.return_observation.created_at).toLocaleString("cs-CZ",{timeZone:zone})} · {t.return_observation.reason}</p></>:<p>Vrácené množství je neznámé; rozdíl není dokladem měření. Záznam měření je dostupný v rozpisu příslušné jízdy.</p>}</details>)}
    <div className="crm-pages"><button type="button" disabled={page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button type="button" disabled={!current?.has_next} onClick={()=>setPage(n=>n+1)}>Další</button></div>
  </div>;
}
