import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Material={product_id:string;name:string;sku:string;unit:string;quantity:string|null;value:string|null;average:string|null;sequence:number;method:string;complete:boolean;valued_at:string|null};
type Page={materials:Material[];has_next:boolean};
const fmt=(n:string|null,max=2)=>n===null?"Neznámé":Number(n).toLocaleString("cs-CZ",{maximumFractionDigits:max});
export function InventoryValuation({base,permissions,request}:{base:string;permissions:string[];request:Request}){
  const manage=permissions.includes("inventory.valuation.manage");
  const [data,setData]=useState<Page|null>(null);
  const [q,setQ]=useState("");
  const [page,setPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [draft,setDraft]=useState<{material:Material;value:string;reason:string}|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  useEffect(()=>{
    let stop=false;setData(null);
    request<Page>(base+"valuation/?"+new URLSearchParams({q,page:String(page)})).then(v=>{if(!stop)setData(v);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Ocenění nelze načíst.");});
    return()=>{stop=true;};
  },[base,q,page,revision]);
  async function save(e:FormEvent){
    e.preventDefault();if(!draft)return;setBusy(true);setError("");setNotice("");
    try{await request(base+"valuation/"+draft.material.product_id+"/checkpoint/",{sequence:draft.material.sequence,quantity:draft.material.quantity,value:draft.value,reason:draft.reason});setDraft(null);setRevision(n=>n+1);setNotice("Doložená hodnota byla zaznamenána.");}
    catch(e){setError(e instanceof Error?e.message:"Ocenění nelze uložit.");}finally{setBusy(false);}
  }
  return <section className="crm-notes inventory"><header className="crm-header"><div><h3>Ocenění zásob</h3><p>Průběžný vážený průměr za materiál v rámci jedné betonárny. Interní evidence v Kč bez DPH, nikoli oficiální účetnictví.</p></div><button disabled={busy} onClick={()=>{setDraft(null);setRevision(n=>n+1);}}>Obnovit</button></header>
    {error&&<p role="alert" className="crm-error">{error}</p>}{notice&&<p role="status">{notice}</p>}
    <label>Vyhledat materiál<input disabled={busy} value={q} onChange={e=>{setDraft(null);setQ(e.target.value);setPage(1);}}/></label>
    <div className="inventory-table"><table><thead><tr><th>Materiál</th><th>Zásoba</th><th>Hodnota Kč</th><th>Průměr Kč / MJ</th><th>Stav</th></tr></thead><tbody>{data?.materials.map(m=><tr key={m.product_id}><td>{m.name}<small>{m.sku}</small></td><td>{fmt(m.quantity,3)} {m.unit}</td><td>{fmt(m.value)}</td><td>{fmt(m.average,4)}</td><td>{m.complete?"Oceněno":"Neúplné ocenění"}{manage&&!m.complete&&m.quantity!==null&&Number(m.quantity)>0&&<button type="button" disabled={busy} onClick={()=>setDraft({material:m,value:"",reason:""})}>Doložit hodnotu</button>}</td></tr>)}</tbody></table></div>
    <div className="crm-pages"><button disabled={busy||page<=1} onClick={()=>{setDraft(null);setPage(n=>n-1);}}>Předchozí</button><span>{page}</span><button disabled={busy||!data?.has_next} onClick={()=>{setDraft(null);setPage(n=>n+1);}}>Další</button></div>
    {draft&&manage&&<form className="crm-form" onSubmit={save}><h4>{draft.material.name}: {fmt(draft.material.quantity,3)} {draft.material.unit}</h4><label>Doložená celková hodnota aktuální zásoby (Kč bez DPH)<input type="number" min="0" step=".01" required disabled={busy} value={draft.value} onChange={e=>setDraft({...draft,value:e.target.value})}/></label><label>Doklad / důvod ocenění<input required maxLength={500} disabled={busy} value={draft.reason} onChange={e=>setDraft({...draft,reason:e.target.value})}/></label><p>Nezadávejte odhad poslední nákupní ceny místo skutečné doložené hodnoty. Záznam nezmění množství a nedoplní zpětně náklady starých výdejů.</p><button disabled={busy}>Potvrdit doloženou hodnotu</button><button type="button" disabled={busy} onClick={()=>setDraft(null)}>Zpět</button></form>}
    <small>Neoceněný příjem, navýšení inventury nebo samostatné storno může zneplatnit ocenění. Neznámá hodnota není nula. Při nulové známé zásobě je hodnota nula.</small>
  </section>;
}
