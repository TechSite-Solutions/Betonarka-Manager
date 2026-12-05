import { useState } from "react";

const themeKey = "betonarka-erp-theme";

function savedTheme() {
  try {
    return localStorage.getItem(themeKey) === "dark" ? "dark" : "light";
  } catch {
    return "light";
  }
}

document.documentElement.dataset.theme = savedTheme();

export function ThemeToggle() {
  const [dark, setDark] = useState(() => document.documentElement.dataset.theme === "dark");

  function toggle() {
    const next = dark ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    setDark(next === "dark");
    try {
      localStorage.setItem(themeKey, next);
    } catch {
      // The selected theme remains active in this tab when storage is disabled.
    }
  }

  return <button type="button" className="erp-button erp-theme-toggle" aria-pressed={dark} onClick={toggle}>
    <span aria-hidden="true">{dark ? "☀" : "☾"}</span> Tmavý režim
  </button>;
}
