import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Supplier={id:string;name:string;ico:string;contact:string;active:boolean;version:number};
type Place={id:string;code:string;name:string;balance:string|null;sequence:number};
type Material={product_id:string;name:string;sku:string;unit:string;product_active:boolean;places:Place[]};
type Receipt={id:string;supplier:{name:string;ico:string};document:string;line_reference:string;product_name:string;sku:string;unit:string;quantity:string;unit_price:string;net_total:string;created_at:string;storage_code:string};
type SupplierPage={suppliers:Supplier[];has_next:boolean};
type MaterialPage={materials:Material[];has_next:boolean};
type ReceiptPage={receipts:Receipt[];has_next:boolean};
const fmt=(n:string,max=3)=>Number(n).toLocaleString("cs-CZ",{maximumFractionDigits:max});
const emptySupplier={id:"",name:"",ico:"",contact:"",active:true,version:0};
export function Purchases({base,permissions,request,onChanged}:{base:string;permissions:string[];request:Request;onChanged:()=>void}){
  const manage=permissions.includes("inventory.purchase.manage");
  const receive=manage&&permissions.includes("inventory.move");
  const [suppliers,setSuppliers]=useState<SupplierPage|null>(null);
  const [sq,setSq]=useState("");
  const [sp,setSp]=useState(1);
  const [archived,setArchived]=useState(false);
  const [supplier,setSupplier]=useState<Supplier|null>(null);
  const [edit,setEdit]=useState<Supplier|null>(null);
  const [reason,setReason]=useState("");
  const [materials,setMaterials]=useState<MaterialPage|null>(null);
  const [mq,setMq]=useState("");
  const [mp,setMp]=useState(1);
  const [material,setMaterial]=useState<Material|null>(null);
  const [place,setPlace]=useState("");
  const [draft,setDraft]=useState({document:"",line_reference:"1",quantity:"",unit_price:"",request_id:crypto.randomUUID()});
  const [receipts,setReceipts]=useState<ReceiptPage|null>(null);
  const [rq,setRq]=useState("");
  const [rp,setRp]=useState(1);
  const [revision,setRevision]=useState(0);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  useEffect(()=>{
    let stop=false;setSuppliers(null);
    request<SupplierPage>(base+"suppliers/?"+new URLSearchParams({q:sq,page:String(sp),archived:archived?"1":"0"})).then(v=>{if(!stop)setSuppliers(v);}).catch(e=>{if(!stop)setError(e.message);});
    return()=>{stop=true;};
  },[base,sq,sp,archived,revision]);
  useEffect(()=>{
    let stop=false;setMaterials(null);
    if(receive)request<MaterialPage>(base+"overview/?"+new URLSearchParams({q:mq,page:String(mp)})).then(v=>{if(!stop)setMaterials(v);}).catch(e=>{if(!stop)setError(e.message);});
    return()=>{stop=true;};
  },[base,mq,mp,revision,receive]);
  useEffect(()=>{
    let stop=false;setReceipts(null);
    request<ReceiptPage>(base+"receipts/?"+new URLSearchParams({q:rq,page:String(rp)})).then(v=>{if(!stop)setReceipts(v);}).catch(e=>{if(!stop)setError(e.message);});
    return()=>{stop=true;};
  },[base,rq,rp,revision]);
  function refresh(){setSupplier(null);setMaterial(null);setPlace("");setRevision(n=>n+1);setDraft(d=>({...d,request_id:crypto.randomUUID()}));}
  async function saveSupplier(e:FormEvent){
    e.preventDefault();if(!edit)return;setBusy(true);setError("");setNotice("");
    try{await request(base+"suppliers/"+(edit.id?edit.id+"/":""),{...edit,reason});setEdit(null);refresh();setNotice("Dodavatel uložen.");}
    catch(e){setError(e instanceof Error?e.message:"Dodavatele nelze uložit.");}finally{setBusy(false);}
  }
  async function saveReceipt(e:FormEvent){
    e.preventDefault();const p=material?.places.find(p=>p.id===place);if(!supplier||!p)return;setBusy(true);setError("");setNotice("");
    try{await request(base+"receipts/",{...draft,supplier_id:supplier.id,storage_id:p.id,sequence:p.sequence});setDraft({document:"",line_reference:"1",quantity:"",unit_price:"",request_id:crypto.randomUUID()});setRp(1);refresh();onChanged();setNotice("Nákupní příjem byl zapsán do skladu.");}
    catch(e){setError(e instanceof Error?e.message:"Příjem nelze uložit.");}finally{setBusy(false);}
  }
  function changeDraft(k:"document"|"line_reference"|"quantity"|"unit_price",value:string){setDraft(d=>({...d,[k]:value,request_id:crypto.randomUUID()}));}
  return <section className="crm-notes inventory"><header className="crm-header"><div><h3>Dodavatelé a nákup materiálu</h3><p>Evidence skutečných nákupních příjmů bez DPH. Nejde o přijaté faktury ani platby.</p></div><button disabled={busy} onClick={refresh}>Obnovit</button></header>
    {error&&<p role="alert" className="crm-error">{error}</p>}{notice&&<p role="status">{notice}</p>}
    <h4>Dodavatelé</h4><label>Vyhledat dodavatele<input disabled={busy} value={sq} onChange={e=>{setSq(e.target.value);setSp(1);}}/></label><label className="crm-inline"><input type="checkbox" checked={archived} disabled={busy} onChange={e=>{setArchived(e.target.checked);setSp(1);}}/> Včetně archivovaných</label>
    {suppliers?.suppliers.map(s=><div key={s.id} className="crm-line"><span>{s.name} {s.ico?"· IČO "+s.ico:""} · {s.active?"Aktivní":"Archivován"}</span><small>{s.contact}</small>{receive&&s.active&&<button type="button" disabled={busy} onClick={()=>{setSupplier(s);setDraft(d=>({...d,request_id:crypto.randomUUID()}));}}>Vybrat pro příjem</button>}{manage&&<button type="button" disabled={busy} onClick={()=>{setEdit({...s});setReason("");}}>Upravit</button>}</div>)}
    <div className="crm-pages"><button disabled={busy||sp<=1} onClick={()=>setSp(n=>n-1)}>Předchozí</button><span>{sp}</span><button disabled={busy||!suppliers?.has_next} onClick={()=>setSp(n=>n+1)}>Další</button></div>
    {manage&&<button disabled={busy} onClick={()=>{setEdit({...emptySupplier});setReason("");}}>+ Dodavatel</button>}
    {edit&&manage&&<form className="crm-form" onSubmit={saveSupplier}><label>Název<input required maxLength={200} disabled={busy} value={edit.name} onChange={e=>setEdit({...edit,name:e.target.value})}/></label><label>IČO<input maxLength={8} pattern="[0-9]{8}" disabled={busy} value={edit.ico} onChange={e=>setEdit({...edit,ico:e.target.value})}/></label><label>Kontakt<input maxLength={250} disabled={busy} value={edit.contact} onChange={e=>setEdit({...edit,contact:e.target.value})}/></label>{edit.id&&<><label className="crm-inline"><input type="checkbox" checked={edit.active} disabled={busy} onChange={e=>setEdit({...edit,active:e.target.checked})}/> Aktivní</label><label>Důvod změny<input required maxLength={500} disabled={busy} value={reason} onChange={e=>setReason(e.target.value)}/></label></>}<button disabled={busy}>Uložit</button><button type="button" disabled={busy} onClick={()=>setEdit(null)}>Zpět</button></form>}
    {receive&&<><h4>Nákupní příjem</h4><p>Dodavatel: {supplier?.name??"Vyberte dodavatele výše"}</p><label>Vyhledat materiál ve skladu<input disabled={busy} value={mq} onChange={e=>{setMq(e.target.value);setMp(1);setMaterial(null);setPlace("");}}/></label>
      {materials?.materials.filter(m=>m.product_active).map(m=><button type="button" className={"crm-person"+(material?.product_id===m.product_id?" selected":"")} key={m.product_id} disabled={busy} onClick={()=>{setMaterial(m);setPlace(m.places.length===1&&m.places[0].balance!==null?m.places[0].id:"");setDraft(d=>({...d,request_id:crypto.randomUUID()}));}}>{m.name} · {m.sku} · {m.unit}</button>)}
      <div className="crm-pages"><button disabled={busy||mp<=1} onClick={()=>setMp(n=>n-1)}>Předchozí</button><span>{mp}</span><button disabled={busy||!materials?.has_next} onClick={()=>setMp(n=>n+1)}>Další</button></div>
      {supplier&&material&&<form className="crm-form" onSubmit={saveReceipt}><h4>{material.name} · {supplier.name}</h4>
        {material.places.length===1&&place?<small>Sklad betonárny · {material.places[0].code}</small>:<label>Evidenční místo<select required disabled={busy} value={place} onChange={e=>{setPlace(e.target.value);setDraft(d=>({...d,request_id:crypto.randomUUID()}));}}><option value="">Vyberte místo s inventurou</option>{material.places.filter(p=>p.balance!==null).map(p=><option key={p.id} value={p.id}>{p.code} · {p.name}</option>)}</select></label>}
        <label>Číslo dodacího / nákupního dokladu<input required maxLength={100} disabled={busy} value={draft.document} onChange={e=>changeDraft("document",e.target.value)}/></label><label>Položka dokladu<input required maxLength={40} disabled={busy} value={draft.line_reference} onChange={e=>changeDraft("line_reference",e.target.value)}/></label>
        <label>Přijaté množství ({material.unit})<input type="number" required min={material.unit==="ks"?"1":".001"} step={material.unit==="ks"?"1":".001"} disabled={busy} value={draft.quantity} onChange={e=>changeDraft("quantity",e.target.value)}/></label>
        <label>Nákupní cena (Kč / {material.unit}, bez DPH)<input type="number" required min="0" step=".0001" disabled={busy} value={draft.unit_price} onChange={e=>changeDraft("unit_price",e.target.value)}/></label>
        {draft.quantity&&draft.unit_price&&<p>Orientační součet: {fmt(Number(draft.quantity)*Number(draft.unit_price)+"",2)} Kč bez DPH</p>}
        <p>Uložením vznikne skladový příjem. Stejné množství nezadávejte znovu ručně. Cena není účetní ocenění zásoby.</p><button disabled={busy||!place}>Zapsat nákupní příjem</button></form>}
    </>}
    <h4>Historie nákupních příjmů</h4><label>Vyhledat doklad / materiál / dodavatele<input disabled={busy} value={rq} onChange={e=>{setRq(e.target.value);setRp(1);}}/></label>
    <div className="inventory-table"><table><thead><tr><th>Doklad / datum</th><th>Dodavatel</th><th>Materiál</th><th>Množství</th><th>Kč / MJ bez DPH</th><th>Celkem Kč bez DPH</th></tr></thead><tbody>{receipts?.receipts.map(r=><tr key={r.id}><td>{r.document} · {r.line_reference}<small>{new Date(r.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</small></td><td>{r.supplier.name}</td><td>{r.product_name}<small>{r.storage_code}</small></td><td>{fmt(r.quantity)} {r.unit}</td><td>{fmt(r.unit_price,4)}</td><td>{fmt(r.net_total,2)}</td></tr>)}</tbody></table></div>
    <div className="crm-pages"><button disabled={busy||rp<=1} onClick={()=>setRp(n=>n-1)}>Předchozí</button><span>{rp}</span><button disabled={busy||!receipts?.has_next} onClick={()=>setRp(n=>n+1)}>Další</button></div>
    <small>Ceny z jednotlivých příjmů nejsou průměrná skladová cena. Oprava nákupního příjmu bude řešena samostatně.</small>
  </section>;
}
