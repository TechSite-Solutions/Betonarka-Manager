import { useEffect, useState, type ReactNode } from "react";
import { ThemeToggle } from "./ThemeToggle";
import {useWorkspaceActivity} from "./workspaceActivity";

type Plant = { id: string; name: string };
type NavigationLink = { id: string; label: string };
export type WorkspaceSection = NavigationLink & {
  description?: string;
  links?: NavigationLink[];
  view: ReactNode | ((route: string) => ReactNode);
};
type WorkspaceProps = {
  organization: ReactNode;
  organizationId:string;
  request:<T>(url:string)=>Promise<T>;
  onDispatchChange:()=>void;
  username: string;
  role?: string;
  sections: WorkspaceSection[];
  plants?: Plant[];
  canAddPlant: boolean;
  canManageModules: boolean;
  notices: ReactNode;
  loading: boolean;
  signOut: () => void;
  busy: boolean;
};

export function Brand() {
  return <div className="erp-brand">
    <span className="erp-brand-mark" aria-hidden="true">B</span>
    <span>Betonarka<span className="erp-brand-accent"> Manager</span></span>
  </div>;
}

function readLocation() {
  return window.location.hash.slice(1).split("/");
}

export function Workspace({
  organization, organizationId, request, onDispatchChange, username, role, sections, plants, canAddPlant, canManageModules, notices, loading, signOut, busy,
}: WorkspaceProps) {
  const [location, setLocation] = useState(readLocation);
  const [requested, target] = location;
  const modules = sections.filter(item => item.description);
  const navigation = modules.flatMap(item => item.links?.length
    ? [item.links[0], item, ...item.links.slice(1)] : [item]);
  const hasPlanner = navigation.some(item => item.id === "plan");
  const shortcut = target ? requested + "/" + target : requested;
  const active = navigation.some(item => item.id === shortcut) ? shortcut
    : sections.some(item => item.id === requested) ? requested
    : (!requested && hasPlanner) ? "plan" : "prehled";
  const activitySection = hasPlanner && (active.startsWith("plan") || active==="objednavky") ? "plan" : active;
  const activity = useWorkspaceActivity({organizationId,username,section:activitySection,request,onDispatchChange});

  useEffect(() => {
    const read = () => setLocation(readLocation());
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  useEffect(() => {
    const focusTarget = active === "sprava"
      ? (target === "betonarny" ? "erp-betonarny" : target === "moduly" ? "erp-moduly" : "")
      : "";
    const destination = focusTarget ? document.getElementById(focusTarget) : null;
    if (destination) {
      destination.scrollIntoView({ block: "start" });
      destination.focus({ preventScroll: true });
    } else {
      window.scrollTo(0, 0);
    }
  }, [active, target]);

  function navLink(id: string, label: string) {
    const count = activity[id] ?? 0;
    return <a key={id} href={"#" + id} aria-current={active === id ? "page" : undefined}>
      {label}{count>0 && <span className="erp-nav-unread"> ({count})</span>}
    </a>;
  }

  const setup = plants && ((!plants.length && canAddPlant) || (!modules.length && canManageModules));

  const account = <div className="erp-user">
    <div className="erp-user-initial" aria-hidden="true">{username.charAt(0).toUpperCase()}</div>
    <div className="erp-user-name"><strong>{username}</strong>{role && <small>{role}</small>}</div>
    <button type="button" className="erp-signout" disabled={busy} onClick={signOut}>Odhlásit se</button>
  </div>;

  return <div className="erp-layout">
    <aside className="erp-sidebar">
      <a className="erp-home" href={hasPlanner ? "#plan" : "#prehled"}
        aria-label={hasPlanner ? "Betonárka, plán betonárky" : "Betonárka, přehled"}>
        <div className="erp-brand"><span className="erp-brand-mark" aria-hidden="true">✦</span>Betonárka</div>
      </a>
      <nav className="erp-nav" aria-label="Hlavní navigace">
        {navigation.length > 0 && <div className="erp-nav-group">{navigation.map(item => navLink(item.id, item.label))}</div>}
        <div className="erp-nav-group">
          {navLink("prehled", "Přehled")}
          {sections.filter(item => !item.description).map(item => navLink(item.id, item.label))}
        </div>
      </nav>
      <div className="erp-sidebar-account"><div className="erp-org">{organization}</div>{account}</div>
    </aside>
    <div className="erp-workspace">
      <main className="erp-main">
        <header className="erp-topbar"><ThemeToggle /></header>
        {notices}
        {loading && <p role="status">Načítání organizace…</p>}
        <section className="erp-overview workspace-view" hidden={active !== "prehled"}>
          <h1>Přehled</h1>
          {setup && <section className="erp-setup">
            <div>
              <h2>{plants.length ? "Zapněte provozní moduly" : "Založte první betonárnu"}</h2>
              <p>{plants.length
                ? "Ve správě modulů zapněte podle potřeby zákazníky, katalog, objednávky a dopravu."
                : "Přidejte provozovnu, pro kterou budete plánovat objednávky a jízdy. Poté zapněte moduly, které potřebujete."}</p>
            </div>
            {canAddPlant && plants.length === 0
              ? <a className="erp-button erp-button-primary" href="#sprava/betonarny">Přidat betonárnu</a>
              : <a className="erp-button erp-button-primary" href="#sprava/moduly">Otevřít správu modulů</a>}
          </section>}
          {plants && <div className="erp-overview-grid">
            <section className="erp-overview-card">
              <h2>Betonárny <span className="erp-count">{plants.length}</span></h2>
              {plants.length
                ? <ul className="erp-simple-list">{plants.map(plant => <li key={plant.id}>{plant.name}</li>)}</ul>
                : <p>Zatím tu nejsou žádné betonárny.</p>}
              {canAddPlant && <a className="erp-text-link" href="#sprava/betonarny">Správa betonáren <span aria-hidden="true">→</span></a>}
            </section>
            <section className="erp-overview-card">
              <h2>Provozní moduly <span className="erp-count">{modules.length}</span></h2>
              {modules.length
                ? <ul className="erp-module-links">{modules.map(item => <li key={item.id}>
                    <a href={"#" + item.id}><span><strong>{item.label}</strong><small>{item.description}</small></span><span aria-hidden="true">→</span></a>
                  </li>)}</ul>
                : <p>Zatím nemáte dostupné žádné provozní moduly.</p>}
              {canManageModules && <a className="erp-text-link" href="#sprava/moduly">Správa modulů <span aria-hidden="true">→</span></a>}
            </section>
          </div>}
        </section>
        {sections.map(item => <div key={item.id} className="workspace-view"
          hidden={active !== item.id && !item.links?.some(link => link.id === active)}>
          {typeof item.view === "function" ? item.view(active) : item.view}
        </div>)}
      </main>
    </div>
  </div>;
}
