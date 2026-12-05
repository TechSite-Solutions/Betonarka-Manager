import { useEffect, useState, type FormEvent } from "react";

type Plant = {id:string;name:string};
type Member = { id: number; username: string; role: string; active: boolean; permissions: string[]; all_plants:boolean; plant_ids:string[] };
type Invitation = { id:string; username:string; role:string; expires_at:string; consumed:boolean; revoked:boolean };
type Module = { key: string; enabled: boolean; requires: string[] };
type Event = { id: number; actor: string; action: string; object_type: string; object_id: string; before: object; after: object; reason: string; created_at: string };
type Audit = { events: Event[]; page: number; has_next: boolean };
type Request = <T>(url: string, data?: object) => Promise<T>;
type ActionRow = {method:string;route:string;status:number;at:string};
type ActionLog = {requests:(ActionRow & {actor:string})[];page:number;has_next:boolean};
export const permissionLabels: Record<string,string> = {"plants.manage":"Správa betonáren","members.manage":"Správa členů","modules.manage":"Správa modulů","audit.view":"Zobrazení auditu","crm.view":"Čtení zákazníků","crm.write":"Úprava zákazníků","crm.notes":"Interní poznámky zákazníků","crm.terms.view":"Čtení obchodních podmínek","crm.terms.write":"Úprava obchodních podmínek","catalog.view":"Čtení produktů","catalog.write":"Správa produktů","pricing.view":"Čtení cen","pricing.write":"Úprava cen","pricing.calculate":"Kalkulace objednávek","pricing.override":"Ruční úprava kalkulace","orders.view":"Čtení objednávek","orders.write":"Úprava objednávek","orders.plan":"Interní plánování objednávek","orders.legacy_import":"Převod ověřených starých objednávek do konceptu","orders.legacy_sources.manage":"Registrace zdrojů starého plánovače","orders.delivery.write":"Úprava údajů dodání objednávky","orders.planner_notes.view":"Čtení poznámek a úkolů plánu","orders.planner_notes.write":"Evidence a úpravy poznámek a úkolů","transport.view":"Čtení dopravy","transport.manage":"Správa techniky a řidičů","transport.plan":"Rezervace dopravy","transport.execute":"Evidence skutečných jízd","orders.confirm":"Potvrzení objednávky","inventory.view":"Čtení skladu","inventory.manage":"Správa skladů","inventory.move":"Příjem a výdej","inventory.adjust":"Inventura a storno pohybů","production.view":"Čtení receptur","production.manage":"Správa receptur","production.plan":"Plán potřeby materiálu","production.record":"Evidence skutečné výroby","inventory.purchase.view":"Čtení dodavatelů a nákupních cen","inventory.purchase.manage":"Správa dodavatelů a nákupních příjmů","inventory.purchase.correct":"Evidence podkladů oprav nákupů","production.cost.view":"Kalkulace výrobních nákladů","inventory.valuation.view":"Čtení ocenění zásob","inventory.valuation.manage":"Doložené ocenění zásob","production.actual_cost.view":"Skutečné materiálové náklady výroby","production.direct_cost.view":"Čtení doložených přímých nákladů","production.direct_cost.record":"Evidence doložených přímých nákladů","production.shared_cost.view":"Čtení společných nákladů","production.shared_cost.record":"Evidence společných nákladů","production.correct":"Storno chybně evidované výroby","production.close":"Částečné uzavření výrobního úkolu","production.waste.record":"Evidence změřeného odpadu betonu","transport.return.record":"Evidence změřeného návratu betonu","production.raw_waste.record":"Evidence změřených ztrát surovin"};
const roles: Record<string,string> = {owner:"Majitel",deputy:"Zástupce",staff:"Zaměstnanec"};
const modules: Record<string,string> = {crm:"Zákazníci",catalog:"Produkty",pricing:"Ceníky",orders:"Objednávky",dispatch:"Dispečink",transport:"Doprava",production:"Výroba",inventory:"Sklad",invoicing:"Fakturace",payments:"Platby",documents:"Dokumenty",shop:"E-shop",analytics:"Analytika",integrations:"Integrace",employees:"Zaměstnanci"};
function Permissions({value,onChange,allPlants=true}:{value:string[],onChange:(v:string[])=>void,allPlants?:boolean}) {
  return <fieldset><legend>Oprávnění</legend><div className="erp-permissions-grid">{Object.entries(permissionLabels).filter(([p])=>allPlants||(p.startsWith("orders.")||p.startsWith("transport.")||p.startsWith("inventory.")||p.startsWith("production."))).map(([p,label])=><label key={p} style={{display:"block"}}><input type="checkbox" checked={value.includes(p)} onChange={e=>onChange(e.target.checked?[...value,p]:value.filter(x=>x!==p))}/>{label}</label>)}</div></fieldset>;
}
function PlantScope({plants,all,ids,allowAll,onChange}:{plants:Plant[],all:boolean,ids:string[],allowAll:boolean,onChange:(all:boolean,ids:string[])=>void}) {
  return <fieldset><legend>Přístup k betonárnám</legend>{allowAll&&<label><input type="checkbox" checked={all} onChange={e=>onChange(e.target.checked,[])}/> Všechny betonárny</label>}{!all&&plants.map(p=><label key={p.id} style={{display:"block"}}><input type="checkbox" checked={ids.includes(p.id)} onChange={e=>onChange(false,e.target.checked?[...ids,p.id]:ids.filter(x=>x!==p.id))}/>{p.name}</label>)}{!all&&!ids.length&&<p>Bez přístupu k betonárnám.</p>}</fieldset>;
}
type MemberProfileData = {
  username:string; name:string; email:string; role:string; active:boolean; organization:string;
  all_plants:boolean; plants:string[]; permissions:string[];
  history:null|{page:number;has_next:boolean;changes:{action:string;actor:string;at:string}[];
    requests:ActionRow[]};
};

