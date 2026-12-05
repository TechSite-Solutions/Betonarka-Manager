import {useEffect,useState,type FormEvent} from "react";
import {DispatchFields, DispatchNote, type DispatchFieldsValue} from "./DispatchFields";

type Request=<T>(url:string,data?:object)=>Promise<T>;
type Snapshot=Partial<DispatchFieldsValue>&{address:string;site_id?:string|null;contact_id?:string|null;contact_name:string;phone:string;email:string};
type Contact={name:string;phone:string;email:string};
type Choices={sites:{id:string;name:string;address:string}[];contacts:(Contact&{id:string})[];main:Contact};
type Options={order_id:string;version:number;eligible:boolean;blocked_reason:string|null;choices:Choices|null;source_fingerprint:string|null};
export type EditableOrder={
  id:string;version:number;scheduled_local:string;status:string;plant_name:string;customer_name:string;delivery:Snapshot;
  pump_confirmation:"not_required"|"pending"|"confirmed";
};
const currentFields=(delivery:Snapshot):DispatchFieldsValue=>({
  fraction:delivery.fraction??"",pump_type:delivery.pump_type??"none",
  pump_length:delivery.pump_length??null,pump_notes:delivery.pump_notes??"",notes:delivery.notes??"",winter_mix:delivery.winter_mix??false,
});
const shifts=[[-1440,"−1 den"],[1440,"+1 den"],[-60,"−1 hod."],[60,"+1 hod."],[-30,"−30 min"],[30,"+30 min"]] as const;

const localDateTime=(value:string)=>new Date(value+":00Z").toLocaleString("cs-CZ",{
  timeZone:"UTC",day:"numeric",month:"numeric",year:"numeric",hour:"2-digit",minute:"2-digit",
});

