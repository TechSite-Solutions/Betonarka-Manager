import { useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Administration } from "./Administration";
import { AccountSecurity } from "./AccountSecurity";
import { Customers } from "./Customers";
import { Catalog } from "./Catalog";
import { PriceCalculation } from "./PriceCalculation";
import { Orders } from "./Orders";
import { Transport } from "./Transport";
import { Inventory } from "./Inventory";
import { Production } from "./Production";

type Organization = { id: string; name: string; role: string; permissions: string[] };
type Session = { authenticated: boolean; username?: string; organizations?: Organization[] };
type Detail = { enabled_modules:string[]; id: string; name: string; plants: { id: string; name: string; timezone?:string }[]; permissions: string[] };

const roles: Record<string, string> = { owner: "Majitel", deputy: "Zástupce", staff: "Zaměstnanec" };
const permissionLabels: Record<string, string> = {
  "plants.manage": "Správa betonáren", "members.manage": "Správa členů",
  "modules.manage": "Správa modulů", "audit.view": "Zobrazení auditu", "crm.view":"Čtení zákazníků", "crm.write":"Úprava zákazníků", "crm.notes":"Interní poznámky zákazníků","crm.terms.view":"Čtení obchodních podmínek","crm.terms.write":"Úprava obchodních podmínek", "catalog.view":"Čtení produktů","catalog.write":"Správa produktů","pricing.view":"Čtení cen","pricing.write":"Úprava cen","pricing.calculate":"Kalkulace objednávek","pricing.override":"Ruční úprava kalkulace","orders.view":"Čtení objednávek","orders.write":"Úprava objednávek","orders.plan":"Interní plánování objednávek","transport.view":"Čtení dopravy","transport.manage":"Správa techniky a řidičů","transport.plan":"Rezervace dopravy","transport.execute":"Evidence skutečných jízd","orders.confirm":"Potvrzení objednávky","inventory.view":"Čtení skladu","inventory.manage":"Správa skladů","inventory.move":"Příjem a výdej","inventory.adjust":"Inventura a storno pohybů","production.view":"Čtení receptur","production.manage":"Správa receptur","production.plan":"Plán potřeby materiálu","production.record":"Evidence skutečné výroby","inventory.purchase.view":"Čtení dodavatelů a nákupních cen","inventory.purchase.manage":"Správa dodavatelů a nákupních příjmů","production.cost.view":"Kalkulace výrobních nákladů","inventory.valuation.view":"Čtení ocenění zásob","inventory.valuation.manage":"Doložené ocenění zásob","production.actual_cost.view":"Skutečné materiálové náklady výroby","production.correct":"Storno chybně evidované výroby",
};
function csrf() {
  return document.cookie.split("; ").find(s => s.startsWith("csrftoken="))?.split("=")[1] ?? "";
}
async function request<T>(url: string, data?: object): Promise<T> {
  const response = await fetch(url, data === undefined ? { credentials: "same-origin" } : {
    method: "POST", credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRFToken": csrf() },
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.error === "string" ? body.error : "Požadavek se nezdařil (" + response.status + ").");
  }
  return response.json() as Promise<T>;
}
function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loginCode,setLoginCode]=useState("");
  const [inviteMode, setInviteMode] = useState(false);
  const [inviteToken, setInviteToken] = useState("");
  const [invitePassword, setInvitePassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState("");
  const [detail, setDetail] = useState<Detail | null>(null);
  const [detailError, setDetailError] = useState("");
  async function refresh() {
    const next = await request<Session>("/api/v1/session/");
    setSession(next);
    setSelected(next.organizations?.[0]?.id ?? "");
    setDetail(null);
  }
  useEffect(() => { refresh().catch(() => setError("Server není dostupný.")); }, []);
  useEffect(() => {
    let cancelled = false;
    setDetail(null);
    setDetailError("");
    if (selected) request<Detail>("/api/v1/organizations/" + selected + "/")
      .then(value => { if (!cancelled) setDetail(value); })
      .catch(() => { if (!cancelled) setDetailError("Organizaci nelze načíst."); });
    return () => { cancelled = true; };
  }, [selected]);
  async function signIn(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      await request("/api/v1/session/login/", { username, password, code:loginCode });
      setPassword("");setLoginCode("");
      await refresh();
    } catch(e) { setError(e instanceof Error?e.message:"Přihlášení se nezdařilo."); }
    finally { setBusy(false); }
  }
  async function acceptInvitation(event: FormEvent) {
    event.preventDefault();setError("");setNotice("");
    if(invitePassword!==confirmation){setError("Hesla se neshodují.");return;}
    setBusy(true);
    try {
      await request("/api/v1/invitations/accept/",{token:inviteToken,password:invitePassword});
      setInviteMode(false);setInviteToken("");setInvitePassword("");setConfirmation("");
      setNotice("Pozvánka přijata. Přihlaste se svým uživatelským jménem a heslem.");
    } catch(e){setError(e instanceof Error?e.message:"Pozvánku nelze přijmout.");}
    finally{setBusy(false);}
  }
  async function signOut() {
    setBusy(true); setError("");
    try { await request("/api/v1/session/logout/", {}); await refresh(); }
    catch { setError("Odhlášení se nezdařilo."); }
    finally { setBusy(false); }
  }
  const member = session?.organizations?.find(o => o.id === selected);
  function refreshDetail() {
    request<Detail>("/api/v1/organizations/" + selected + "/").then(value => {
      if (value.id === selected) setDetail(value);
    }).catch(() => setDetailError("Organizaci nelze načíst."));
  }
  return <main style={{maxWidth: 1560, margin: "4rem auto", padding: "1rem", fontFamily: "system-ui, sans-serif"}}>
    <h1>Betonarka-Manager ERP</h1>
    <p>Vývojová verze · Jádro systému</p>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!session ? <p role="status">Načítání relace…</p> : !session.authenticated ?
      inviteMode ? <form onSubmit={acceptInvitation} style={{display:"grid",gap:12,maxWidth:400}}>
        <h2>Přijmout pozvánku</h2>
        <label>Kód pozvánky<input autoComplete="off" value={inviteToken} required maxLength={128} onChange={e=>setInviteToken(e.target.value)}/></label>
        <label>Nové heslo<input type="password" autoComplete="new-password" value={invitePassword} required minLength={12} maxLength={256} onChange={e=>setInvitePassword(e.target.value)}/></label>
        <label>Potvrzení hesla<input type="password" autoComplete="new-password" value={confirmation} required minLength={12} maxLength={256} onChange={e=>setConfirmation(e.target.value)}/></label>
        <button disabled={busy}>Aktivovat účet</button>
        <button type="button" disabled={busy} onClick={()=>{setInviteMode(false);setInviteToken("");setInvitePassword("");setConfirmation("");setError("");}}>Zpět k přihlášení</button>
      </form> : <form onSubmit={signIn} style={{display: "grid", gap: 12, maxWidth: 400}}>
        <h2>Přihlášení</h2>
        <label>Uživatelské jméno<input style={{display:"block", width:"100%"}} autoComplete="username" value={username} required onChange={e => setUsername(e.target.value)}/></label>
        <label>Heslo<input style={{display:"block", width:"100%"}} type="password" autoComplete="current-password" value={password} required onChange={e => setPassword(e.target.value)}/></label>
        <label>Ověřovací nebo záložní kód (pokud je aktivní)<input autoComplete="one-time-code" value={loginCode} maxLength={128} onChange={e=>setLoginCode(e.target.value)}/></label>
        <button disabled={busy}>Přihlásit se</button>
        <button type="button" disabled={busy} onClick={()=>{setInviteMode(true);setError("");setNotice("");setPassword("");}}>Mám pozvánku</button>
      </form> : <>
        <p>Přihlášený uživatel: <strong>{session.username}</strong></p>
        <button disabled={busy} onClick={signOut}>Odhlásit se</button>
        <AccountSecurity request={request}/>
        <h2>Moje organizace</h2>
        {session.organizations?.length ? <label>Organizace <select value={selected} onChange={e => setSelected(e.target.value)}>
          {session.organizations.map(o => <option key={o.id} value={o.id}>{o.name}</option>)}
        </select></label> : <p>Nemáte přidělenou žádnou organizaci.</p>}
        {member && <p>Role: {roles[member.role] ?? member.role}</p>}
        {detailError && <p role="alert">{detailError}</p>}
        {detail && <section>
          <h3>Betonárny</h3>
          {detail.plants.length ? <ul>{detail.plants.map(p => <li key={p.id}>{p.name}</li>)}</ul> : <p>Žádné betonárny.</p>}
          <h3>Moje oprávnění</h3>
          <ul>{detail.permissions.map(p => <li key={p}>{permissionLabels[p] ?? p}</li>)}</ul>
        </section>}
        {detail && detail.id === selected && detail.enabled_modules.includes("orders") && detail.permissions.includes("orders.view") && <Orders key={selected} organization={selected} plants={detail.plants} permissions={detail.permissions} dispatchEnabled={detail.enabled_modules.includes("dispatch")} canCreate={["crm","catalog","pricing"].every(m=>detail.enabled_modules.includes(m)) && ["crm.view","crm.terms.view","catalog.view","pricing.view","pricing.calculate"].every(p=>detail.permissions.includes(p))} request={request}/>}
        {detail && detail.id === selected && detail.enabled_modules.includes("transport") && detail.permissions.includes("transport.view") && <Transport key={selected} organization={selected} plants={detail.plants} permissions={detail.permissions} request={request}/>}
        {detail && detail.id === selected && detail.enabled_modules.includes("inventory") && detail.permissions.includes("inventory.view") && <Inventory key={selected} organization={selected} plants={detail.plants} permissions={detail.permissions} request={request}/>}
        {detail && detail.id === selected && detail.enabled_modules.includes("production") && detail.permissions.includes("production.view") && <Production key={selected} organization={selected} plants={detail.plants} permissions={detail.permissions} modules={detail.enabled_modules} request={request}/>}
        {detail && detail.id === selected && detail.enabled_modules.includes("crm") && detail.permissions.includes("crm.view") && <Customers key={selected} organization={selected} permissions={detail.permissions} request={request}/>}
        {detail && detail.id === selected && detail.enabled_modules.includes("catalog") && detail.permissions.includes("catalog.view") && <Catalog key={selected} organization={selected} permissions={detail.permissions} modules={detail.enabled_modules} request={request}/>}
        {detail && detail.id === selected && ["crm","catalog","pricing"].every(m=>detail.enabled_modules.includes(m)) && ["crm.view","crm.terms.view","catalog.view","pricing.view","pricing.calculate"].every(p=>detail.permissions.includes(p)) && <PriceCalculation key={selected} organization={selected} canOverride={detail.permissions.includes("pricing.override")} request={request}/>}
        {detail && detail.id === selected && member && detail.permissions.some(p=>["plants.manage","members.manage","modules.manage","audit.view"].includes(p)) && <Administration key={selected} id={selected} allowed={detail.permissions} plants={detail.plants} owner={member.role === "owner"} request={request} onChanged={refreshDetail}/>}
      </>}
    <hr/>
    <p>Vývojová verze. CRM, produkty a ceníky jsou ve vývoji. Nevkládejte skutečné údaje zákazníků.</p>
  </main>;
}
createRoot(document.getElementById("root")!).render(<App />);
