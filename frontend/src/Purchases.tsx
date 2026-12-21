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
  const canReview=permissions.includes("inventory.purchase.view")&&permissions.includes("inventory.valuation.view");
  const [reviewId,setReviewId]=useState("");
  const [correctionReceipt,setCorrectionReceipt]=useState<Receipt|null>(null);
  const canCorrect=permissions.includes("inventory.purchase.correct");
  useEffect(()=>{if(!canReview)setReviewId("");},[canReview]);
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
    <div className="inventory-table"><table><thead><tr><th>Doklad / datum</th><th>Dodavatel</th><th>Materiál</th><th>Množství</th><th>Kč / MJ bez DPH</th><th>Celkem Kč bez DPH</th>{canReview&&<th>Kontrola</th>}<th>Podklad opravy</th></tr></thead><tbody>{receipts?.receipts.map(r=><tr key={r.id}><td>{r.document} · {r.line_reference}<small>{new Date(r.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</small></td><td>{r.supplier.name}</td><td>{r.product_name}<small>{r.storage_code}</small></td><td>{fmt(r.quantity)} {r.unit}</td><td>{fmt(r.unit_price,4)}</td><td>{fmt(r.net_total,2)}</td>{canReview&&<td><button type="button" disabled={busy} onClick={()=>setReviewId(r.id)}>Prověřit příjem</button></td>}<td><button type="button" disabled={busy} onClick={()=>setCorrectionReceipt(r)}>Podklad opravy</button></td></tr>)}</tbody></table></div>
    <div className="crm-pages"><button disabled={busy||rp<=1} onClick={()=>setRp(n=>n-1)}>Předchozí</button><span>{rp}</span><button disabled={busy||!receipts?.has_next} onClick={()=>setRp(n=>n+1)}>Další</button></div>
    {canReview&&reviewId&&<ReceiptReview key={reviewId} url={base+"receipts/"+reviewId+"/review/"} request={request} revision={revision} onClose={()=>setReviewId("")}/>}
    {correctionReceipt&&<CorrectionEvidence key={correctionReceipt.id} receipt={correctionReceipt} url={base+"receipts/"+correctionReceipt.id+"/correction-evidence/"} request={request} canCorrect={canCorrect} onClose={()=>setCorrectionReceipt(null)}/>}
    <small>Ceny z jednotlivých příjmů nejsou průměrná skladová cena. Oprava nákupního příjmu bude řešena samostatně.</small>
  </section>;
}


type ReviewMovement={id:string;sequence:number;kind:string;delta:string;balance:string;reason:string;author:string};
type PoolEvent={id:string;sequence:number;method:string;quantity:string|null;value:string|null;issue_cost:string|null;storage_code:string|null;movement_kind:string|null};
type ReceiptReviewData={receipt:Receipt;original_movement:ReviewMovement;current_location_balance:string|null;current_location_sequence:number;current_pool:{quantity:string|null;value:string|null;average:string|null};valuation_anchor:PoolEvent|null;later_location_movements:ReviewMovement[];later_pool_events:PoolEvent[];page:number;has_next:boolean;pool_history_known:boolean};
const exact=(v:string|null)=>v===null?"Neznámé":v.replace(".",",");
const movementLabels:Record<string,string>={receipt:"Příjem",issue:"Výdej",count:"Inventura",reversal:"Storno"};
const valuationLabels:Record<string,string>={priced_receipt:"Oceněný příjem",weighted_issue:"Výdej váženým průměrem",count_decrease:"Snížení inventurou",count_unchanged:"Inventura bez změny",batch_void_restore:"Storno výroby",verified_checkpoint:"Doložené ocenění",unknown:"Neznámé ocenění",empty:"Prázdná zásoba"};
function ReceiptReview({url,request,revision,onClose}:{url:string;request:Request;revision:number;onClose:()=>void}){
  const [page,setPage]=useState(1);
  const [refresh,setRefresh]=useState(0);
  const [data,setData]=useState<ReceiptReviewData|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stop=false;setData(null);setError("");
    request<ReceiptReviewData>(url+"?page="+page).then(v=>{if(!stop)setData(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Příjem nelze prověřit.");});
    return()=>{stop=true;};
  },[url,page,revision,refresh]);
  const current=data?.page===page?data:null;
  return <section className="crm-notes"><h4>Kontrola nákupního příjmu</h4>
    <button type="button" onClick={()=>{setData(null);setRefresh(n=>n+1);}}>Obnovit kontrolu</button> <button type="button" onClick={onClose}>Zavřít</button>
    <p>Pouze kontrola evidence. Shoda množství neprokazuje, že původní materiál zůstal ve skladu. Nejde o povolení vratky ani účetní opravu.</p>
    {error&&<p role="alert" className="crm-error">{error}</p>}{!current&&!error&&<p>Načítání…</p>}
    {current&&<><p>{current.receipt.document} · {current.receipt.line_reference} · {current.receipt.product_name} · {current.receipt.storage_code}</p>
    <p>Původní příjem: {exact(current.receipt.quantity)} {current.receipt.unit} · {exact(current.receipt.net_total)} Kč bez DPH · pohyb #{current.original_movement.sequence}</p>
    <p>Aktuální evidovaná zásoba místa: {exact(current.current_location_balance)} {current.receipt.unit} · celá betonárna: {exact(current.current_pool.quantity)} {current.receipt.unit} · evidovaná hodnota: {exact(current.current_pool.value)} Kč.</p>
    <h5>Pozdější pohyby stejného místa</h5>{!current.later_location_movements.length&&<p>Na této stránce nejsou pohyby.</p>}
    {current.later_location_movements.map(m=><p key={m.id}>#{m.sequence} · {movementLabels[m.kind]??"Jiný pohyb"} · {exact(m.delta)} · zásoba {exact(m.balance)} · {m.author} · {m.reason}</p>)}
    <h5>Pozdější ocenění materiálu v celé betonárně</h5>{!current.pool_history_known?<p role="alert">Chybí původní událost ocenění. Pozdější historii nelze bezpečně přiřadit.</p>:<>{!current.later_pool_events.length&&<p>Na této stránce nejsou události.</p>}{current.later_pool_events.map(v=><p key={v.id}>#{v.sequence} · {v.storage_code??"Celá betonárna"} · {valuationLabels[v.method]??"Jiné ocenění"} · množství {exact(v.quantity)} · hodnota {exact(v.value)} Kč · náklad výdeje {exact(v.issue_cost)} Kč</p>)}</>}
    <div className="crm-pages"><button type="button" disabled={page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button type="button" disabled={!current.has_next} onClick={()=>setPage(n=>n+1)}>Další</button></div></>}
  </section>;
}


type Evidence={id:string;kind:string;document:string;line_reference:string;quantity:string|null;net_delta:string|null;unit:string;reason:string;author:string;created_at:string;status:string};
const correctionKinds:Record<string,string>={physical_return:"Skutečně vrácený materiál",price_only:"Doložená změna ceny",erroneous_receipt:"Chybně evidovaný celý příjem"};
const newCorrection=()=>({kind:"physical_return",document:"",line_reference:"1",quantity:"",net_delta:"",reason:"",request_id:crypto.randomUUID(),confirm_evidence_only:false});
function CorrectionEvidence({receipt,url,request,canCorrect,onClose}:{receipt:Receipt;url:string;request:Request;canCorrect:boolean;onClose:()=>void}){
  const [result,setResult]=useState<{evidence:Evidence|null}|null>(null);
  const [draft,setDraft]=useState(newCorrection);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stop=false;setResult(null);setError("");
    request<{evidence:Evidence|null}>(url).then(r=>{if(!stop)setResult(r);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Podklad nelze načíst.");});
    return()=>{stop=true;};
  },[url]);
  const change=(key:"kind"|"document"|"line_reference"|"quantity"|"net_delta"|"reason",value:string)=>setDraft(d=>({...d,[key]:value,request_id:crypto.randomUUID(),confirm_evidence_only:false}));
  async function submit(e:FormEvent){
    e.preventDefault();if(!canCorrect||!draft.confirm_evidence_only||busy)return;
    setBusy(true);setError("");
    try{setResult(await request<{evidence:Evidence|null}>(url,{...draft,quantity:draft.kind==="physical_return"?draft.quantity:null,net_delta:draft.kind==="price_only"?draft.net_delta:null}));}
    catch(e){setError(e instanceof Error?e.message:"Podklad nelze uložit.");}finally{setBusy(false);}
  }
  const row=result?.evidence;
  return <section className="crm-notes"><h4>Podklad opravy nákupu</h4><button type="button" disabled={busy} onClick={onClose}>Zavřít</button>
    <p>{receipt.document} · {receipt.line_reference} · {receipt.product_name} · {exact(receipt.quantity)} {receipt.unit}</p>
    <p>Pouze evidence podkladu. Nemění zásobu, ocenění, původní doklad ani účetnictví. Nejde o schválenou opravu nebo dobropis. Záznam nelze přímo přepsat.</p>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {!result&&!error&&<p>Načítání…</p>}
    {row?<><p>Čeká na vypořádání · {correctionKinds[row.kind]} · {row.document} / {row.line_reference}</p>{row.quantity!==null&&<p>Vrácené množství: {exact(row.quantity)} {row.unit}</p>}{row.net_delta!==null&&<p>Doložená změna: {exact(row.net_delta)} Kč bez DPH</p>}<p>{row.reason} · {row.author} · {new Date(row.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</p></>:result&&canCorrect?<form className="crm-form" onSubmit={submit}>
      <label>Druh podkladu<select value={draft.kind} disabled={busy} onChange={e=>change("kind",e.target.value)}>{Object.entries(correctionKinds).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
      <label>Číslo podkladového dokladu<input required maxLength={100} disabled={busy} value={draft.document} onChange={e=>change("document",e.target.value)}/></label>
      <label>Položka dokladu<input required maxLength={40} disabled={busy} value={draft.line_reference} onChange={e=>change("line_reference",e.target.value)}/></label>
      {draft.kind==="physical_return"&&<label>Skutečně vráceno ({receipt.unit})<input type="number" required min={receipt.unit==="ks"?"1":".001"} max={receipt.quantity} step={receipt.unit==="ks"?"1":".001"} disabled={busy} value={draft.quantity} onChange={e=>change("quantity",e.target.value)}/></label>}
      {draft.kind==="price_only"&&<label>Doložená změna částky (Kč bez DPH, záporná nebo kladná)<input type="number" step=".01" required disabled={busy} value={draft.net_delta} onChange={e=>change("net_delta",e.target.value)}/></label>}
      <label>Důvod<input required maxLength={500} disabled={busy} value={draft.reason} onChange={e=>change("reason",e.target.value)}/></label>
      <label className="crm-inline"><input type="checkbox" required disabled={busy} checked={draft.confirm_evidence_only} onChange={e=>setDraft(d=>({...d,confirm_evidence_only:e.target.checked}))}/> Potvrzuji pouze evidenci doloženého podkladu bez opravy zásob nebo účtování.</label>
      <button disabled={busy||!draft.confirm_evidence_only}>Zapsat podklad</button>
    </form>:result?<p>Podklad zatím není evidován.</p>:null}
  </section>;
}
