import {useEffect,useState} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Entry={id:string;order_id:string;stage:string;planned_start:string;planned_end:string;departed_at:string|null;returned_at:string|null;planned_overlap:boolean;observed_overlap:boolean;open_now:boolean;planned_end_passed:boolean};
type Resource={id:string;name:string;code:string;kind:string;active:boolean;capacity_m3:string|null;boom_m:string|null;trips:Entry[]};
type Result={plant_id:string;day:string;timezone:string;from:string;until_exclusive:string;as_of:string;resources:Resource[];trip_count:number};
const kinds:Record<string,string>={mixer:"Autodomíchávač",driver:"Řidič",pump:"Čerpadlo"};
const stages:Record<string,string>={reserved:"Rezervováno",dispatched:"Na cestě",delivered:"Dodáno – čeká na návrat",returned:"Ukončeno"};
const localDay=(zone:string)=>{const p=new Intl.DateTimeFormat("en-CA",{timeZone:zone,year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(new Date());return ["year","month","day"].map(k=>p.find(x=>x.type===k)?.value).join("-");};
export function ResourceSchedule({url,request,revision,zone}:{url:string;request:Request;revision:number;zone:string}){
  const [day,setDay]=useState(()=>localDay(zone));
  const [refresh,setRefresh]=useState(0);
  const [result,setResult]=useState<{data:Result;revision:number;refresh:number}|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    let active=true;setResult(null);setError("");
    if(day)request<Result>(url+"?"+new URLSearchParams({day})).then(data=>{if(active)setResult({data,revision,refresh});}).catch(e=>{if(active)setError(e instanceof Error?e.message:"Rozpis nelze načíst.");});
    return()=>{active=false;};
  },[url,day,revision,refresh]);
  const current=result?.data.day===day&&result.revision===revision&&result.refresh===refresh?result.data:null;
  const time=(v:string|null)=>v?new Date(v).toLocaleString("cs-CZ",{timeZone:zone,dateStyle:"short",timeStyle:"short"})+" ("+v.slice(-6)+")":"Nezaznamenáno";
  return <section className="crm-notes">
    <h3>Denní rozpis techniky a řidičů</h3>
    <p>Plánované rezervace a zaznamenané skutečné jízdy jsou oddělené. Nejde o potvrzení dostupnosti, směn, údržby ani předpověď návratu. Jízdy bez zaznamenaného návratu se zobrazují i mimo vybraný den.</p>
    <label>Den rozpisu<input type="date" min="1900-01-01" max="2199-12-31" value={day} onChange={e=>{setDay(e.target.value);setResult(null);setError("");}}/></label>
    <button type="button" disabled={!day} onClick={()=>{setResult(null);setRefresh(n=>n+1);}}>Obnovit denní rozpis</button>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {day&&!current&&!error&&<p>Načítání rozpisu…</p>}
    {current&&<><p>Stav k {time(current.as_of)} · Jízdy: {current.trip_count} (každá jízda se může zobrazit u více zdrojů).</p>
      {!current.resources.length&&<p>Žádné evidované zdroje.</p>}
      <div style={{overflowX:"auto"}}><table style={{width:"100%"}}><thead><tr><th>Zdroj</th><th>Plánovaná rezervace</th><th>Zaznamenaný průběh</th></tr></thead><tbody>
      {current.resources.map(r=><tr key={r.id}><th scope="row">{kinds[r.kind]} · {r.code} · {r.name}{!r.active?" (Archivováno)":""}{r.capacity_m3?" · "+Number(r.capacity_m3).toLocaleString("cs-CZ")+" m³":r.boom_m?" · "+Number(r.boom_m).toLocaleString("cs-CZ")+" m":""}</th><td>{r.trips.filter(t=>t.planned_overlap).length?r.trips.filter(t=>t.planned_overlap).map(t=><p key={t.id}>{time(t.planned_start)} – {time(t.planned_end)} · {stages[t.stage]} · Jízda {t.id}</p>):"Bez evidované rezervace v tomto dni"}</td><td>{r.trips.filter(t=>t.observed_overlap||t.open_now).length?r.trips.filter(t=>t.observed_overlap||t.open_now).map(t=><p key={t.id}>Vypravení: {time(t.departed_at)} · Návrat: {time(t.returned_at)} · Jízda {t.id}{t.open_now&&<strong> · Bez zaznamenaného návratu{t.planned_end_passed?", po plánovaném konci":""}</strong>}</p>):"Bez evidovaného průběhu v tomto dni"}</td></tr>)}
      </tbody></table></div></>}
  </section>;
}
