import {useState} from "react";
import {PlannerDialog} from "./PlannerDialog";
import "./weather.css";

export type WeatherCondition = "clear" | "partly-cloudy" | "cloudy" | "rain" | "snow" | "storm" | "fog";
export type WeatherDay = {
  date: string;
  daytime: WeatherCondition | null;
  nighttime: WeatherCondition | null;
  maximumC: number | null;
  minimumC: number | null;
  precipitationProbability: number | null;
  windKmh: number | null;
  gustKmh: number | null;
  updatedAt: string;
  stale: boolean;
};
const descriptions: Record<WeatherCondition,string> = {
  clear:"Jasno", "partly-cloudy":"Polojasno", cloudy:"Zataženo",
  rain:"Déšť", snow:"Sněžení", storm:"Bouřka", fog:"Mlha"
};
const number = (value: number | null, unit: string) =>
  value !== null && Number.isFinite(value) ? Math.round(value).toLocaleString("cs-CZ")+unit : "—";

function WeatherIcon({condition,night=false}:{condition: WeatherCondition | null;night?:boolean}) {
  const cloud = condition !== null && condition !== "clear";
  return <svg className="weather-icon" viewBox="0 0 32 32" aria-hidden="true">
    {(condition==="clear"||condition==="partly-cloudy") && (night ?
      <path fill="#586b9b" d="M17 3a11 11 0 1 0 12 16A12 12 0 0 1 17 3Z"/> :
      <g className="weather-sun" stroke="#996000" strokeWidth="1.6" strokeLinecap="round">
        <circle cx="16" cy="16" r="6" fill="#f3bd46"/>
        <path d="M16 3v4m0 18v4M3 16h4m18 0h4M7 7l3 3m12 12 3 3M7 25l3-3M22 10l3-3"/>
      </g>)}
    {cloud && <path className="weather-cloud" fill="#7891a1" d="M7 21a6 6 0 0 1-1-12 9 9 0 0 1 16-2 7 7 0 0 1 1 14Z"/>}
    {(condition==="rain"||condition==="storm") && <g className="weather-fall" stroke="#286caa" strokeWidth="2" strokeLinecap="round"><path d="M8 24l-2 4m9-4-2 4m9-4-2 4"/></g>}
    {condition==="snow" && <g className="weather-fall" stroke="#386b94" strokeWidth="1.4"><path d="M7 25h6m-3-3v6m8-3h6m-3-3v6"/></g>}
    {condition==="storm" && <path fill="#b67b09" d="M17 17l-5 8h5l-2 7 8-11h-5l2-4Z"/>}
    {condition==="fog" && <path stroke="#607d8b" strokeWidth="1.8" strokeLinecap="round" d="M5 24h21M8 28h17"/>}
    {condition===null && <path stroke="#60746a" strokeWidth="2" strokeLinecap="round" d="M9 16h14"/>}
  </svg>;
}

export function WeatherWidget({date,forecast,plantName}:{date:string;forecast?:WeatherDay;plantName:string}) {
  const [open,setOpen]=useState(false);
  const day=forecast?.date===date ? forecast : undefined;
  const formattedDate=new Date(date+"T12:00:00Z").toLocaleDateString("cs-CZ",{day:"numeric",month:"long",year:"numeric",timeZone:"UTC"});
  return <>
    <button className="dispatch-weather-button" type="button" onClick={()=>setOpen(true)}
      aria-label={"Počasí "+date} aria-haspopup="dialog"
      title={day ? "Předpověď počasí"+(day.stale?" · neaktuální":"") : "Předpověď není dostupná"}>
      {day ? <>
        <span className="weather-line"><WeatherIcon condition={day.daytime}/>{number(day.maximumC,"°")}<WeatherIcon condition={day.nighttime} night/>{number(day.minimumC,"°")}</span>
        <span className="weather-line weather-values"><span>💧{number(day.precipitationProbability,"%")}</span><span>↝{number(day.windKmh,"")}</span>{day.stale&&<span title="Neaktuální předpověď">!</span>}</span>
      </> : <span className="weather-unavailable"><WeatherIcon condition={null}/><span>—</span></span>}
    </button>
    {open && <PlannerDialog title={"Počasí · "+formattedDate} onClose={()=>setOpen(false)}>
      <p className="weather-plant">{plantName}</p>
      {!day ? <p role="status">Předpověď není dostupná. Zdroj počasí zatím není připojen nebo pro tento den nejsou data.</p> : <>
        {day.stale&&<p role="status">Neaktuální předpověď – ověřte aktuální podmínky.</p>}
        <div className="weather-detail">
          <div><WeatherIcon condition={day.daytime}/><strong>{number(day.maximumC," °C")}</strong><small>Den · {day.daytime ? descriptions[day.daytime] : "Bez údajů"}</small></div>
          <div><WeatherIcon condition={day.nighttime} night/><strong>{number(day.minimumC," °C")}</strong><small>Noc · {day.nighttime ? descriptions[day.nighttime] : "Bez údajů"}</small></div>
        </div>
        <dl className="weather-metrics">
          <dt>Pravděpodobnost srážek</dt><dd>{number(day.precipitationProbability," %")}</dd>
          <dt>Vítr</dt><dd>{number(day.windKmh," km/h")}</dd>
          <dt>Nárazy větru</dt><dd>{number(day.gustKmh," km/h")}</dd>
          <dt>Aktualizováno</dt><dd>{new Date(day.updatedAt).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})}</dd>
        </dl>
      </>}
      <p className="weather-note">Informativní předpověď, nikoli povolení k betonáži nebo práci čerpadla.</p>
    </PlannerDialog>}
  </>;
}
