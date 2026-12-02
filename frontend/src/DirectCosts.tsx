import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Entry={id:string;category:string;source:string;document:string;line_reference:string;amount:string;reason:string;author:string;created_at:string};
type Report={order_id:string;order_version:number;order_status:string;known_subtotal:string|null;categories:{category:string;known_amount:string|null;count:number}[];entries:Entry[];page:number;has_next:boolean};
const categories:Record<string,string>={energy:"Energie",labor:"Přímá práce",fuel:"Palivo",external_transport:"Externí doprava",direct_service:"Přímá služba"};
const money=(n:string|null)=>n===null?"Neznámé":n.replace(".",",")+" Kč";
const fresh=()=>({category:"energy",source:"",document:"",line_reference:"1",amount:"",reason:"",request_id:crypto.randomUUID(),confirm_direct_nonoverlap:false});
export function DirectCosts({base,orderId,revision,canRecord,request,onChanged}:{base:string;orderId:string;revision:number;canRecord:boolean;request:Request;onChanged:()=>void}){
  const [report,setReport]=useState<Report|null>(null);
  const [page,setPage]=useState(1);
  const [refresh,setRefresh]=useState(0);
  const [draft,setDraft]=useState(fresh);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const url=base+"orders/"+orderId+"/direct-costs/";
  useEffect(()=>{
    let stop=false;setReport(null);setError("");
    request<Report>(url+"?page="+page).then(r=>{if(!stop)setReport(r);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Náklady nelze načíst.");});
    return()=>{stop=true;};
  },[url,page,revision,refresh]);
  useEffect(()=>{if(!canRecord)setDraft(fresh());},[canRecord]);
  function change(key:"category"|"source"|"document"|"line_reference"|"amount"|"reason",value:string){setDraft(d=>({...d,[key]:value,request_id:crypto.randomUUID(),confirm_direct_nonoverlap:false}));}
  async function submit(e:FormEvent){
    e.preventDefault();if(!canRecord||busy||!report||report.order_status!=="planned"||!draft.confirm_direct_nonoverlap)return;
    setBusy(true);setError("");
    try{await request<Entry>(url,{...draft,order_version:report.order_version});setDraft(fresh());setReport(null);setPage(1);setRefresh(n=>n+1);onChanged();}
    catch(e){setError(e instanceof Error?e.message:"Náklad nelze uložit.");}finally{setBusy(false);}
  }
  const current=report?.order_id===orderId&&report.page===page?report:null;
  return <section className="crm-notes inventory"><h3>Doložené přímé nemateriálové náklady</h3>
    <p>Jen náklady přiřazené celé konkrétní zakázce, bez DPH. Nejde o úplnou kalkulaci, účetní zápis, rozdělení režie ani zisk. Chybějící údaje nejsou nula. Stejnou položku nevykazujte jako materiál nebo v jiném nákladu.</p>
    <p>Objednávka: {orderId}</p><button type="button" disabled={busy} onClick={()=>{setReport(null);setRefresh(n=>n+1);}}>Obnovit</button>
    {error&&<p role="alert" className="crm-error">{error}</p>}{!current&&!error&&<p>Načítání…</p>}
    {current&&<><p>Známý dílčí součet: <strong>{money(current.known_subtotal)}</strong> · Neúplné náklady</p>
    {current.categories.map(c=><p key={c.category}>{categories[c.category]}: {money(c.known_amount)} · {c.count} položek</p>)}
    {current.entries.map(r=><details key={r.id}><summary>{categories[r.category]} · {money(r.amount)} · {r.source} / {r.document} / {r.line_reference}</summary><p>{r.reason} · {r.author} · {new Date(r.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</p></details>)}
    <div className="crm-pages"><button type="button" disabled={busy||page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button type="button" disabled={busy||!current.has_next} onClick={()=>setPage(n=>n+1)}>Další</button></div>
    {canRecord&&current.order_status==="planned"&&<form className="crm-form" onSubmit={submit}><h4>Zapsat doložený přímý náklad</h4>
      <label>Kategorie<select disabled={busy} value={draft.category} onChange={e=>change("category",e.target.value)}>{Object.entries(categories).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
      <label>Zdroj dokladu<input required maxLength={80} disabled={busy} value={draft.source} onChange={e=>change("source",e.target.value)}/></label>
      <label>Doklad<input required maxLength={100} disabled={busy} value={draft.document} onChange={e=>change("document",e.target.value)}/></label>
      <label>Položka dokladu<input required maxLength={40} disabled={busy} value={draft.line_reference} onChange={e=>change("line_reference",e.target.value)}/></label>
      <label>Částka bez DPH (Kč)<input required type="number" min=".01" step=".01" disabled={busy} value={draft.amount} onChange={e=>change("amount",e.target.value)}/></label>
      <label>Důvod a přiřazení zakázce<input required maxLength={500} disabled={busy} value={draft.reason} onChange={e=>change("reason",e.target.value)}/></label>
      <label className="crm-inline"><input type="checkbox" required disabled={busy} checked={draft.confirm_direct_nonoverlap} onChange={e=>setDraft(d=>({...d,confirm_direct_nonoverlap:e.target.checked}))}/> Potvrzuji doložený náklad pouze této zakázky, nezahrnutý v jiném nákladu.</label>
      <button disabled={busy||!draft.confirm_direct_nonoverlap}>Zapsat náklad</button><button type="button" disabled={busy} onClick={()=>setDraft(fresh())}>Vymazat formulář</button>
    </form>}</>}
  </section>;
}
