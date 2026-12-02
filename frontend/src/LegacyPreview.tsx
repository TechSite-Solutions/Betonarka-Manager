import {useEffect,useRef,useState} from "react";
import {LegacyMappingReview} from "./LegacyMappingReview";
import {inspectLegacy,MAX_BYTES,type LegacyReport} from "./legacy-preview.mjs";
const messages:Record<string,string>={invalid_row:"Neplatná položka",invalid_id:"Chybí platné ID",invalid_customer:"Neplatný zákazník",invalid_concrete:"Neplatný beton",invalid_date:"Neplatné datum",invalid_time:"Neplatný čas",invalid_quantity:"Neplatné množství",invalid_status:"Neplatný stav",invalid_pump:"Neplatné čerpadlo",invalid_pump_length:"Neplatná délka ramene",invalid_fraction:"Neplatná frakce",invalid_delivery:"Neplatné údaje dodání",duplicate_id:"Duplicitní ID v souboru",similar_order:"Podobný řádek – ověřte ručně",historical_status:"Historický stav se nepřenáší",pump_mapping:"Nutné přiřadit čerpadlo/službu",fraction_mapping:"Nutné ověřit frakci",delivery_review:"Nutné ověřit adresu a kontakt",notes_review:"Poznámka není převedena"};
const statusLabels:Record<string,string>={new:"Nová",confirmed:"Potvrzená",enroute:"Na cestě",done:"Hotovo",cancelled:"Zrušená"};
type Request=<T>(url:string,data?:object)=>Promise<T>;
export function LegacyPreview({base,plants,request,canImport,canManageSources}:{base:string;plants:{id:string;name:string}[];request:Request;canImport:boolean;canManageSources:boolean}){
  const [open,setOpen]=useState(false);
  const [result,setResult]=useState<LegacyReport|null>(null);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [page,setPage]=useState(1);
  const [onlyIssues,setOnlyIssues]=useState(false);
  const [selected,setSelected]=useState<number|null>(null);
  const token=useRef(0);
  useEffect(()=>()=>{token.current++;},[]);
  const clear=()=>{token.current++;setResult(null);setError("");setBusy(false);setPage(1);setOnlyIssues(false);setSelected(null);};
  async function load(file:File|undefined){
    clear();if(!file)return;
    const run=token.current;
    if(file.size>MAX_BYTES){setError("Maximální velikost souboru je 2 MiB.");return;}
    setBusy(true);
    try{const raw=await file.text();if(run!==token.current)return;setResult(inspectLegacy(raw));}
    catch(e){if(run===token.current)setError(e instanceof Error?e.message:"Zálohu nelze načíst.");}
    finally{if(run===token.current)setBusy(false);}
  }
  const visible=(result?.rows??[]).filter(r=>!onlyIssues||r.issues.length||r.warnings.length);
  return <section className="crm-notes"><button type="button" onClick={()=>{clear();setOpen(!open);}}>{open?"Zavřít kontrolu zálohy":"Zkontrolovat zálohu starého plánovače"}</button>
    {open&&<><h3>Kontrola zálohy v3 – pouze náhled</h3><p>Celý soubor se čte pouze v tomto prohlížeči. Jen při výslovné kontrole přiřazení se odešlou vybrané identifikátory, datum, čas a množství. Převod jednotlivého řádku vyžaduje samostatný potvrzený náhled a oprávnění. Nepoužívejte reálná data ve veřejném demu nebo repozitáři. Před převodem vždy ověřte zákazníka, aktuální katalog, cenu, termín, služby a duplicitní záznamy v ERP. Stav staré objednávky není důkaz dodání ani potvrzení nové objednávky.</p>
    <label>JSON záloha (nejvýše 2 MiB, 2 000 objednávek)<input type="file" accept=".json,application/json" disabled={busy} onChange={e=>{const file=e.target.files?.[0];e.target.value="";void load(file);}}/></label>
    <button type="button" onClick={clear}>Vymazat náhled</button>
    {busy&&<p>Kontrola souboru…</p>}{error&&<p role="alert" className="crm-error">{error}</p>}
    {result&&<><p>Objednávky: {result.rows.length} · Formálně platné: {result.valid} · S chybami: {result.invalid} · S upozorněním: {result.warningRows}</p>
    <p>Mimo tento náhled: úkoly {result.excluded.tasks}, cíle {result.excluded.goals}, poznámky {result.excluded.notes}, denní poznámky {result.excluded.dailyNotes}, týdenní poznámky {result.excluded.weeklyNotes}, týdenní seznamy {result.excluded.weeklyChecklist}. Nic nebylo převedeno.</p>
    <label className="crm-inline"><input type="checkbox" checked={onlyIssues} onChange={e=>{setOnlyIssues(e.target.checked);setPage(1);}}/> Jen chyby a upozornění</label>
    <div className="inventory-table"><table><thead><tr><th>Řádek</th><th>Zákazník / beton</th><th>Termín</th><th>Množství</th><th>Historický stav</th><th>Kontrola</th></tr></thead><tbody>{visible.slice((page-1)*50,page*50).map(r=><tr key={r.index}><td>{r.index}</td><td>{r.customer??"—"}<br/>{r.concrete??"—"}</td><td>{r.date??"—"} {r.time??"—"}</td><td>{r.quantity===null?"—":r.quantity.replace(".",",")+" m³"}</td><td>{r.status?statusLabels[r.status]:"—"}</td><td>{[...r.issues,...r.warnings].map(k=><div key={k}>{messages[k]??k}</div>)}{!r.issues.length&&!r.warnings.length&&"Formát v pořádku; nutné přiřazení"}{!r.issues.length&&<button type="button" onClick={()=>setSelected(r.index)}>Prověřit přiřazení</button>}</td></tr>)}</tbody></table></div>
    <div className="crm-pages"><button type="button" disabled={page<=1} onClick={()=>setPage(n=>n-1)}>Předchozí</button><span>{page}</span><button type="button" disabled={page*50>=visible.length} onClick={()=>setPage(n=>n+1)}>Další</button></div><p>Podobnost řádků je pouze upozornění v jednom souboru. Existující ERP objednávky lze porovnat jednotlivě po výslovném přiřazení. Nejde o schválený import.</p>{selected!==null&&result.rows.find(r=>r.index===selected)&&<LegacyMappingReview key={selected} row={result.rows.find(r=>r.index===selected)!} base={base} plants={plants} request={request} canImport={canImport} canManageSources={canManageSources} onClose={()=>setSelected(null)}/>}</>}
    </>}
  </section>;
}
