import { useCallback, useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Administration, permissionLabels } from "./Administration";
import { AccountSecurity } from "./AccountSecurity";
import { Customers } from "./Customers";
import { Catalog } from "./Catalog";
import { PriceCalculation } from "./PriceCalculation";
import { Orders } from "./Orders";
import { Transport } from "./Transport";
import { Inventory } from "./Inventory";
import { Production } from "./Production";
import { Brand, Workspace, type WorkspaceSection } from "./Workspace";
import { ThemeToggle } from "./ThemeToggle";
import "./erp.css";
import "./theme.css";

type Organization = { id: string; name: string; role: string; permissions: string[] };
type Session = { authenticated: boolean; username?: string; organizations?: Organization[] };
type Detail = { enabled_modules:string[]; id: string; name: string; plants: { id: string; name: string; timezone?:string }[]; permissions: string[] };

const roles: Record<string, string> = { owner: "Majitel", deputy: "Zástupce", staff: "Zaměstnanec" };

function organizationFromLocation(organizations: Organization[] = []) {
  const preferred = new URLSearchParams(window.location.search).get("organization");
  return organizations.find(org => org.id === preferred)?.id ?? organizations[0]?.id ?? "";
}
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
  const [dispatchRevision, setDispatchRevision] = useState(0);
  const refreshDispatch = useCallback(() => setDispatchRevision(current => current + 1), []);
  async function refresh() {
    const next = await request<Session>("/api/v1/session/");
    setSession(next);
    setSelected(organizationFromLocation(next.organizations));
    setDetail(null);
  }
  function selectOrganization(id: string) {
    const url = new URL(window.location.href);
    url.searchParams.set("organization", id);
    window.history.replaceState(window.history.state, "", url);
    setSelected(id);
  }
  useEffect(() => { refresh().catch(() => setError("Server není dostupný.")); }, []);
  useEffect(() => {
    const onHistory = () => setSelected(organizationFromLocation(session?.organizations));
    window.addEventListener("popstate", onHistory);
    return () => window.removeEventListener("popstate", onHistory);
  }, [session]);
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
  const notifications = <>
    {error && <p className="erp-alert" role="alert">{error}</p>}
    {notice && <p className="erp-notice" role="status">{notice}</p>}
  </>;

  if (!session?.authenticated) {
    return <main className="erp-auth">
      <div className="erp-auth-pane">
        <header className="erp-auth-header"><Brand /><ThemeToggle /></header>
        <div className="erp-auth-content">
          {notifications}
          {!session ? !error && <p role="status">Načítání relace…</p> : inviteMode ?
            <form className="erp-auth-form" onSubmit={acceptInvitation}>
              <h1>Přijmout pozvánku</h1>
              <p>Zadejte jednorázový kód od správce a vytvořte si heslo.</p>
              <label>Kód pozvánky<input autoComplete="off" value={inviteToken} required maxLength={128}
                onChange={event => setInviteToken(event.target.value)} /></label>
              <label>Nové heslo<input type="password" autoComplete="new-password" value={invitePassword} required
                minLength={12} maxLength={256} onChange={event => setInvitePassword(event.target.value)} /></label>
              <label>Potvrzení hesla<input type="password" autoComplete="new-password" value={confirmation} required
                maxLength={256} onChange={event => setConfirmation(event.target.value)} /></label>
              <button className="erp-button-primary" disabled={busy}>Aktivovat účet</button>
              <button className="erp-link-button" type="button" disabled={busy} onClick={() => {
                setInviteMode(false); setError(""); setInviteToken(""); setInvitePassword(""); setConfirmation("");
              }}>Zpět k přihlášení</button>
            </form> : <form className="erp-auth-form" onSubmit={signIn}>
              <h1>Přihlášení</h1>
              <p>Přihlaste se do správy betonárny.</p>
              <label>Uživatelské jméno<input autoComplete="username" value={username} required
                maxLength={150} onChange={event => setUsername(event.target.value)} /></label>
              <label>Heslo<input type="password" autoComplete="current-password" value={password} required
                maxLength={256} onChange={event => setPassword(event.target.value)} /></label>
              <details className="erp-auth-code">
                <summary>Dvoufázové ověření</summary>
                <label>Ověřovací nebo záložní kód<input autoComplete="one-time-code" value={loginCode} maxLength={128}
                  onChange={event => setLoginCode(event.target.value)} /></label>
              </details>
              <button className="erp-button-primary" disabled={busy}>{busy ? "Přihlašování…" : "Přihlásit se"}</button>
              <button className="erp-link-button" type="button" disabled={busy} onClick={() => {
                setInviteMode(true); setError(""); setNotice(""); setPassword(""); setLoginCode("");
              }}>Mám pozvánku</button>
            </form>}
        </div>
      </div>
      <div className="erp-auth-visual" aria-hidden="true">
        <p>Plánování výroby<br />a dopravy betonu</p>
      </div>
    </main>;
  }

  const ready = detail?.id === selected ? detail : null;
  const permits = (permissions: string[]) => !!ready && permissions.every(permission => ready.permissions.includes(permission));
  const has = (modules: string[], permissions: string[]) =>
    !!ready && modules.every(module => ready.enabled_modules.includes(module)) && permits(permissions);
  const canCalculate = has(["crm", "catalog", "pricing"],
    ["crm.view", "crm.terms.view", "catalog.view", "pricing.view", "pricing.calculate"]);
  const canManage = ready?.permissions.some(permission =>
    ["plants.manage", "members.manage", "modules.manage", "audit.view"].includes(permission));
  const sections: WorkspaceSection[] = ready ? [
    { id: "objednavky", label: "Objednávky",
      description: ready.enabled_modules.includes("dispatch") ? "Zakázky a dispečerský plán" : "Zakázky a termíny dodání",
      links: ready.enabled_modules.includes("dispatch") ? [
        { id: "plan", label: "Plán betonárky" },
        { id: "plan/den", label: "Můj den" },
        ...(permits(["orders.planner_notes.view"]) ? [{ id: "plan/poznamky", label: "Poznámky" }] : []),
      ] : undefined,
      view: has(["orders"], ["orders.view"]) && (route =>
        <Orders key={selected} organization={selected} plants={ready.plants} permissions={ready.permissions}
          plannerView={route === "plan" ? "calendar" : route === "plan/den" ? "day" : route === "plan/poznamky" ? "notes" : undefined}
          dispatchEnabled={ready.enabled_modules.includes("dispatch")} canCreate={canCalculate}
          revision={dispatchRevision} onRefresh={refreshDispatch} request={request} />) },
    { id: "doprava", label: "Doprava", description: "Jízdy, řidiči a čerpadla",
      view: has(["transport"], ["transport.view"]) &&
        <Transport key={selected} organization={selected} plants={ready.plants} permissions={ready.permissions}
          revision={dispatchRevision} onRefresh={refreshDispatch} request={request} /> },
    { id: "vyroba", label: "Výroba", description: "Receptury a výrobní úkoly",
      view: has(["production"], ["production.view"]) && (route =>
        <Production key={selected} organization={selected} plants={ready.plants} permissions={ready.permissions}
          modules={ready.enabled_modules} isCurrent={route === "vyroba"} request={request} />) },
    { id: "sklad", label: "Sklad", description: "Materiály a pohyby zásob",
      view: has(["inventory"], ["inventory.view"]) && (route =>
        <Inventory key={selected} organization={selected} plants={ready.plants} permissions={ready.permissions}
          isCurrent={route === "sklad"} request={request} />) },
    { id: "zakaznici", label: "Zákazníci", description: "Adresář, kontakty a provozovny",
      view: has(["crm"], ["crm.view"]) &&
        <Customers key={selected} organization={selected} permissions={ready.permissions} request={request} /> },
    { id: "produkty", label: "Produkty a ceníky", description: "Katalog betonu, materiálů a cen",
      view: has(["catalog"], ["catalog.view"]) &&
        <Catalog key={selected} organization={selected} permissions={ready.permissions} modules={ready.enabled_modules} request={request} /> },
    { id: "kalkulace", label: "Kalkulace", description: "Výpočet ceny zakázky",
      view: canCalculate &&
        <PriceCalculation key={selected} organization={selected} canOverride={permits(["pricing.override"])} request={request} /> },
    { id: "sprava", label: "Správa systému",
      view: canManage && member && <Administration key={selected} id={selected} allowed={ready.permissions}
        plants={ready.plants} owner={member.role === "owner"} request={request} onChanged={refreshDetail} /> },
  ] : [];
  sections.push({ id: "ucet", label: "Můj účet", view: <>
    <AccountSecurity request={request} />
    {!!ready?.permissions.length && <details className="erp-settings-card erp-account-permissions">
      <summary>Moje oprávnění</summary>
      <ul className="erp-permissions-list">
        {ready.permissions.map(permission => <li key={permission}>{permissionLabels[permission] ?? permission}</li>)}
      </ul>
    </details>}
  </> });

  return <Workspace organization={session.organizations && session.organizations.length > 1 ?
    <label className="erp-org-select">Organizace
      <select value={selected} onChange={event => selectOrganization(event.target.value)}>
        {session.organizations.map(org => <option key={org.id} value={org.id}>{org.name}</option>)}
      </select>
    </label> : <strong>{member?.name ?? "Bez přidělené organizace"}</strong>}
    username={session.username ?? ""} role={member && (roles[member.role] ?? member.role)}
    organizationId={ready?.id ?? ""} request={request} onDispatchChange={refreshDispatch}
    sections={sections.filter(section => section.view)} plants={ready?.plants}
    canAddPlant={permits(["plants.manage"])} canManageModules={permits(["modules.manage"])}
    notices={<>{notifications}{detailError && <p className="erp-alert" role="alert">{detailError}</p>}</>}
    loading={!!selected && !ready && !detailError} busy={busy} signOut={signOut} />;
}
createRoot(document.getElementById("root")!).render(<App />);
