import {useEffect, useState} from "react";
import "./zeman-history.css";

type Request = <T>(url: string, data?: object) => Promise<T>;
type Material = {actual_kg: string; norm_kg: string};
type ReferencePrice = {czk_per_t: string; source_url: string; verified_on: string};
type GraphValue = {actual: string; norm: string; difference: string};
type Month = {month: string; m3: string; materials: Record<string, Material>; reference_czk: Record<string, GraphValue>};
type HistoryData = {
  years: number[];
  months: Month[];
  reference_prices: Record<string, ReferencePrice>;
  recipes: {label: string; m3: string; month_count: number; ingredients: {name: string; kg_per_m3: string; reference_czk_per_m3?: string}[]}[];
};
const format = new Intl.NumberFormat("cs-CZ", {maximumFractionDigits: 3});
const currency = new Intl.NumberFormat("cs-CZ", {style: "currency", currency: "CZK"});
const dateFormat = new Intl.DateTimeFormat("cs-CZ", {month: "short", year: "numeric", timeZone: "UTC"});
const verifiedDate = new Intl.DateTimeFormat("cs-CZ", {timeZone: "UTC"});
const monthLabel = (month: string) => dateFormat.format(new Date(month + "-01T00:00:00Z"));

function Consumption({months, prices}: {months: Month[]; prices: HistoryData["reference_prices"]}) {
  const materials = [...new Set(months.flatMap(month => Object.keys(month.materials)))].sort((a, b) => a.localeCompare(b, "cs"));
  const [chosenMaterial, setMaterial] = useState("");
  const [display, setDisplay] = useState("kg");
  const material = materials.includes(chosenMaterial) ? chosenMaterial : materials.find(name => prices[name]) ?? materials[0];
  const price = prices[material];
  const inCurrency = display === "CZK" && !!price;
  const unit = inCurrency ? "Kč" : "kg";
  const print = (quantity: string) => (inCurrency ? currency : format).format(Number(quantity));
  const points = months.map(month => {
    const mass = month.materials[material];
    const value = inCurrency ? month.reference_czk[material] : mass && {
      actual: mass.actual_kg, norm: mass.norm_kg, difference: String(Number(mass.actual_kg) - Number(mass.norm_kg)),
    };
    return {month: month.month, value};
  });
  const values = points.flatMap(point => point.value ? [Number(point.value.actual), Number(point.value.norm)] : []);
  const min = Math.min(0, ...values);
  const max = Math.max(0, ...values);
  const position = (value: number) => 100 * (max - value) / (max - min || 1);
  const baseline = position(0);

  return <section className="zeman-section">
    <h4>Měsíční spotřeba materiálu</h4>
    <div className="zeman-controls">
      <label>Materiál<select value={material} onChange={event => setMaterial(event.target.value)}>
        {materials.map(name => <option key={name}>{name}</option>)}
      </select></label>
      {price && <label>Zobrazení<select value={display} onChange={event => setDisplay(event.target.value)}>
        <option value="kg">Spotřeba (kg)</option>
        <option value="CZK">Ocenění (Kč)</option>
      </select></label>}
    </div>
    {price && <p className="zeman-price-note">
      {currency.format(Number(price.czk_per_t))}/t bez DPH · <a href={price.source_url} target="_blank" rel="noreferrer">Ceník Defbeton</a> · ověřeno {verifiedDate.format(new Date(price.verified_on + "T00:00:00Z"))}
      {inCurrency && <> · Všechny měsíce jsou orientačně oceněny touto cenou.</>}
    </p>}
    <p className="zeman-legend"><span>Skutečná spotřeba</span><span>Podle receptur</span><span>{unit} za měsíc</span></p>
    <div className="zeman-scroll" tabIndex={0} role="region" aria-label={inCurrency ? "Graf orientačního ocenění v korunách" : "Graf měsíční spotřeby v kilogramech"}>
      <div className="zeman-chart" aria-hidden="true">
        {points.map(({month, value}) => <div key={month} className="zeman-point">
          <div className="zeman-plot" title={value ? monthLabel(month) + " · Skutečná spotřeba " + print(value.actual) + (inCurrency ? "" : " kg") + " · Podle receptur " + print(value.norm) + (inCurrency ? "" : " kg") : monthLabel(month) + " · Bez údaje"}>
            <div className="zeman-baseline" style={{top: baseline + "%"}} />
            {value ? [value.actual, value.norm].map((amount, index) => {
              const y = position(Number(amount));
              return <div key={index} className={"zeman-bar zeman-bar-" + index}
                style={{top: Math.min(y, baseline) + "%", height: Math.abs(y - baseline) + "%"}} />;
            }) : <span className="zeman-no-data">–</span>}
          </div>
          <span>{monthLabel(month)}</span>
        </div>)}
      </div>
    </div>
    <details className="zeman-values">
      <summary>Hodnoty grafu</summary>
      <div className="inventory-table"><table>
        <thead><tr><th>Měsíc</th><th>Skutečnost ({unit})</th><th>Podle receptur ({unit})</th><th>Rozdíl ({unit})</th></tr></thead>
        <tbody>{points.map(({month, value}) => <tr key={month}><th scope="row">{monthLabel(month)}</th>
          <td>{value ? print(value.actual) : "–"}</td>
          <td>{value ? print(value.norm) : "–"}</td>
          <td>{value ? print(value.difference) : "–"}</td>
        </tr>)}</tbody>
      </table></div>
    </details>
  </section>;
}

