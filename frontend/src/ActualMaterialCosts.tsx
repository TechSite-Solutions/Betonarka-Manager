import {useEffect,useState} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Material={product_id:string;name:string;unit:string;norm_quantity:string;actual_quantity:string;quantity_difference:string;known_cost:string;actual_cost:string|null;norm_at_actual_price:string|null;consumption_variance:string|null;unknown_issues:number};
type Batch={id:string;reference:string;product_name:string;recipe_version:number;recorded_at:string;quantity_m3:string;known_cost:string;actual_cost:string|null;cost_per_m3:string|null;norm_at_actual_price:string|null;consumption_variance:string|null;unknown_issues:number;materials:Material[]};
type Product={product_id:string;name:string;planned_m3:string;produced_m3:string;known_cost:string;actual_cost:string|null;cost_per_m3:string|null;unknown_issues:number};
type Report={customer_name:string;planned_m3:string;produced_m3:string;production_complete:boolean;valuation_complete:boolean;unclassified_lines:number;unknown_issues:number;known_cost:string;actual_cost:string|null;cost_per_m3:string|null;products:Product[];batches:Batch[]};
const fmt=(n:string|null,places=2)=>n===null?"Neznámé":Number(n).toLocaleString("cs-CZ",{maximumFractionDigits:places});
const money=(n:string|null)=>n===null?"Neznámé":fmt(n)+" Kč";
export function ActualMaterialCosts({base,orderId,revision,request}:{base:string;orderId:string;revision:number;request:Request}){
  const [report,setReport]=useState<Report|null>(null);
  const [refresh,setRefresh]=useState(0);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stop=false;setReport(null);setError("");
    request<Report>(base+"orders/"+orderId+"/actual-costs/").then(r=>{if(!stop)setReport(r);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Náklady nelze načíst.");});
    return()=>{stop=true;};
  },[base,orderId,revision,refresh]);
  return <section className="crm-notes inventory">
    <header className="crm-header"><div><h3>Skutečné materiálové náklady zakázky</h3><p>Historická hodnota výdejů z ocenění zásob, nikoli dnešní nákupní ceny.</p></div><button type="button" onClick={()=>setRefresh(n=>n+1)}>Obnovit</button></header>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {report&&<><h4>{report.customer_name}</h4>
      {!report.production_complete&&<p role="status">Výroba objednávky není kompletně evidována. Náklady se týkají jen zaznamenaných dávek.</p>}
      {report.unclassified_lines>0&&<p role="alert">Starší nezařazené položky v m³: {report.unclassified_lines}</p>}
      {!report.valuation_complete&&<p role="alert" className="crm-error">{report.batches.length?"Některé výdeje nemají historickou hodnotu. Neznámých výdejů: "+report.unknown_issues:"Zatím není zaznamenána výroba."} Úplné náklady nelze určit.</p>}
      <div className="inventory-metrics">{([["Plán",fmt(report.planned_m3,3)+" m³"],["Vyrobeno",fmt(report.produced_m3,3)+" m³"],["Známá část materiálu",money(report.known_cost)],["Materiál celkem za evidované dávky",money(report.actual_cost)],["Materiál na vyrobený m³",money(report.cost_per_m3)]] as [string,string][]).map(([k,v])=><div key={k}><small>{k}</small><strong>{v}</strong></div>)}</div>
      <h4>Podle druhu betonu</h4>
      <div className="inventory-table"><table><thead><tr><th>Beton</th><th>Plán m³</th><th>Výroba m³</th><th>Známé Kč</th><th>Celkem Kč</th><th>Kč / m³</th></tr></thead><tbody>{report.products.map(p=><tr key={p.product_id}><td>{p.name}</td><td>{fmt(p.planned_m3,3)}</td><td>{fmt(p.produced_m3,3)}</td><td>{fmt(p.known_cost)}</td><td>{fmt(p.actual_cost)}</td><td>{fmt(p.cost_per_m3)}</td></tr>)}</tbody></table></div>
      <h4>Výrobní dávky</h4>
      {report.batches.map(b=><details key={b.id}><summary>{b.reference} · {b.product_name} · {fmt(b.quantity_m3,3)} m³ · {money(b.actual_cost)}</summary>
        <p>Receptura v{b.recipe_version} · {new Date(b.recorded_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {money(b.cost_per_m3)} / m³</p>
        <div className="inventory-table"><table><thead><tr><th>Materiál</th><th>Norma</th><th>Skutečnost</th><th>Odchylka množství</th><th>Skutečné Kč</th><th>Odchylka Kč při skutečné ceně</th></tr></thead><tbody>{b.materials.map(m=><tr key={m.product_id}><td>{m.name}<small>{m.unit}</small></td><td>{fmt(m.norm_quantity,6)}</td><td>{fmt(m.actual_quantity,3)}</td><td>{fmt(m.quantity_difference,6)}</td><td>{fmt(m.actual_cost)}{m.unknown_issues>0&&<small>Známá část: {money(m.known_cost)}</small>}</td><td>{fmt(m.consumption_variance)}</td></tr>)}</tbody></table></div>
        <p>Norma oceněná skutečnou průměrnou jednotkovou cenou výdeje: {money(b.norm_at_actual_price)} · Odchylka spotřeby: {money(b.consumption_variance)}</p>
      </details>)}
      <small>Odchylka v Kč izoluje rozdíl množství při stejné skutečné jednotkové ceně; nejde o srovnání s historickou plánovou cenou. Nezahrnuje práci, energii, dopravu, odpisy, režii ani tržby. Nejde o účetní zisk.</small>
    </>}
  </section>;
}
