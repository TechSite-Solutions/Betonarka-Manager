import { useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { Administration } from "./Administration";

type Organization = { id: string; name: string; role: string; permissions: string[] };
type Session = { authenticated: boolean; username?: string; organizations?: Organization[] };
type Detail = { id: string; name: string; plants: { id: string; name: string }[]; permissions: string[] };

const roles: Record<string, string> = { owner: "Majitel", deputy: "Zástupce", staff: "Zaměstnanec" };
const permissionLabels: Record<string, string> = {
  "plants.manage": "Správa betonáren", "members.manage": "Správa členů",
  "modules.manage": "Správa modulů", "audit.view": "Zobrazení auditu",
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
      await request("/api/v1/session/login/", { username, password });
      setPassword("");
      await refresh();
    } catch { setError("Přihlášení se nezdařilo. Ověřte údaje a připojení."); }
    finally { setBusy(false); }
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
  return <main style={{maxWidth: 960, margin: "4rem auto", padding: "1rem", fontFamily: "system-ui, sans-serif"}}>
    <h1>Betonarka-Manager ERP</h1>
    <p>Vývojová verze · Jádro systému</p>
    {error && <p role="alert">{error}</p>}
    {!session ? <p role="status">Načítání relace…</p> : !session.authenticated ?
      <form onSubmit={signIn} style={{display: "grid", gap: 12, maxWidth: 400}}>
        <h2>Přihlášení</h2>
        <label>Uživatelské jméno<input style={{display:"block", width:"100%"}} autoComplete="username" value={username} required onChange={e => setUsername(e.target.value)}/></label>
        <label>Heslo<input style={{display:"block", width:"100%"}} type="password" autoComplete="current-password" value={password} required onChange={e => setPassword(e.target.value)}/></label>
        <button disabled={busy}>Přihlásit se</button>
      </form> : <>
        <p>Přihlášený uživatel: <strong>{session.username}</strong></p>
        <button disabled={busy} onClick={signOut}>Odhlásit se</button>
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
        {detail && detail.id === selected && member && detail.permissions.length > 0 && <Administration key={selected} id={selected} allowed={detail.permissions} owner={member.role === "owner"} request={request} onChanged={refreshDetail}/>}
      </>}
    <hr/>
    <p>Vývojová verze. Obchodní moduly zatím nejsou implementovány. Nevkládejte skutečné údaje zákazníků.</p>
  </main>;
}
createRoot(document.getElementById("root")!).render(<App />);
