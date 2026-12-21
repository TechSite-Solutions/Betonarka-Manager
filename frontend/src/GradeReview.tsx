import {useEffect,useState} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Grade={product_id:string;sku:string;name:string;ordered_m3:string;allocated_m3:string|null;delivered_m3:string|null;remaining_m3:string|null};
export type GradeResult={order_id:string;order_version:number;classification_complete:boolean;grade_allocation_supported:boolean;grades:Grade[];unattributed:{trip_count:number;booked_m3:string;reserved_m3:string;loaded_m3:string;in_transit_m3:string;delivered_m3:string}};
const fmt=(v:string|null)=>v===null?"Neznámé":Number(v).toLocaleString("cs-CZ",{maximumFractionDigits:3})+" m³";
export function GradeReview({url,orderId,revision,request,onResult}:{url:string;orderId:string;revision:number;request:Request;onResult:(data:GradeResult,revision:number)=>void}){
  const [result,setResult]=useState<{data:GradeResult;revision:number}|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    let active=true;setResult(null);setError("");
    request<GradeResult>(url+"?"+new URLSearchParams({order:orderId})).then(data=>{if(active){setResult({data,revision});onResult(data,revision);}}).catch(e=>{if(active)setError(e instanceof Error?e.message:"Přehled druhů betonu nelze načíst.");});
    return()=>{active=false;};
  },[url,orderId,revision]);
  const current=result?.data.order_id===orderId&&result.revision===revision?result.data:null;
  return <section className="crm-notes">
    <h4>Objednané druhy betonu</h4>
    <p>Objemy pocházejí z uložené kalkulace objednávky. Přiřazení označuje plánovaný druh. Záznam dodání není důkazem skutečného druhu betonu; staré nepřiřazené jízdy zůstávají neznámé.</p>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {!current&&!error&&<p>Načítání přehledu…</p>}
    {current&&<>
      {!current.classification_complete&&<p role="alert">Kalkulace nemá úplné zařazení betonových položek.</p>}
      {!current.grades.length&&<p>Žádné jednoznačně zařazené položky betonu v m³.</p>}
      <div style={{overflowX:"auto"}}><table style={{width:"100%"}}><thead><tr><th>Druh betonu</th><th>Objednáno</th><th>Přiřazeno (plán)</th><th>Dodáno na přiřazených jízdách</th><th>Zbývá rozdělit</th></tr></thead><tbody>
      {current.grades.map(g=><tr key={g.product_id}><th scope="row">{g.sku} · {g.name}</th><td>{fmt(g.ordered_m3)}</td><td>{fmt(g.allocated_m3)}</td><td>{fmt(g.delivered_m3)}</td><td>{fmt(g.remaining_m3)}</td></tr>)}
      </tbody></table></div>
      <p>Jízdy bez přiřazeného druhu: {current.unattributed.trip_count} · Rozděleno celkem: {fmt(current.unattributed.booked_m3)} · Dodáno celkem: {fmt(current.unattributed.delivered_m3)}.</p>
    </>}
  </section>;
}
