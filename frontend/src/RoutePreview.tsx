import {useEffect,useState} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Point={label:string;lon:number;lat:number};
type Leg={length:number;duration:number;restricted:boolean};
type Result={outbound:Leg;inbound:Leg;arrival:string;available:string;total_seconds:number;restricted:boolean};
const duration=(s:number)=>Math.floor(Math.ceil(s/60)/60)+" h "+Math.ceil(s/60)%60+" min";
const km=(m:number)=>(m/1000).toLocaleString("cs-CZ",{maximumFractionDigits:2})+" km";
export function RoutePreview({url,orderId,starts,request}:{url:string;orderId:string;starts:string;request:Request}){
  const [status,setStatus]=useState<{configured:boolean;destination:string}|null>(null);
  const [origin,setOrigin]=useState("");
  const [consent,setConsent]=useState(false);
  const [points,setPoints]=useState<{origins:Point[];targets:Point[]}|null>(null);
  const [a,setA]=useState("");
  const [b,setB]=useState("");
  const [loading,setLoading]=useState("15");
  const [unloading,setUnloading]=useState("30");
  const [cleaning,setCleaning]=useState("10");
  const [buffer,setBuffer]=useState("15");
  const [traffic,setTraffic]=useState(true);
  const [result,setResult]=useState<Result|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  useEffect(()=>{
    let stopped=false;
    request<{configured:boolean;destination:string}>(url,{action:"status",order_id:orderId}).then(v=>{if(!stopped)setStatus(v);})
      .catch(()=>{if(!stopped)setError("Nastavení tras nelze načíst.");});
    return()=>{stopped=true;};
  },[url,orderId]);
  useEffect(()=>{setResult(null);},[starts]);
  async function search(){
    setBusy(true);setError("");setResult(null);setPoints(null);setA("");setB("");
    try{setPoints(await request<{origins:Point[];targets:Point[]}>(url,{action:"search",order_id:orderId,origin_address:origin,consent}));}
    catch(e){setError(e instanceof Error?e.message:"Adresy nelze vyhledat.");}
    finally{setBusy(false);}
  }
  async function calculate(){
    if(!points||a===""||b==="")return;
    setBusy(true);setResult(null);setError("");
    try{setResult(await request<Result>(url,{action:"estimate",order_id:orderId,consent,origin:points.origins[Number(a)],target:points.targets[Number(b)],starts_local:starts,loading:Number(loading),unloading:Number(unloading),cleaning:Number(cleaning),buffer:Number(buffer),traffic}));}
    catch(e){setError(e instanceof Error?e.message:"Trasu nelze vypočítat.");}
    finally{setBusy(false);}
  }
  return <section className="crm-notes">
    <h4>Odhad trasy a doby jízdy</h4>
    <p><a href="https://mapy.com/" target="_blank" rel="noreferrer"><img src="https://api.mapy.com/img/api/logo_green.svg" alt="Mapy.com" height={20}/></a> · <a href="https://api.mapy.com/copyright" target="_blank" rel="noreferrer">Seznam.cz a.s. a další</a></p>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {status&&!status.configured?<p>Mapy.com nejsou nakonfigurovány. Zadejte dobu rezervace ručně.</p>:status&&<>
      <p>Cíl z objednávky: {status.destination}</p>
      <label>Výchozí adresa betonárny<input maxLength={500} disabled={busy} value={origin} onChange={e=>{setOrigin(e.target.value);setPoints(null);setResult(null);setA("");setB("");}}/></label>
      <label className="crm-inline"><input type="checkbox" checked={consent} disabled={busy} onChange={e=>{setConsent(e.target.checked);if(!e.target.checked){setPoints(null);setResult(null);setA("");setB("");}}}/> Potvrzuji oprávnění předat adresy a souřadnice poskytovateli Mapy.com.</label>
      <button type="button" disabled={busy||!consent||!origin.trim()||!status.destination} onClick={()=>void search()}>Vyhledat adresy</button>
      {points&&<>
        <label>Ověřte výchozí bod<select disabled={busy} value={a} onChange={e=>{setA(e.target.value);setResult(null);}}><option value="">Vyberte přesnou adresu</option>{points.origins.map((p,i)=><option key={i} value={i}>{p.label}</option>)}</select></label>
        <label>Ověřte cílový bod<select disabled={busy} value={b} onChange={e=>{setB(e.target.value);setResult(null);}}><option value="">Vyberte přesnou adresu</option>{points.targets.map((p,i)=><option key={i} value={i}>{p.label}</option>)}</select></label>
        {(!points.origins.length||!points.targets.length)&&<p>Adresa nenalezena. Ověřte adresu nebo zadejte rezervaci ručně.</p>}
        <p>Začátek nakládky: {starts.replace("T"," ")||"Zadejte začátek rezervace"}</p>
        {([{label:"Nakládka",value:loading,set:setLoading},{label:"Vykládka",value:unloading,set:setUnloading},{label:"Mytí",value:cleaning,set:setCleaning},{label:"Rezerva",value:buffer,set:setBuffer}]).map(x=><label key={x.label}>{x.label} (min)<input type="number" min="0" max="240" step="1" disabled={busy} value={x.value} onChange={e=>{x.set(e.target.value);setResult(null);}}/></label>)}
        <label className="crm-inline"><input type="checkbox" checked={traffic} disabled={busy} onChange={e=>{setTraffic(e.target.checked);setResult(null);}}/> Zohlednit dostupné dopravní informace v ČR</label>
        <button type="button" disabled={busy||!consent||a===""||b===""||!starts||[loading,unloading,cleaning,buffer].some(v=>v===""||!Number.isInteger(Number(v))||Number(v)<0||Number(v)>240)} onClick={()=>void calculate()}>Vypočítat trasu tam i zpět</button>
      </>}
      {busy&&<p role="status">Načítání z Mapy.com…</p>}
      {result&&<div><dl><div><dt>Cesta k zákazníkovi</dt><dd>{km(result.outbound.length)} · {duration(result.outbound.duration)}</dd></div><div><dt>Cesta zpět</dt><dd>{km(result.inbound.length)} · {duration(result.inbound.duration)}</dd></div><div><dt>Příjezd</dt><dd>{result.arrival.replace("T"," ")}</dd></div><div><dt>Odhad dostupnosti vozidla</dt><dd>{result.available.replace("T"," ")}</dd></div><div><dt>Celková doba</dt><dd>{duration(result.total_seconds)}</dd></div></dl>{result.restricted&&<p role="alert">Mapy hlásí omezený přístup k některému bodu. Ověřte příjezd.</p>}<p>Výsledky nejsou uloženy ani automaticky přeneseny do rezervace.</p></div>}
      <p><strong>Pouze odhad pro osobní automobil.</strong> Neověřuje průjezd nákladních vozidel, výšku, hmotnost, zákaz vjezdu ani povinné přestávky. Ověřte trasu a zadejte vlastní nezávisle posouzený interval rezervace.</p>
    </>}
  </section>;
}