function HistoricalRecipes({recipes}: {recipes: HistoryData["recipes"]}) {
  const [selected, setSelected] = useState("");
  const [quantity, setQuantity] = useState("1");
  const recipe = recipes.find(item => item.label === selected) ?? recipes[0];
  const volume = Number(quantity);
  const estimate = quantity !== "" && Number.isFinite(volume) && volume > 0;
  if (!recipe) return null;
  const hasPrices = recipe.ingredients.some(item => item.reference_czk_per_m3 !== undefined);
  return <section className="zeman-section">
    <h4>Historické receptury</h4>
    <p>Průměrná skutečná spotřeba na 1 m³ ze zvoleného období. Orientační hodnoty pro odhad potřeby materiálu.</p>
    <label>Varianta betonu<select value={recipe.label} onChange={event => setSelected(event.target.value)}>
      {recipes.map(item => <option key={item.label}>{item.label}</option>)}
    </select></label>
    <p>Podklad výpočtu · {format.format(Number(recipe.m3))} m³ · Měsíce se záznamem: {recipe.month_count}</p>
    <label>Objem pro odhad (m³)<input type="number" min="0.001" step="0.001" value={quantity}
      onChange={event => setQuantity(event.target.value)} /></label>
    <div className="inventory-table"><table>
      <thead><tr><th>Materiál</th><th>Průměr (kg/m³)</th><th>Odhad pro zadaný objem (kg)</th>
        {hasPrices && <th>Orientačně (Kč/m³ bez DPH)</th>}</tr></thead>
      <tbody>{recipe.ingredients.map(item => <tr key={item.name}><th scope="row">{item.name}</th>
        <td>{format.format(Number(item.kg_per_m3))}</td>
        <td>{estimate ? format.format(Number(item.kg_per_m3) * volume) : "–"}</td>
        {hasPrices && <td>{item.reference_czk_per_m3 !== undefined ? currency.format(Number(item.reference_czk_per_m3)) : "–"}</td>}
      </tr>)}</tbody>
    </table></div>
  </section>;
}

export function ZemanHistory({base, request}: {base: string; request: Request}) {
  const [year, setYear] = useState("");
  const [data, setData] = useState<HistoryData>();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let current = true;
    setLoading(true);
    setError("");
    request<HistoryData>(base + "zeman-history/" + (year ? "?year=" + year : ""))
      .then(result => { if (current) setData(result); })
      .catch(() => { if (current) setError("Historii ZEMAN nelze načíst."); })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [base, request, year]);
  return <section className="crm-notes inventory zeman-history">
    <div className="zeman-header">
      <h3>ZEMAN · Receptury a spotřeba</h3>
      {!!data?.years.length && <label>Období<select value={year} onChange={event => setYear(event.target.value)}>
        <option value="">Celá historie</option>
        {data.years.map(value => <option key={value}>{value}</option>)}
      </select></label>}
    </div>
    {loading && <p role="status">Načítání historie…</p>}
    {error && <p role="alert" className="crm-error">{error}</p>}
    {!loading && !error && data && (data.months.length ? <div className="zeman-layout">
      <HistoricalRecipes recipes={data.recipes} />
      <Consumption months={data.months} prices={data.reference_prices} />
    </div> : <p>Pro zvolené období nejsou dostupné zprávy ZEMAN.</p>)}
  </section>;
}