type MoveDetails={concrete:string;quantity:string;pump:string};
export function OrderEditor<T extends EditableOrder>({url,order,canEditDelivery,canPlan,quick,moveTo,moveDetails,request,onBusy,onClose,onSaved}:{
  url:string;order:T;canEditDelivery:boolean;canPlan:boolean;quick:boolean;moveTo?:string;moveDetails?:MoveDetails;request:Request;
  onBusy:(value:boolean)=>void;onClose:()=>void;onSaved:(order:T)=>void;
}){
  const [options,setOptions]=useState<Options|null>(null);
  const [optionsError,setOptionsError]=useState("");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [date,setDate]=useState((moveTo??order.scheduled_local).slice(0,10));
  const [time,setTime]=useState((moveTo??order.scheduled_local).slice(11,16));
  const [status,setStatus]=useState(order.status);
  const [reason,setReason]=useState("");
  const [address,setAddress]=useState(order.delivery.address);
  const [contact,setContact]=useState({
    contact_name:order.delivery.contact_name,phone:order.delivery.phone,email:order.delivery.email,
  });
  const [siteId,setSiteId]=useState("");
  const [contactId,setContactId]=useState("");
  const [fields,setFields]=useState(()=>currentFields(order.delivery));

  useEffect(()=>{
    if(!canEditDelivery)return;
    let active=true;
    request<Options>(url+"delivery/").then(result=>{
      if(!active)return;
      if(result.order_id!==order.id||result.version!==order.version){
        setOptionsError("Objednávka byla změněna. Zavřete úpravu a otevřete ji znovu.");
        return;
      }
      setOptions(result);
    }).catch(e=>{if(active)setOptionsError(e instanceof Error?e.message:"Údaje dodání nelze načíst.");});
    return()=>{active=false;};
  },[url,order.id,order.version,canEditDelivery,request]);

  const when=date+"T"+time;
  const scheduleChanged=when!==order.scheduled_local;
  const statusChanged=status!==order.status;
  const addressChanged=address.trim()!==order.delivery.address;
  const contactChanged=contact.contact_name.trim()!==order.delivery.contact_name||
    contact.phone.trim()!==order.delivery.phone||contact.email.trim()!==order.delivery.email;
  const newSite=!!siteId&&(siteId!==order.delivery.site_id||addressChanged);
  const newContact=contactId==="main"?!!order.delivery.contact_id||contactChanged:
    !!contactId&&(contactId!==order.delivery.contact_id||contactChanged);
  const original=currentFields(order.delivery);
  const fieldsChanged=fields.fraction!==original.fraction||fields.pump_type!==original.pump_type||
    fields.pump_length!==original.pump_length||fields.pump_notes.trim()!==original.pump_notes||fields.notes.trim()!==original.notes||fields.winter_mix!==original.winter_mix;
  const deliveryChanged=!!options?.eligible&&(newSite||newContact||addressChanged||contactChanged||fieldsChanged);
  const changed=scheduleChanged||statusChanged||deliveryChanged;
  const pumpNeedsReconfirmation=order.pump_confirmation==="confirmed"&&fields.pump_type!=="none"&&
    (scheduleChanged||(deliveryChanged&&(newSite||addressChanged||
      fields.pump_type!==original.pump_type||fields.pump_length!==original.pump_length)));

  function changeContact(key:keyof typeof contact,value:string){
    setContactId("");
    setContact(current=>({...current,[key]:value}));
  }

  function shift(minutes:number){
    const value=new Date(when+":00Z");
    if(Number.isNaN(value.valueOf()))return;
    value.setUTCMinutes(value.getUTCMinutes()+minutes);
    const local=value.toISOString();
    setDate(local.slice(0,10));setTime(local.slice(11,16));
  }

  async function save(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    if(busy||!changed)return;
    setBusy(true);onBusy(true);setError("");
    try {
      const result=await request<T>(url,{
        action:"edit",version:order.version,
        ...(scheduleChanged?{scheduled_local:when}:{}),
        ...(statusChanged?{status,reason}:{}),
        ...(deliveryChanged?{delivery_change:{
          address_mode:newSite?"site":addressChanged?"manual":"keep",site_id:siteId,address,
          contact_mode:newContact?(contactId==="main"?"main":"contact"):contactChanged?"manual":"keep",contact_id:contactId,...contact,
          source_fingerprint:options?.source_fingerprint,
          ...(fieldsChanged?{dispatch_fields:fields}:{}),
        }}:{}),
      });
      onSaved(result);
    } catch(e){setError(e instanceof Error?e.message:"Objednávku nelze uložit.");}
    finally{setBusy(false);onBusy(false);}
  }

  const shortcuts=<div className="planner-date-shifts">
    {shifts.map(([minutes,label])=><button type="button" key={minutes} onClick={()=>shift(minutes)}>{label}</button>)}
  </div>;

  return <form className="planner-form" onSubmit={save}>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {quick&&moveDetails?<dl className="planner-move-review">
      <div><dt>Zákazník</dt><dd>{order.customer_name}</dd></div>
      <div><dt>Beton</dt><dd>{moveDetails.concrete}</dd></div>
      <div><dt>Množství</dt><dd>{moveDetails.quantity}</dd></div>
      <div><dt>Čerpadlo</dt><dd>{moveDetails.pump}</dd></div>
      <div><dt>Původní termín</dt><dd>{localDateTime(order.scheduled_local)}</dd></div>
      {date&&time&&<div><dt>Nový termín</dt><dd><strong>{localDateTime(when)}</strong></dd></div>}
    </dl>:<p className="planner-note">{order.customer_name} · {order.plant_name}</p>}
    <fieldset className="planner-fields" disabled={busy}>
      {!moveTo&&<><div className="planner-field-row">
        <label>Datum dodávky<input type="date" required min="1900-01-01" max="2199-12-31"
          value={date} onChange={event=>setDate(event.target.value)} /></label>
        <label>Čas dodávky<input type="time" required value={time} onChange={event=>setTime(event.target.value)} /></label>
      </div>
      {quick?shortcuts:<details className="planner-order-more">
        <summary>Rychlý přesun</summary>
        {shortcuts}
      </details>}</>}
      {(pumpNeedsReconfirmation||(quick&&scheduleChanged&&order.pump_confirmation==="pending"))&&
        <p className="pump-state pump-state-pending" role="status">
          {pumpNeedsReconfirmation?"Po uložení bude nutné čerpadlo znovu potvrdit u dodavatele.":
            "Čerpadlo na nový termín musí potvrdit dodavatel."}
        </p>}
      {!quick&&<>
      <label>Stav objednávky<select value={status} onChange={event=>setStatus(event.target.value)}>
        <option value="draft">Rozpracováno</option>
        {canPlan&&<option value="planned">Interně naplánováno</option>}
        <option value="cancelled">Zrušeno</option>
      </select></label>
      {statusChanged&&<label>Důvod změny stavu<input required maxLength={500}
        value={reason} onChange={event=>setReason(event.target.value)} /></label>}
      {canEditDelivery&&!options&&!optionsError&&<p role="status">Načítání údajů dodání…</p>}
      {canEditDelivery&&(optionsError||options?.blocked_reason)&&<p role="status">{optionsError||options?.blocked_reason}</p>}
      {options?.eligible&&<>
        <DispatchFields value={fields} onChange={setFields}/>
        <label>Adresa stavby<textarea rows={2} maxLength={500} required={addressChanged}
          value={address} onChange={event=>{setSiteId("");setAddress(event.target.value);}} /></label>
        <div className="planner-field-row">
          <label>Kontaktní osoba<input maxLength={200} required={contactChanged&&!contactId}
            value={contact.contact_name} onChange={event=>changeContact("contact_name",event.target.value)}/></label>
          <label>Telefon<input type="tel" maxLength={64}
            value={contact.phone} onChange={event=>changeContact("phone",event.target.value)}/></label>
        </div>
        <label>E-mail<input type="email" maxLength={254} value={contact.email}
          onChange={event=>changeContact("email",event.target.value)}/></label>
        {options.choices&&<details className="planner-order-more">
          <summary>Vybrat z adresáře</summary>
          {options.choices.sites.length>0&&<label>Uložená stavba<select value={siteId} onChange={event=>{
            const site=options.choices?.sites.find(site=>site.id===event.target.value);
            setSiteId(site?.id??"");setAddress(site?.address??order.delivery.address);
          }}>
            <option value="">Stavba objednávky</option>
            {options.choices.sites.map(site=><option key={site.id} value={site.id}>{site.name} · {site.address}</option>)}
          </select></label>}
          <label>Uložený kontakt<select value={contactId} onChange={event=>{
            const id=event.target.value;
            const chosen=id==="main"?options.choices?.main:options.choices?.contacts.find(contact=>contact.id===id);
            setContactId(chosen?id:"");setContact({
              contact_name:chosen?.name??order.delivery.contact_name,
              phone:chosen?.phone??order.delivery.phone,
              email:chosen?.email??order.delivery.email,
            });
          }}>
            <option value="">Kontakt objednávky</option><option value="main">Aktuální hlavní kontakt zákazníka</option>
            {options.choices.contacts.map(contact=><option key={contact.id} value={contact.id}>{contact.name} · {contact.phone}</option>)}
          </select></label>
        </details>}
        <DispatchNote value={fields.notes} onChange={notes=>setFields(current=>({...current,notes}))}/>
      </>}
      </>}
    </fieldset>
    <div className="planner-dialog-actions">
      <button type="button" disabled={busy} onClick={onClose}>{moveTo?"Zrušit přesun":"Zpět"}</button>
      <button className="erp-button-primary" disabled={busy||!changed}>
        {quick?"Potvrdit přesun":statusChanged&&status==="cancelled"?"Zrušit objednávku":"Uložit změny"}
      </button>
    </div>
  </form>;
}
