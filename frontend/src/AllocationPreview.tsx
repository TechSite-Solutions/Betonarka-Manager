import {useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Result={from:string;until_exclusive:string;amount:string;planned_m3:string;allocated:string;unallocated:string;order_count:number;excluded_nonconcrete_orders:number;rows:{order_id:string;customer_name:string;planned_m3:string;amount:string}[]};
const exact=(s:string)=>s.replace(".",",");
export function AllocationPreview({base,day,request}:{base:string;day:string;request:Request}){
  const [start,setStart]=useState(day);
  const [days,setDays]=useState("7");
  const [amount,setAmount]=useState("");
  const [confirmed,setConfirmed]=useState(false);
  const [busy,setBusy]=useState(false);
  const [result,setResult]=useState<Result|null>(null);
  const [error,setError]=useState("");
  const reset=()=>{setResult(null);setConfirmed(false);setError("");};
  async function submit(e:FormEvent){
    e.preventDefault();if(!confirmed||busy)return;
    setBusy(true);setResult(null);setError("");
    try{setResult(await request<Result>(base+"allocation-preview/",{from:start,days:Number(days),amount,confirm_preview_only:true}));}
    catch(e){setError(e instanceof Error?e.message:"Modelové rozdělení nelze vypočítat.");}
    finally{setBusy(false);}
  }
  return <section className="crm-notes inventory"><h3>Modelové rozdělení společných nákladů</h3>
    <p>Pouze hypotetický scénář podle plánovaných m³ interně naplánovaných objednávek v termínu betonárny. Zahrnuje i již vyrobené nebo dodané objednávky v tomto plánu. Nejde o skutečnou spotřebu, schválenou metodiku ani účetní zápis. Částka se nikam neukládá.</p>
    <form className="crm-form" onSubmit={submit}>
      <label>Od data<input type="date" required min="1900-01-01" max="2199-12-31" disabled={busy} value={start} onChange={e=>{setStart(e.target.value);reset();}}/></label>
      <label>Počet dní<input type="number" required min="1" max="31" step="1" disabled={busy} value={days} onChange={e=>{setDays(e.target.value);reset();}}/></label>
      <label>Modelová částka bez DPH (Kč)<input type="number" required min=".01" step=".01" disabled={busy} value={amount} onChange={e=>{setAmount(e.target.value);reset();}}/></label>
      <label className="crm-inline"><input type="checkbox" required disabled={busy} checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/> Potvrzuji pouze modelový výpočet bez uložení.</label>
      <button disabled={busy||!confirmed}>Vypočítat scénář</button>
    </form>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {result&&<><p>Období: {result.from} až {result.until_exclusive} (bez koncového dne) · {result.order_count} betonových objednávek.</p>
    <div className="inventory-metrics">{[["Plánovaný beton",exact(result.planned_m3)+" m³"],["Rozděleno",exact(result.allocated)+" Kč"],["Nerozděleno",exact(result.unallocated)+" Kč"]].map(([label,value])=><div key={label}><small>{label}</small><strong>{value}</strong></div>)}</div>
    {!result.rows.length&&<p>Žádný vhodný plánovaný objem. Částka zůstává nerozdělena.</p>}
    {result.excluded_nonconcrete_orders>0&&<p>Objednávky bez betonových položek: {result.excluded_nonconcrete_orders}</p>}
    <div className="inventory-table"><table><thead><tr><th>Objednávka</th><th>Plán m³</th><th>Modelový podíl Kč</th></tr></thead><tbody>{result.rows.map(row=><tr key={row.order_id}><td>{row.customer_name}<small>{row.order_id}</small></td><td>{exact(row.planned_m3)}</td><td>{exact(row.amount)}</td></tr>)}</tbody></table></div>
    <p>Zaokrouhlení na haléře metodou největších zbytků; shodné zbytky podle ID objednávky. Výsledek se nepřenáší do skutečných nákladů ani marže.</p></>}
  </section>;
}