const profileDate = new Intl.DateTimeFormat("cs-CZ",{dateStyle:"short",timeStyle:"short",timeZone:"Europe/Prague"});
const changeLabels:Record<string,string> = {
  "order.created":"Vytvoření objednávky", "order.changed":"Změna objednávky",
  "order.delivery_changed":"Změna dodání", "order.confirmed":"Potvrzení objednávky",
  "customer.created":"Nový zákazník", "customer.changed":"Změna zákazníka",
  "membership.created":"Nový člen", "membership.changed":"Změna oprávnění člena",
  "membership.plant_scope_changed":"Změna přístupu k betonárnám", "plant.created":"Přidání betonárny",
  "module.changed":"Změna modulu", "inventory.movement_recorded":"Skladový pohyb",
  "production.batch_recorded":"Zápis výrobní dávky", "production.job_reserved":"Rezervace výroby",
  "price.revised":"Změna ceny", "product.created":"Nový produkt", "product.changed":"Změna produktu",
};
const domainLabels:Record<string,string> = {
  orders:"Objednávky", order:"Objednávky", customers:"Zákazníci", customer:"Zákazníci", members:"Členové",
  transport:"Doprava", production:"Výroba", inventory:"Sklad", products:"Produkty", product:"Produkty",
  dispatch:"Dispečink", calculations:"Kalkulace", audit:"Audit", actions:"Audit", account:"Účet", modules:"Moduly",
  plants:"Betonárny", invitations:"Pozvánky",
};

function requestLabel(route:string) {
  if(route.endsWith("/login/"))return "Přihlášení";
  if(route.endsWith("/logout/"))return "Odhlášení";
  const parts=route.split("/");
  return domainLabels[parts[2]==="organizations"?parts[4]:parts[2]] ?? "Správa systému";
}

function actionOutcome(row:ActionRow) {
  if(row.status===401 || row.status===403) return "Přístup zamítnut";
  if(row.status>=400) return "Neúspěšný pokus";
  return row.method==="GET" ? "Zobrazeno" : "Provedeno";
}

