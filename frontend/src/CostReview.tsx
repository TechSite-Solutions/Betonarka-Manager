import {useEffect,useState} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Review={order_id:string;planned_m3:string;produced_m3:string;production_complete:boolean;unclassified_lines:number;
  material:{known_amount:string|null;recorded_batches_amount:string|null;valuation_complete:boolean;issue_count:number;known_issues:number;unknown_issues:number};
  direct:{known_amount:string|null;categories:{category:string;known_amount:string|null;count:number}[];missing_categories:string[];coverage_verified:boolean};
  complete:boolean;nonoverlap_verified:boolean;combined_cost:string|null;full_cost:string|null;cost_per_m3:string|null;margin:string|null;blockers:string[]};
const categories:Record<string,string>={energy:"Energie",labor:"Přímá práce",fuel:"Palivo",external_transport:"Externí doprava",direct_service:"Přímá služba"};
const blockers:Record<string,string>={direct_coverage_unverified:"Úplnost přímých nákladů nebyla ověřena.",nonoverlap_unverified:"Nepřekrývání nákladů nebylo nezávisle ověřeno.",shared_costs_unallocated:"Společné náklady, odpisy a režie nejsou rozděleny.",reconciliation_pending:"Vypořádání a opravy nejsou uzavřeny.",production_incomplete:"Výroba není kompletně evidována podle plánu.",material_valuation_incomplete:"Chybí historické ocenění výdejů nebo výroba.",direct_categories_missing:"Některé kategorie nemají doložený záznam."};
const exact=(n:string|null)=>n===null?"Neznámé":n.replace(".",",");
const money=(n:string|null)=>n===null?"Neznámé":exact(n)+" Kč";
export function CostReview({base,orderId,revision,request}:{base:string;orderId:string;revision:number;request:Request}){
  const [data,setData]=useState<Review|null>(null);
  const [refresh,setRefresh]=useState(0);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stop=false;setData(null);setError("");
    request<Review>(base+"orders/"+orderId+"/cost-review/").then(r=>{if(!stop)setData(r);}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Přehled nelze načíst.");});
    return()=>{stop=true;};
  },[base,orderId,revision,refresh]);
  const current=data?.order_id===orderId?data:null;
  return <section className="crm-notes inventory"><h3>Souhrnná kontrola nákladů zakázky</h3>
    <p>Jeden serverový snímek evidence. Částky níže jsou samostatné doložené složky, nikoli součet skutečných nákladů nebo účetní zisk.</p>
    <button type="button" onClick={()=>{setData(null);setRefresh(n=>n+1);}}>Obnovit souhrn</button>
    {error&&<p role="alert" className="crm-error">{error}</p>}{!current&&!error&&<p>Načítání…</p>}
    {current&&<><p>Objednávka: {current.order_id} · plán {exact(current.planned_m3)} m³ · vyrobeno {exact(current.produced_m3)} m³</p>
      <div className="inventory-metrics">{[["Známá část materiálu",money(current.material.known_amount)],["Doložené přímé nemateriálové náklady",money(current.direct.known_amount)],["Úplná cena nákladů","Neznámá"]].map(([label,value])=><div key={label}><small>{label}</small><strong>{value}</strong></div>)}</div>
      <p>Oceněné výdeje: {current.material.known_issues} / {current.material.issue_count} · neoceněné: {current.material.unknown_issues}. Materiál za všechny evidované dávky: {money(current.material.recorded_batches_amount)}.</p>
      <h4>Přímé náklady podle kategorií</h4>
      <div className="inventory-table"><table><thead><tr><th>Kategorie</th><th>Doložená částka</th><th>Záznamy</th></tr></thead><tbody>{current.direct.categories.map(c=><tr key={c.category}><td>{categories[c.category]??c.category}</td><td>{money(c.known_amount)}</td><td>{c.count}</td></tr>)}</tbody></table></div>
      <h4>Co ještě brání úplné kalkulaci</h4><ul>{current.blockers.map(b=><li key={b}>{blockers[b]??"Nevyřešená podmínka."}</li>)}</ul>
      <p role="status">Součet složek, úplné náklady na m³ a marže nejsou k dispozici. Ani vyplnění všech kategorií neprokazuje úplnost nebo nepřekrývání.</p>
    </>}
  </section>;
}
