import {useEffect,useState,type FormEvent} from "react";
import "./customers.css";
import {CommercialTerms} from "./CommercialTerms";

type Values={kind:string;name:string;ico:string;dic:string;phone:string;email:string;billing_address:string};
type Customer=Values&{id:string;code:string;active:boolean;version:number};
type Contact={id:string;name:string;phone:string;email:string};
type Site={id:string;name:string;address:string};
type Note={id:string;text:string;author:string;created_at:string};
type Detail=Customer&{contacts:Contact[];sites:Site[]};
type Page={customers:Customer[];page:number;has_next:boolean};
type Request=<T>(url:string,data?:object)=>Promise<T>;
const empty=():Values=>({kind:"company",name:"",ico:"",dic:"",phone:"",email:"",billing_address:""});
const labels:Record<keyof Values,string>={kind:"Typ zákazníka",name:"Jméno / název firmy",ico:"IČO",dic:"DIČ",phone:"Telefon",email:"E-mail",billing_address:"Fakturační adresa"};
const limits:Record<keyof Values,number>={kind:16,name:200,ico:8,dic:32,phone:64,email:254,billing_address:500};

export function Customers({organization,permissions,request}:{organization:string;permissions:string[];request:Request}){
  const base="/api/v1/organizations/"+organization+"/customers/";
  const write=permissions.includes("crm.write");
  const notesAllowed=permissions.includes("crm.notes");
  const [query,setQuery]=useState("");
  const [archived,setArchived]=useState(false);
  const [page,setPage]=useState(1);
  const [rows,setRows]=useState<Page|null>(null);
  const [selected,setSelected]=useState("");
  const [detail,setDetail]=useState<Detail|null>(null);
  const [notes,setNotes]=useState<Note[]>([]);
  const [revision,setRevision]=useState(0);
  const [loading,setLoading]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [mode,setMode]=useState<"new"|"edit"|null>(null);
  const [values,setValues]=useState<Values>(empty);
  const [active,setActive]=useState(true);
  const [version,setVersion]=useState(0);
  const [reason,setReason]=useState("");
  const [childKind,setChildKind]=useState<"contacts"|"sites"|null>(null);
  const [childName,setChildName]=useState("");
  const [childPhone,setChildPhone]=useState("");
  const [childEmail,setChildEmail]=useState("");
  const [childAddress,setChildAddress]=useState("");
  const [noteText,setNoteText]=useState("");

  useEffect(()=>{
    let cancelled=false;
    setLoading(true);
    const params=new URLSearchParams({q:query,page:String(page),archived:archived?"1":"0"});
    request<Page>(base+"?"+params).then(v=>{if(!cancelled)setRows(v);})
      .catch(e=>{if(!cancelled){setRows(null);setError(e instanceof Error?e.message:"Adresář nelze načíst.");}})
      .finally(()=>{if(!cancelled)setLoading(false);});
    return()=>{cancelled=true;};
  },[organization,query,page,archived,revision]);
  useEffect(()=>{
    let cancelled=false;
    setDetail(null);setNotes([]);
    if(selected){
      request<Detail>(base+selected+"/").then(v=>{if(!cancelled)setDetail(v);})
        .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Zákazníka nelze načíst.");});
      if(notesAllowed)request<{notes:Note[]}>(base+selected+"/notes/").then(v=>{if(!cancelled)setNotes(v.notes);})
        .catch(e=>{if(!cancelled)setError(e instanceof Error?e.message:"Poznámky nelze načíst.");});
    }
    return()=>{cancelled=true;};
  },[organization,selected,revision,notesAllowed]);
  function select(id:string){
    setSelected(id);setMode(null);setChildKind(null);setNoteText("");setError("");
  }
  function begin(isNew:boolean){
    if(isNew){setValues(empty());setActive(true);setVersion(0);}
    else if(detail){setValues(Object.fromEntries(Object.keys(empty()).map(k=>[k,detail[k as keyof Values]])) as Values);setActive(detail.active);setVersion(detail.version);}
    setReason("");setError("");setMode(isNew?"new":"edit");
  }
  async function mutate(operation:()=>Promise<void>){
    setBusy(true);setError("");
    try{await operation();setRevision(n=>n+1);}catch(e){setError(e instanceof Error?e.message:"Operaci nelze provést.");}
    finally{setBusy(false);}
  }
  function save(e:FormEvent){
    e.preventDefault();
    void mutate(async()=>{
      const c=mode==="new"?await request<Customer>(base,values):await request<Detail>(base+selected+"/",{...values,active,version,reason});
      setMode(null);setSelected(c.id);
    });
  }
  function addChild(e:FormEvent){
    e.preventDefault();
    void mutate(async()=>{
      await request(base+selected+"/"+childKind+"/",childKind==="contacts"?{name:childName,phone:childPhone,email:childEmail}:{name:childName,address:childAddress});
      setChildKind(null);setChildName("");setChildPhone("");setChildEmail("");setChildAddress("");
    });
  }
  return <section className="crm">
    <header className="crm-header"><div><h2>Zákazníci</h2><p>Adresář firem a soukromých osob</p></div>{write&&<button disabled={busy} onClick={()=>begin(true)}>+ Nový zákazník</button>}</header>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    <div className="crm-layout">
      <aside className="crm-directory">
        <label>Hledat zákazníka<input type="search" value={query} placeholder="Jméno, IČO, telefon, kód…" onChange={e=>{setQuery(e.target.value);setPage(1);}}/></label>
        <label className="crm-inline"><input type="checkbox" checked={archived} onChange={e=>{setArchived(e.target.checked);setPage(1);}}/> Včetně archivovaných</label>
        {loading?<p role="status">Načítání…</p>:rows?.customers.length===0?<p>Žádní zákazníci.</p>:rows?.customers.map(c=><button type="button" className={"crm-person"+(selected===c.id?" selected":"")} key={c.id} disabled={busy} onClick={()=>select(c.id)}>
          <span className="crm-avatar">{c.name.split(/\s+/).slice(0,2).map(n=>n[0]).join("").toUpperCase()}</span><span><strong>{c.name}</strong><small>{c.phone||c.ico||c.code}</small>{!c.active&&<small>Archivován</small>}</span>
        </button>)}
        <div className="crm-pages"><button disabled={page<=1||loading} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button disabled={!rows?.has_next||loading} onClick={()=>setPage(n=>n+1)}>Další</button></div>
      </aside>
      <article className="crm-card">
      {mode?<form onSubmit={save} className="crm-form">
        <h3>{mode==="new"?"Nový zákazník":"Upravit zákazníka"}</h3>
        <label>Typ zákazníka<select value={values.kind} onChange={e=>setValues(v=>({...v,kind:e.target.value,...(e.target.value==="person"?{ico:"",dic:""}:{})}))}><option value="company">Firma / podnikatel</option><option value="person">Soukromá osoba</option></select></label>
        {(Object.keys(empty()) as (keyof Values)[]).filter(k=>k!=="kind"&&(values.kind==="company"||!["ico","dic"].includes(k))).map(k=><label key={k}>{labels[k]}<input value={values[k]} required={k==="name"} type={k==="email"?"email":k==="phone"?"tel":"text"} maxLength={limits[k]} onChange={e=>setValues(v=>({...v,[k]:e.target.value}))}/></label>)}
        {mode==="edit"&&<><label className="crm-inline"><input type="checkbox" checked={active} onChange={e=>setActive(e.target.checked)}/> Aktivní zákazník</label><label>Důvod změny<input required maxLength={500} value={reason} onChange={e=>setReason(e.target.value)}/></label></>}
        <div><button disabled={busy}>Uložit</button> <button type="button" disabled={busy} onClick={()=>setMode(null)}>Zrušit</button></div>
      </form>:detail?<><header className="crm-header"><div><h3>{detail.name}</h3><p>Zákaznický kód: <strong>{detail.code}</strong></p><small>{detail.active?"Aktivní":"Archivován"}</small></div>{write&&<button disabled={busy} onClick={()=>begin(false)}>Upravit</button>}</header>
        <dl>{(Object.keys(labels) as (keyof Values)[]).filter(k=>k!=="kind"&&k!=="name").map(k=><div key={k}><dt>{labels[k]}</dt><dd>{detail[k]||"—"}</dd></div>)}</dl>
        <h4>Kontaktní osoby</h4>{detail.contacts.map(c=><div key={c.id} className="crm-line"><strong>{c.name}</strong><span>{[c.phone,c.email].filter(Boolean).join(" · ")}</span></div>)}
        {write&&detail.active&&<button disabled={busy} onClick={()=>{setChildKind("contacts");setChildName("");setChildPhone("");setChildEmail("");}}>+ Kontakt</button>}
        <h4>Stavby a adresy</h4>{detail.sites.map(s=><div key={s.id} className="crm-line"><strong>{s.name}</strong><span>{s.address}</span></div>)}
        {write&&detail.active&&<button disabled={busy} onClick={()=>{setChildKind("sites");setChildName("");setChildAddress("");}}>+ Stavba</button>}
        {childKind&&<form className="crm-form" onSubmit={addChild}><label>{childKind==="contacts"?"Jméno":"Název stavby"}<input required maxLength={200} value={childName} onChange={e=>setChildName(e.target.value)}/></label>{childKind==="contacts"?<><label>Telefon<input type="tel" maxLength={64} value={childPhone} onChange={e=>setChildPhone(e.target.value)}/></label><label>E-mail<input type="email" maxLength={254} value={childEmail} onChange={e=>setChildEmail(e.target.value)}/></label></>:<label>Adresa<input required maxLength={500} value={childAddress} onChange={e=>setChildAddress(e.target.value)}/></label>}<div><button disabled={busy}>Přidat</button> <button type="button" onClick={()=>setChildKind(null)}>Zrušit</button></div></form>}
        {permissions.includes("crm.terms.view")&&<CommercialTerms key={detail.id} url={base+detail.id+"/terms/"} canWrite={permissions.includes("crm.terms.write")} active={detail.active} request={request}/>}
        {notesAllowed&&<section className="crm-notes"><h4>Interní poznámky</h4><small>Pouze pro oprávněné osoby. Uvádějte věcné obchodní informace.</small>{notes.map(n=><div className="crm-line" key={n.id}><strong>{n.author} · {new Date(n.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</strong><span>{n.text}</span></div>)}<form onSubmit={e=>{e.preventDefault();void mutate(async()=>{await request(base+selected+"/notes/",{text:noteText});setNoteText("");});}}><textarea required maxLength={2000} value={noteText} aria-label="Interní poznámka" onChange={e=>setNoteText(e.target.value)}/><button disabled={busy||!noteText.trim()}>Přidat poznámku</button></form></section>}
      </>:<p>Vyberte zákazníka v adresáři.</p>}
      </article>
    </div>
  </section>;
}