function OrganizationActions({base,request}:{base:string;request:Request}) {
  const [actor,setActor]=useState("");
  const [failed,setFailed]=useState(false);
  const [page,setPage]=useState(1);
  const [log,setLog]=useState<ActionLog|null>(null);
  const [error,setError]=useState("");
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    let current=true;
    const params=new URLSearchParams({actor,failed:failed?"1":"0",page:String(page)});
    setError("");
    request<ActionLog>(base+"actions/?"+params).then(result=>{
      if(current)setLog(result);
    }).catch(e=>{if(current)setError(e instanceof Error?e.message:"Historii nelze načíst.");});
    return()=>{current=false;};
  },[base,actor,failed,page,request,revision]);
  return <div>
    <div className="erp-field-row">
      <label>Uživatel<input value={actor} onChange={e=>{setActor(e.target.value);setPage(1);}}/></label>
      <label><input type="checkbox" checked={failed} onChange={e=>{setFailed(e.target.checked);setPage(1);}}/> Pouze neúspěšné</label>
      <button type="button" onClick={()=>setRevision(n=>n+1)}>Obnovit</button>
    </div>
    {error&&<p role="alert">{error}</p>}
    {!log&&!error&&<p role="status">Načítání historie…</p>}
    {log&&<>
      {log.requests.length>0?<div className="erp-table-scroll"><table>
        <thead><tr><th>Čas</th><th>Uživatel</th><th>Oblast</th><th>Výsledek</th></tr></thead>
        <tbody>{log.requests.map((row,index)=><tr key={index}>
          <td>{profileDate.format(new Date(row.at))}</td><td>{row.actor}</td>
          <td>{requestLabel(row.route)}</td><td>{actionOutcome(row)}</td>
        </tr>)}</tbody>
      </table></div>:<p>Žádné požadavky.</p>}
      <div className="crm-pages">
        <button type="button" disabled={page<=1||page!==log.page} onClick={()=>setPage(n=>n-1)}>Předchozí</button>
        <span>{log.page}</span>
        <button type="button" disabled={!log.has_next||page!==log.page} onClick={()=>setPage(n=>n+1)}>Další</button>
      </div>
    </>}
  </div>;
}

function MemberProfile({base,memberId,request}:{base:string;memberId:string;request:Request}) {
  const [page,setPage]=useState(1);
  const [data,setData]=useState<MemberProfileData|null>(null);
  const [error,setError]=useState("");
  useEffect(()=>{
    let current=true;
    setError("");
    request<MemberProfileData>(base+"members/"+memberId+"/profile/?page="+page)
      .then(result=>{if(current)setData(result);})
      .catch(e=>{if(current)setError(e instanceof Error?e.message:"Profil nelze načíst.");});
    return()=>{current=false;};
  },[base,memberId,page,request]);

  return <section className="erp-settings-card erp-member-profile">
    <a className="erp-text-link" href="#sprava">← Zpět na zaměstnance</a>
    {error&&<p role="alert" className="erp-alert">{error}</p>}
    {!data&&!error&&<p role="status">Načítání profilu…</p>}
    {data&&<>
      <h2>{data.name || data.username}</h2>
      <dl>
        <dt>Účet</dt><dd>{data.username}</dd>
        {data.email&&<><dt>E-mail</dt><dd>{data.email}</dd></>}
        <dt>Organizace</dt><dd>{data.organization}</dd>
        <dt>Role</dt><dd>{roles[data.role]}</dd>
        <dt>Stav</dt><dd>{data.active?"Aktivní":"Blokovaný"}</dd>
        <dt>Betonárny</dt><dd>{!data.active?"Bez přístupu":data.plants.join(", ")||(data.all_plants?"Všechny betonárny":"Bez přístupu")}</dd>
      </dl>
      <details open><summary>Oprávnění ({data.permissions.length})</summary>
        <ul className="erp-permissions-list">{data.permissions.map(permission=><li key={permission}>{permissionLabels[permission]??permission}</li>)}</ul>
      </details>
      {data.history&&<>
        <details open><summary>Historie změn v organizaci</summary>
          {data.history.changes.length?<ul>{data.history.changes.map((event,index)=><li key={index}>
            {profileDate.format(new Date(event.at))} · {event.actor} · {changeLabels[event.action]??domainLabels[event.action.split(".")[0]]??"Změna v organizaci"}
          </li>)}</ul>:<p>Žádné změny.</p>}
        </details>
        <details><summary>Historie požadavků</summary>
          {data.history.requests.length?<ul>{data.history.requests.map((row,index)=><li key={index}>
            {profileDate.format(new Date(row.at))} · {requestLabel(row.route)} · {actionOutcome(row)}
          </li>)}</ul>:<p>Žádné požadavky.</p>}
        </details>
        <div className="crm-pages">
          <button type="button" disabled={page<=1||page!==data.history.page} onClick={()=>setPage(n=>n-1)}>Předchozí</button>
          <span>{data.history.page}</span>
          <button type="button" disabled={!data.history.has_next||page!==data.history.page} onClick={()=>setPage(n=>n+1)}>Další</button>
        </div>
      </>}
    </>}
  </section>;
}

