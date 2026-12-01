import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

function App() {
  const [status, setStatus] = useState("Ověřuji připojení…");
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/health/", { signal: controller.signal })
      .then(async response => {
        if (!response.ok || (await response.json()).status !== "ok") {
          throw new Error("unavailable");
        }
        setStatus("Server a databáze jsou dostupné.");
      })
      .catch(() => {
        if (!controller.signal.aborted) setStatus("Server nebo databáze nejsou dostupné.");
      });
    return () => controller.abort();
  }, []);
  return <main style={{maxWidth: 720, margin: "4rem auto", padding: "1rem", fontFamily: "system-ui, sans-serif"}}>
    <h1>Betonarka-Manager ERP</h1>
    <p>Vývojová verze · Základ systému</p>
    <p role="status">{status}</p>
    <p>Obchodní moduly a přihlášení zatím nejsou implementovány.</p>
    <p>Nevkládejte skutečné údaje zákazníků.</p>
  </main>;
}

createRoot(document.getElementById("root")!).render(<App />);
