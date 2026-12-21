import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Ingredient={product_id:string;name:string;unit:string;per_m3:string};
type Storage={id:string;product_id:string;code:string;name:string;balance:string|null;sequence:number};
type Options={version:number;remaining_m3:string;eligible:boolean;closed:boolean;waste_eligible:boolean;ingredients:Ingredient[];storages:Storage[]};
type Input={storage_id:string;quantity:string};
type Batch={waste_observation:{id:string;quantity_m3:string;reference:string;reason:string;author:string;created_at:string}|null;void:{id:string;reason:string;author:string;created_at:string}|null;id:string;reference:string;quantity_m3:string;author:string;created_at:string;reason:string;inputs:{movement_id:string;storage_code:string;name:string;unit:string;quantity:string}[];variances:{product_id:string;name:string;unit:string;norm:string;actual:string;difference:string}[]};
const fmt=(n:string|null,u:string)=>n===null?"Neznámé":Number(n).toLocaleString("cs-CZ",{maximumFractionDigits:6})+" "+(u==="m3"?"m³":u);
export function ProductionBatches({base,jobId,canRecord,canCorrect,canWaste,request,onChanged}:{base:string;jobId:string;canRecord:boolean;canCorrect:boolean;canWaste:boolean;request:Request;onChanged:()=>void}){
  const url=base+"jobs/"+jobId+"/";
  const [opts,setOpts]=useState<Options|null>(null);
  const [history,setHistory]=useState<{batches:Batch[];has_next:boolean}|null>(null);
  const [page,setPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [draft,setDraft]=useState<{reference:string;quantity_m3:string;reason:string;request_id:string;inputs:Record<string,Input>}|null>(null);
  const [correction,setCorrection]=useState<{batch:Batch;reason:string;confirmed:boolean;version:number}|null>(null);
  const [waste,setWaste]=useState<{batch:Batch;version:number;quantity_m3:string;reference:string;reason:string;request_id:string;confirmed:boolean}|null>(null);
  useEffect(()=>{if(!canWaste)setWaste(null);},[canWaste]);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stop=false;
    setOpts(null);setHistory(null);
    request<Options>(url+"batch-options/").then(r=>{if(!stop)setOpts(r);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Sklady nelze načíst.");});
    request<{batches:Batch[];has_next:boolean}>(url+"batches/?page="+page).then(r=>{if(!stop)setHistory(r);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Dávky nelze načíst.");});
    return()=>{stop=true;};
  },[url,page,revision]);
  function begin(){
    if(!opts)return;
    const inputs:Record<string,Input>={};
    for(const i of opts.ingredients){const candidates=opts.storages.filter(s=>s.product_id===i.product_id);inputs[i.product_id]={storage_id:candidates.length===1&&candidates[0].balance!==null?candidates[0].id:"",quantity:""};}
    setDraft({reference:"",quantity_m3:"",reason:"",request_id:crypto.randomUUID(),inputs});
    setCorrection(null);setError("");
  }
  async function save(e:FormEvent){
    e.preventDefault();if(!draft||!opts)return;
    setBusy(true);setError("");
    try{
      const inputs=Object.values(draft.inputs).map(i=>({...i,sequence:opts.storages.find(s=>s.id===i.storage_id)?.sequence??0}));
      await request(url+"batches/",{reference:draft.reference,quantity_m3:draft.quantity_m3,reason:draft.reason,request_id:draft.request_id,version:opts.version,inputs});
      setDraft(null);setPage(1);setRevision(n=>n+1);onChanged();
    }catch(e){setError(e instanceof Error?e.message:"Dávku nelze zapsat.");}
    finally{setBusy(false);}
  }
  async function correct(e:FormEvent){
    e.preventDefault();if(!correction||!correction.confirmed)return;
    setBusy(true);setError("");
    try{await request(url+"batches/"+correction.batch.id+"/void/",{version:correction.version,reason:correction.reason,confirm_not_produced:true});setCorrection(null);setPage(1);setRevision(n=>n+1);onChanged();}
    catch(e){setError(e instanceof Error?e.message:"Dávku nelze stornovat.");}
    finally{setBusy(false);}
  }
  async function observeWaste(e:FormEvent){
    e.preventDefault();if(!waste||!waste.confirmed||!canWaste)return;
    setBusy(true);setError("");
    try{await request(url+"batches/"+waste.batch.id+"/waste/",{version:waste.version,quantity_m3:waste.quantity_m3,reference:waste.reference,reason:waste.reason,request_id:waste.request_id,confirm_measured:true});setWaste(null);setPage(1);setRevision(n=>n+1);onChanged();}
    catch(e){setError(e instanceof Error?e.message:"Odpad nelze zapsat.");}
    finally{setBusy(false);}
  }
  function changeInput(pid:string,value:Partial<Input>){
    if(draft)setDraft({...draft,inputs:{...draft.inputs,[pid]:{...draft.inputs[pid],...value}},request_id:crypto.randomUUID()});
  }
  return <section className="crm-notes">
    <h4>Skutečná výroba</h4>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {opts&&<p>Zbývá vyrobit: {fmt(opts.remaining_m3,"m3")}</p>}
    {canRecord&&opts?.eligible&&!draft&&!correction&&!waste&&<button type="button" disabled={busy} onClick={begin}>+ Zapsat výrobní dávku</button>}
    {draft&&opts&&canRecord&&<form className="crm-form" onSubmit={save}>
      <label>Jedinečné číslo dávky<input required maxLength={80} value={draft.reference} disabled={busy} onChange={e=>setDraft({...draft,reference:e.target.value,request_id:crypto.randomUUID()})}/></label>
      <label>Skutečně vyrobeno (m³)<input type="number" min=".001" step=".001" max={opts.remaining_m3} required value={draft.quantity_m3} disabled={busy} onChange={e=>setDraft({...draft,quantity_m3:e.target.value,request_id:crypto.randomUUID()})}/></label>
      {opts.ingredients.map(i=><div key={i.product_id} className="crm-line"><strong>{i.name}</strong><small>Plánovací norma: {fmt(i.per_m3,i.unit)} / m³</small>
        {opts.storages.filter(s=>s.product_id===i.product_id).length===1&&draft.inputs[i.product_id].storage_id?<small>Zdroj: sklad betonárny · {opts.storages.find(s=>s.id===draft.inputs[i.product_id].storage_id)?.code}</small>:<label>Zdroj materiálu<select required disabled={busy} value={draft.inputs[i.product_id].storage_id} onChange={e=>changeInput(i.product_id,{storage_id:e.target.value})}><option value="">Vyberte skutečný zdroj</option>{opts.storages.filter(s=>s.product_id===i.product_id&&s.balance!==null).map(s=><option key={s.id} value={s.id}>{s.code} · {s.name} · {fmt(s.balance,i.unit)}</option>)}</select></label>}
        <label>Skutečně spotřebováno ({i.unit})<input type="number" required min=".001" step=".001" disabled={busy} value={draft.inputs[i.product_id].quantity} onChange={e=>changeInput(i.product_id,{quantity:e.target.value})}/></label></div>)}
      <label>Doklad / poznámka<input required maxLength={500} disabled={busy} value={draft.reason} onChange={e=>setDraft({...draft,reason:e.target.value,request_id:crypto.randomUUID()})}/></label>
      <p>Zadejte pouze změřené skutečné hodnoty. Uložení provede výdej ze skladů. Dávku nezapisujte znovu ručním výdejem. Chybně zapsanou nevyrobenou dávku lze stornovat pouze za bezpečných podmínek.</p>
      <button disabled={busy}>Zapsat dávku a výdej</button><button type="button" disabled={busy} onClick={()=>setDraft(null)}>Zpět</button>
    </form>}
    <button type="button" disabled={busy} onClick={()=>{setDraft(null);setCorrection(null);setWaste(null);setRevision(n=>n+1);}}>Obnovit dávky</button>
    {history?.batches.map(b=><details key={b.id}><summary>{b.reference} · {fmt(b.quantity_m3,"m3")} · {b.author}{b.void?" · Stornováno":""}</summary>{b.void&&<p role="status">Storno: {b.void.author} · {new Date(b.void.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {b.void.reason}</p>}<p>{new Date(b.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {b.reason}</p><div className="inventory-table"><table><thead><tr><th>Materiál</th><th>Norma pro dávku</th><th>Skutečnost</th><th>Odchylka</th></tr></thead><tbody>{b.variances.map(v=><tr key={v.product_id}><td>{v.name}</td><td>{fmt(v.norm,v.unit)}</td><td>{fmt(v.actual,v.unit)}</td><td>{Number(v.difference)>0?"+":""}{fmt(v.difference,v.unit)}</td></tr>)}</tbody></table></div><h5>Skladové výdeje</h5>{b.inputs.map(i=><div key={i.movement_id}>{i.storage_code} · {i.name} · {fmt(i.quantity,i.unit)}</div>)}{b.waste_observation&&<p role="status">Změřený odpad: {fmt(b.waste_observation.quantity_m3,"m3")} · {b.waste_observation.reference} · {b.waste_observation.author} · {new Date(b.waste_observation.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {b.waste_observation.reason}. Bez skladového či účetního pohybu.</p>}{canWaste&&opts?.waste_eligible&&!b.void&&!b.waste_observation&&!draft&&!correction&&!waste&&<button type="button" disabled={busy} onClick={()=>{setWaste({batch:b,version:opts.version,quantity_m3:"",reference:"",reason:"",request_id:crypto.randomUUID(),confirmed:false});setError("");}}>Zapsat změřený odpad betonu</button>}{canCorrect&&!b.void&&!b.waste_observation&&opts&&!opts.closed&&!draft&&!correction&&!waste&&page===1&&history?.batches.find(x=>!x.void)?.id===b.id&&<button type="button" disabled={busy} onClick={()=>{setCorrection({batch:b,reason:"",confirmed:false,version:opts.version});setError("");}}>Storno chybného záznamu</button>}</details>)}
    {correction&&canCorrect&&<form className="crm-form" onSubmit={correct}><h4>Storno dávky {correction.batch.reference}</h4><p>Všechny výdeje se vrátí do evidence, objem výroby se sníží a obnoví se rezervace. Jen pro dávku, která ve skutečnosti nevznikla. Skutečný odpad takto neopravujte.</p><label>Důvod<input required maxLength={500} disabled={busy} value={correction.reason} onChange={e=>setCorrection({...correction,reason:e.target.value})}/></label><label className="crm-inline"><input type="checkbox" required disabled={busy} checked={correction.confirmed} onChange={e=>setCorrection({...correction,confirmed:e.target.checked})}/> Potvrzuji, že dávka nebyla vyrobena a materiál nebyl spotřebován.</label><button disabled={busy||!correction.confirmed}>Potvrdit storno</button><button type="button" disabled={busy} onClick={()=>setCorrection(null)}>Zpět</button></form>}
    {waste&&canWaste&&<form className="crm-form" onSubmit={observeWaste}><h4>Změřený odpad · {waste.batch.reference}</h4><p>Evidence pouze skutečně změřeného odpadu již vyrobeného betonu. Výroba, sklad a náklady se nemění. Potvrzení objednávky vyžaduje samostatné vypořádání.</p><label>Objem odpadu (m³)<input type="number" min=".001" step=".001" max={waste.batch.quantity_m3} required disabled={busy} value={waste.quantity_m3} onChange={e=>setWaste({...waste,quantity_m3:e.target.value,request_id:crypto.randomUUID()})}/></label><label>Doklad měření<input required maxLength={80} disabled={busy} value={waste.reference} onChange={e=>setWaste({...waste,reference:e.target.value,request_id:crypto.randomUUID()})}/></label><label>Důvod<input required maxLength={500} disabled={busy} value={waste.reason} onChange={e=>setWaste({...waste,reason:e.target.value,request_id:crypto.randomUUID()})}/></label><label className="crm-inline"><input type="checkbox" required disabled={busy} checked={waste.confirmed} onChange={e=>setWaste({...waste,confirmed:e.target.checked})}/> Potvrzuji skutečné měření, nikoli odhad.</label><button disabled={busy||!waste.confirmed}>Zapsat evidenci odpadu</button><button type="button" disabled={busy} onClick={()=>setWaste(null)}>Zpět</button></form>}
    {history&&!history.batches.length&&<p>Žádné výrobní dávky.</p>}
    <div className="crm-pages"><button disabled={busy||!!draft||!!correction||!!waste||page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button disabled={busy||!!draft||!!correction||!!waste||!history?.has_next} onClick={()=>setPage(n=>n+1)}>Další</button></div>
  </section>;
}