const currentProfileId=()=>/^#sprava\/clen-([1-9]\d*)$/.exec(window.location.hash)?.[1];
export function Administration({id,allowed,owner,plants,request,onChanged}:{id:string,allowed:string[],owner:boolean,plants:Plant[],request:Request,onChanged:()=>void}) {
  const base="/api/v1/organizations/"+id+"/";
  const [members,setMembers]=useState<Member[]>([]);
  const [profileId,setProfileId]=useState(currentProfileId);
  useEffect(()=>{
    const refresh=()=>setProfileId(currentProfileId());
    window.addEventListener("hashchange",refresh);
    return()=>window.removeEventListener("hashchange",refresh);
  },[]);
  const [moduleStates,setModuleStates]=useState<Module[]>([]);
  const [audit,setAudit]=useState<Audit|null>(null);
  const [showActions,setShowActions]=useState(false);
  const [actor,setActor]=useState("");
  const [action,setAction]=useState("");
  const [page,setPage]=useState(1);
  const [revision,setRevision]=useState(0);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [username,setUsername]=useState("");
  const [invitations,setInvitations]=useState<Invitation[]>([]);
  const [token,setToken]=useState("");
  const [role,setRole]=useState("staff");
  const [grants,setGrants]=useState<string[]>([]);
  const [edit,setEdit]=useState<Member|null>(null);
  const [allPlants,setAllPlants]=useState(false);
  const [plantIds,setPlantIds]=useState<string[]>([]);
  const [scope,setScope]=useState<Member|null>(null);
  const [scopeReason,setScopeReason]=useState("");
  const [reason,setReason]=useState("");
  const [moduleReason,setModuleReason]=useState("");
  const [plantName,setPlantName]=useState("");
  const can=(p:string)=>allowed.includes(p);
  useEffect(()=>{
    let cancelled=false;
    const run=async()=>{
      try{
        if(can("members.manage")){const v=await request<{members:Member[]}>(base+"members/");if(!cancelled)setMembers(v.members);const iv=await request<{invitations:Invitation[]}>(base+"invitations/");if(!cancelled)setInvitations(iv.invitations); }
        if(can("modules.manage")){const v=await request<{modules:Module[]}>(base+"modules/");if(!cancelled)setModuleStates(v.modules);}
        if(can("audit.view")){const v=await request<Audit>(base+"audit/?"+new URLSearchParams({actor,action,page:String(page)}));if(!cancelled)setAudit(v);}
      }catch(e){if(!cancelled)setError(e instanceof Error?e.message:"Načtení se nezdařilo.");}
    };void run();return()=>{cancelled=true;};
  },[id,revision,actor,action,page,allowed.join(",")]);
  async function mutate(path:string,data:object,done?:()=>void){
    setBusy(true);setError("");
    try{await request(base+path,data);done?.();setRevision(n=>n+1);onChanged();}
    catch(e){setError(e instanceof Error?e.message:"Operaci nelze provést.");}
    finally{setBusy(false);}
  }
  async function submit(e:FormEvent){
    e.preventDefault();setBusy(true);setError("");setToken("");
    try {
      const result=await request<{token:string}>(base+"invitations/",{username,role:owner?role:"staff",permissions:owner?grants:[],all_plants:owner&&allPlants,plant_ids:allPlants&&owner?[]:plantIds});
      setToken(result.token);setUsername("");setRole("staff");setGrants([]);setAllPlants(false);setPlantIds([]);setRevision(n=>n+1);
    } catch(e){setError(e instanceof Error?e.message:"Pozvánku nelze vytvořit.");}
    finally{setBusy(false);}
  }
  if(profileId&&can("members.manage")) return <section className="erp-admin">
    <MemberProfile key={profileId} base={base} memberId={profileId} request={request}/>
  </section>;
  return <section className="erp-admin">
    <h2>Správa systému</h2>
    {error&&<p className="erp-alert" role="alert">{error}</p>}
    {can("plants.manage")&&<section className="erp-settings-card" id="erp-betonarny" tabIndex={-1}>
      <h3>Betonárny</h3>
      {plants.length > 0 && <ul className="erp-simple-list">{plants.map(plant=><li key={plant.id}>{plant.name}</li>)}</ul>}
      <form className="erp-field-row" onSubmit={e=>{e.preventDefault();void mutate("plants/",{name:plantName},()=>setPlantName(""));}}>
        <label>Název nové betonárny<input value={plantName} onChange={e=>setPlantName(e.target.value)} required maxLength={200}/></label>
        <button className="erp-button-primary" disabled={busy}>Přidat betonárnu</button>
      </form>
    </section>}
    {can("modules.manage")&&<section className="erp-settings-card" id="erp-moduly" tabIndex={-1}>
      <h3>Správa modulů</h3>
      <p>Nejprve vyplňte důvod změny. U každého modulu jsou uvedeny jeho závislosti.</p>
      <label className="erp-reason">Důvod změny<input value={moduleReason} maxLength={500}
        onChange={e=>setModuleReason(e.target.value)} /></label>
      <ul className="erp-module-settings">{moduleStates.map(module => <li key={module.key}>
        <div><strong>{modules[module.key]??module.key}</strong>
          {module.requires.length>0&&<small>Vyžaduje {module.requires.map(key=>modules[key]??key).join(", ")}</small>}
        </div>
        <span className={module.enabled ? "erp-state is-on" : "erp-state"}>{module.enabled?"Zapnuto":"Vypnuto"}</span>
        <button type="button" disabled={busy||!moduleReason.trim()} onClick={()=>void mutate("modules/",
          {key:module.key,enabled:!module.enabled,reason:moduleReason},()=>setModuleReason(""))}>
          {module.enabled?"Vypnout":"Zapnout"}
        </button>
      </li>)}</ul>
    </section>}
    {can("members.manage")&&<section className="erp-settings-card">
      <h3>Zaměstnanci</h3>
      <div className="erp-table-scroll"><table><thead><tr><th>Účet</th><th>Role</th><th>Stav</th><th>Betonárny</th><th>Akce</th></tr></thead><tbody>{members.map(m=><tr key={m.id}><td><a className="erp-text-link" href={"#sprava/clen-"+m.id}>{m.username}</a></td><td>{roles[m.role]}</td><td>{m.active?"Aktivní":"Blokovaný"}</td><td>{m.all_plants?"Všechny":m.plant_ids.map(id=>plants.find(p=>p.id===id)?.name??id).join(", ")||"Žádné"}</td><td>{owner&&m.role!=="owner"&&<><button disabled={busy} onClick={()=>{setEdit({...m});setReason("");setScope(null);}}>Upravit</button> <button disabled={busy} onClick={()=>{setScope({...m});setScopeReason("");setEdit(null);}}>Betonárny</button></>}</td></tr>)}</tbody></table></div>
      {edit&&<form className="erp-settings-form" onSubmit={e=>{e.preventDefault();void mutate("members/"+edit.id+"/",{active:edit.active,role:edit.role,permissions:edit.permissions,reason},()=>{setEdit(null);setReason("");});}}>
        <h4>Upravit: {edit.username}</h4>
        <label>Role <select value={edit.role} onChange={e=>setEdit({...edit,role:e.target.value})}><option value="staff">Zaměstnanec</option><option value="deputy">Zástupce</option></select></label>
        <label><input type="checkbox" checked={edit.active} onChange={e=>setEdit({...edit,active:e.target.checked})}/> Aktivní členství</label>
        <Permissions allPlants={edit.all_plants} value={edit.permissions} onChange={v=>setEdit({...edit,permissions:v})}/>
        <label>Důvod změny <input required maxLength={500} value={reason} onChange={e=>setReason(e.target.value)}/></label>
        <button disabled={busy}>Uložit</button> <button type="button" onClick={()=>setEdit(null)}>Zrušit</button>
      </form>}
      {scope&&<form className="erp-settings-form" onSubmit={e=>{e.preventDefault();void mutate("members/"+scope.id+"/scope/",{all_plants:scope.all_plants,plant_ids:scope.plant_ids,reason:scopeReason},()=>{setScope(null);setScopeReason("");});}}>
        <h4>Rozsah přístupu: {scope.username}</h4>
        <PlantScope plants={plants} all={scope.all_plants} ids={scope.plant_ids} allowAll={true} onChange={(all,ids)=>setScope({...scope,all_plants:all,plant_ids:ids})}/>
        <p>Pro omezení na jednotlivé betonárny nejprve odeberte oprávnění ke správě organizace.</p>
        <label>Důvod změny <input required maxLength={500} value={scopeReason} onChange={e=>setScopeReason(e.target.value)}/></label>
        <button disabled={busy}>Uložit rozsah</button> <button type="button" onClick={()=>setScope(null)}>Zrušit</button>
      </form>}
      <details className="erp-invite">
      <summary>Pozvat zaměstnance</summary>
      <form onSubmit={submit} className="erp-settings-form">
        <label>Uživatelské jméno <input value={username} required maxLength={150} onChange={e=>setUsername(e.target.value)}/></label>
        {owner&&<><label>Role <select value={role} onChange={e=>setRole(e.target.value)}><option value="staff">Zaměstnanec</option><option value="deputy">Zástupce</option></select></label><Permissions allPlants={allPlants} value={grants} onChange={setGrants}/></>}
        <PlantScope plants={plants} all={owner&&allPlants} ids={plantIds} allowAll={owner} onChange={(all,ids)=>{setAllPlants(all);setPlantIds(ids);if(!all)setGrants(g=>g.filter(p=>(p.startsWith("orders.")||p.startsWith("transport.")||p.startsWith("inventory.")||p.startsWith("production."))));}}/>
        <button className="erp-button-primary" disabled={busy}>Vytvořit pozvánku</button>
      </form>
      </details>
      {token&&<div role="status"><p>Jednorázový kód (platnost 24 hodin). Předejte jej osobně ověřenému zaměstnanci. Znovu se nezobrazí.</p><input readOnly value={token} aria-label="Kód pozvánky" style={{width:"100%"}}/><button onClick={()=>setToken("")}>Skrýt kód</button></div>}
      {invitations.length > 0 && <h4>Pozvánky</h4>}{invitations.map(i=><div key={i.id}>{i.username} · {roles[i.role]} · {i.consumed?"Přijata":i.revoked?"Zrušena":new Date(i.expires_at).getTime()<=Date.now()?"Vypršela":"Čeká na přijetí"} {(!i.consumed&&!i.revoked)&&<button disabled={busy} onClick={()=>void mutate("invitations/"+i.id+"/revoke/",{})}>Zrušit</button>}</div>)}
    </section>}
    {can("audit.view")&&<section className="erp-settings-card"><details onToggle={e=>setShowActions(e.currentTarget.open)}>
      <summary>Historie požadavků</summary>
      {showActions&&<OrganizationActions key={base} base={base} request={request}/>}
    </details></section>}
    {can("audit.view")&&<section className="erp-settings-card"><h3>Historie změn</h3><div className="erp-field-row">
      <label>Uživatel <input value={actor} onChange={e=>{setActor(e.target.value);setPage(1);}}/></label>{" "}
      <label>Typ operace <input value={action} onChange={e=>{setAction(e.target.value);setPage(1);}} placeholder="membership.changed"/></label></div>
      {audit?.events.map(a=><details key={a.id}><summary>{new Date(a.created_at).toLocaleString("cs-CZ",{timeZone:"Europe/Prague"})} · {a.actor} · {a.action}</summary><p>{a.object_type} #{a.object_id} · {a.reason}</p><pre style={{whiteSpace:"pre-wrap"}}>{JSON.stringify({před:a.before,po:a.after},null,2)}</pre></details>)}
      <p><button disabled={page<=1} onClick={()=>setPage(p=>p-1)}>Předchozí</button> Strana {page} <button disabled={!audit?.has_next} onClick={()=>setPage(p=>p+1)}>Další</button></p>
    </section>}
  </section>;
}
