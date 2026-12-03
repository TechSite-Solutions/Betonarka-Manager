import {useEffect,useState,type FormEvent} from "react";
type Terms={version:number;discount_kind:string;discount_value:string;payment_days:number|null;credit_limit:string|null;rating:number|null;tier:string;priority:boolean;author?:string;reason?:string;created_at?:string};
type Page={current:Terms;history:Terms[];page:number;has_next:boolean};
type Request=<T>(url:string,data?:object)=>Promise<T>;
const tiers:Record<string,string>={new:"Nový zákazník",standard:"Standard",silver:"Silver",gold:"Gold",vip:"VIP Partner"};
function discount(t:Terms){return t.discount_kind==="none"?"Bez slevy":t.discount_value+(t.discount_kind==="percent"?" %":" Kč");}
function Summary({t}:{t:Terms}){return <dl><div><dt>Úroveň zákazníka</dt><dd>{tiers[t.tier]}</dd></div><div><dt>Ruční hodnocení</dt><dd>{t.rating===null?"Nehodnoceno":t.rating+" / 5"}</dd></div><div><dt>Přednostní zpracování</dt><dd>{t.priority?"Ano":"Ne"}</dd></div><div><dt>Výchozí sleva bez DPH</dt><dd>{discount(t)}</dd></div><div><dt>Splatnost</dt><dd>{t.payment_days===null?"Nenastavena":t.payment_days+" dní"}</dd></div><div><dt>Kreditní limit</dt><dd>{t.credit_limit===null?"Nenastaven":t.credit_limit+" Kč"}</dd></div></dl>;}
export function CommercialTerms({url,canWrite,active,request}:{url:string;canWrite:boolean;active:boolean;request:Request}){
  const [result,setResult]=useState<Page|null>(null);
  const [draft,setDraft]=useState<Terms|null>(null);
  const [page,setPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [reason,setReason]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let cancelled=false;
    request<Page>(url+"?page="+page).then(v=>{if(!cancelled)setResult(v);}).catch(e=>{if(!cancelled){setResult(null);setDraft(null);setError(e instanceof Error?e.message:"Podmínky nelze načíst.");}});
    return()=>{cancelled=true;};
  },[url,page,revision]);
  async function save(e:FormEvent){
    e.preventDefault();if(!draft)return;setBusy(true);setError("");
    try{await request(url,{...draft,reason});setDraft(null);setReason("");setPage(1);setRevision(n=>n+1);}
    catch(e){setError(e instanceof Error?e.message:"Podmínky nelze uložit.");}
    finally{setBusy(false);}
  }
  return <section className="crm-notes">
    <header className="crm-header"><h4>Obchodní podmínky a věrnost</h4>{canWrite&&active&&result&&!draft&&<button onClick={()=>{setDraft({...result.current});setReason("");setError("");}}>Upravit podmínky</button>}</header>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {draft&&canWrite&&active?<form className="crm-form" onSubmit={save}>
      <label>Typ výchozí slevy<select value={draft.discount_kind} onChange={e=>setDraft({...draft,discount_kind:e.target.value,discount_value:"0.00"})}><option value="none">Bez slevy</option><option value="percent">Procenta (%)</option><option value="fixed">Pevná částka (Kč / objednávka)</option></select></label>
      {draft.discount_kind!=="none"&&<label>Výše slevy<input required type="number" step="0.01" min="0" max={draft.discount_kind==="percent"?100:9999999999.99} value={draft.discount_value} onChange={e=>setDraft({...draft,discount_value:e.target.value})}/></label>}
      <label> Splatnost (dní)<input type="number" min="0" max="365" step="1" value={draft.payment_days??""} onChange={e=>setDraft({...draft,payment_days:e.target.value===""?null:Number(e.target.value)})}/></label>
      <label>Kreditní limit (Kč)<input type="number" min="0" max="9999999999.99" step="0.01" value={draft.credit_limit??""} onChange={e=>setDraft({...draft,credit_limit:e.target.value===""?null:e.target.value})}/></label>
      <label>Ruční hodnocení<select value={draft.rating??""} onChange={e=>setDraft({...draft,rating:e.target.value===""?null:Number(e.target.value)})}><option value="">Nehodnoceno</option>{[1,2,3,4,5].map(n=><option key={n} value={n}>{n} / 5</option>)}</select></label>
      <label>Úroveň zákazníka<select value={draft.tier} onChange={e=>setDraft({...draft,tier:e.target.value})}>{Object.entries(tiers).map(([key,value])=><option key={key} value={key}>{value}</option>)}</select></label>
      <label className="crm-inline"><input type="checkbox" checked={draft.priority} onChange={e=>setDraft({...draft,priority:e.target.checked})}/> Přednostní zpracování při volné kapacitě</label>
      <label>Důvod změny<input required maxLength={500} value={reason} onChange={e=>setReason(e.target.value)}/></label>
      <div><button disabled={busy}>Uložit novou verzi</button> <button type="button" disabled={busy} onClick={()=>setDraft(null)}>Zrušit</button></div>
    </form>:result&&<Summary t={result.current}/>}
    <small>Podmínky jsou nastavení pro budoucí objednávky. Zatím se automaticky neuplatňují a nezaručují volnou kapacitu ani úvěr.</small>
    {result&&<><h4>Historie podmínek</h4>{result.history.length===0&&<p>Zatím bez změn.</p>}{result.history.map(t=><details key={t.version}><summary>Verze {t.version} · {t.author} · {new Date(t.created_at??"").toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</summary><Summary t={t}/><p>Důvod: {t.reason}</p></details>)}<div className="crm-pages"><button disabled={page<=1||busy} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button disabled={!result.has_next||busy} onClick={()=>setPage(n=>n+1)}>Další</button></div></>}
  </section>;
}
