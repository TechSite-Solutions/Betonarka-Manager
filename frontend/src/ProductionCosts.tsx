import {useEffect,useState,type FormEvent} from "react";
type Request=<T>(url:string,data?:object)=>Promise<T>;
type Recipe={id:string;version:number;active:boolean};
const categories=[["electricity","Elektřina"],["labor","Práce"],["fuel","Palivo výroby"],["maintenance","Údržba"],["transport","Doprava (bez duplicit)"],["waste","Ztráty a odpad"],["overhead","Režie"],["other","Ostatní"]] as const;
type Category=typeof categories[number][0];
type Result={product_name:string;recipe_version:number;volume_m3:string;calculated_at:string;complete:boolean;missing_prices:string[];materials:{product_id:string;name:string;unit:string;quantity:string;unit_price:string|null;cost:string|null;price_recorded_at:string|null}[];known_material_cost:string;material_cost:string|null;additional_cost:string;estimated_cost:string|null;estimated_cost_per_m3:string|null;scenario_revenue:string|null;scenario_difference:string|null;scenario_margin_percent:string|null};
const fmt=(n:string|null,max=2)=>n===null?"Neznámé":Number(n).toLocaleString("cs-CZ",{maximumFractionDigits:max});
const czk=(n:string|null)=>n===null?"Neznámé":fmt(n)+" Kč";
export function ProductionCosts({base,productId,request}:{base:string;productId:string;request:Request}){
  const [recipe,setRecipe]=useState<Recipe|null>(null);
  const [loaded,setLoaded]=useState(false);
  const [revision,setRevision]=useState(0);
  const [volume,setVolume]=useState("1");
  const [rates,setRates]=useState<Record<Category,string>>({electricity:"",labor:"",fuel:"",maintenance:"",transport:"",waste:"",overhead:"",other:""});
  const [fixed,setFixed]=useState("");
  const [sale,setSale]=useState("");
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [result,setResult]=useState<Result|null>(null);
  useEffect(()=>{
    let stop=false;setRecipe(null);setLoaded(false);setResult(null);setError("");
    request<{current:Recipe|null}>(base+"recipes/"+productId+"/").then(r=>{if(!stop){setRecipe(r.current);setLoaded(true);}}).catch(e=>{if(!stop)setError(e instanceof Error?e.message:"Recepturu nelze načíst.");});
    return()=>{stop=true;};
  },[base,productId,revision]);
  async function calculate(e:FormEvent){
    e.preventDefault();if(!recipe?.active)return;setBusy(true);setError("");setResult(null);
    try{setResult(await request<Result>(base+"costs/"+productId+"/",{recipe_id:recipe.id,volume_m3:volume,per_m3:rates,fixed_cost:fixed,sale_per_m3:sale||null}));}
    catch(e){setError(e instanceof Error?e.message:"Náklady nelze vypočítat.");}
    finally{setBusy(false);}
  }
  return <section className="crm-notes inventory"><header className="crm-header"><div><h3>Odhad výrobních nákladů</h3><p>Aktuální receptura × poslední evidované nákupní ceny bez DPH. Nejde o ocenění zásob ani skutečný zisk.</p></div><button disabled={busy} onClick={()=>setRevision(n=>n+1)}>Obnovit recepturu</button></header>
    {error&&<p role="alert" className="crm-error">{error}</p>}
    {loaded&&!recipe?.active&&<p>Chybí platná receptura pro kalkulaci.</p>}
    {recipe?.active&&<form className="crm-form" onSubmit={calculate}>
      <p>Receptura v{recipe.version}</p>
      <label>Objem betonu (m³)<input type="number" required min=".001" max="1000000" step=".001" disabled={busy} value={volume} onChange={e=>{setVolume(e.target.value);setResult(null);}}/></label>
      <h4>Další odhadované náklady v Kč / m³</h4>
      <p>Každou položku vyplňte. Nulu zadejte jen vědomě. Voda a jiné složky receptury jsou již v materiálu; dopravu, palivo a režii nezapočítejte dvakrát.</p>
      {categories.map(([k,label])=><label key={k}>{label}<input type="number" required min="0" max="999999999.9999" step=".0001" disabled={busy} value={rates[k]} onChange={e=>{setRates({...rates,[k]:e.target.value});setResult(null);}}/></label>)}
      <label>Jednorázové náklady celkem (Kč)<input type="number" required min="0" max="999999999.9999" step=".0001" disabled={busy} value={fixed} onChange={e=>{setFixed(e.target.value);setResult(null);}}/></label>
      <label>Porovnávací prodejní cena (Kč / m³ bez DPH, nepovinná)<input type="number" min="0" max="999999999.9999" step=".0001" disabled={busy} value={sale} onChange={e=>{setSale(e.target.value);setResult(null);}}/></label>
      <button disabled={busy}>Vypočítat odhad</button>
    </form>}
    {result&&<><h4>{result.product_name} · v{result.recipe_version} · {fmt(result.volume_m3,3)} m³</h4><small>Vypočteno: {new Date(result.calculated_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</small>
      {!result.complete&&<p role="alert" className="crm-error">Chybí nákupní cena: {result.missing_prices.join(", ")}. Celkové náklady a marži nelze určit.</p>}
      <div className="inventory-table"><table><thead><tr><th>Materiál</th><th>Množství</th><th>Poslední Kč / MJ</th><th>Odhad Kč</th></tr></thead><tbody>{result.materials.map(m=><tr key={m.product_id}><td>{m.name}</td><td>{fmt(m.quantity,6)} {m.unit}</td><td>{fmt(m.unit_price,4)}{m.price_recorded_at&&<small>Evidence: {new Date(m.price_recorded_at).toLocaleDateString("cs-CZ",{timeZone:"Europe/Prague"})}</small>}</td><td>{fmt(m.cost)}</td></tr>)}</tbody></table></div>
      <div className="inventory-metrics">{([["Známá část materiálu",result.known_material_cost],["Další náklady",result.additional_cost],["Odhad celkem",result.estimated_cost],["Odhad za m³",result.estimated_cost_per_m3]] as [string,string|null][]).map(([k,v])=><div key={k}><small>{k}</small><strong>{czk(v)}</strong></div>)}</div>
      {result.scenario_revenue!==null&&<div className="inventory-metrics"><div><small>Modelové tržby</small><strong>{czk(result.scenario_revenue)}</strong></div><div><small>Modelový rozdíl tržeb a zadaných nákladů</small><strong>{czk(result.scenario_difference)}</strong></div><div><small>Modelová marže</small><strong>{result.scenario_margin_percent===null?"Neznámé":fmt(result.scenario_margin_percent)+" %"}</strong></div></div>}
      <small>Poslední zaznamenaná cena není vážená skladová cena ani závazná nabídka. Výpočet není uložen. Zaokrouhlení zobrazených řádků může způsobit haléřový rozdíl oproti součtu.</small>
    </>}
  </section>;
}
