import React, { useEffect, useState } from "react";
import { Moon, Sun } from "lucide-react";

const THEME_STORAGE_KEY = "smartkhata_theme_v1";

export function getInitialTheme() {
  if (typeof window === "undefined") return "dark";
  try {
    const saved = localStorage.getItem(THEME_STORAGE_KEY);
    if (saved === "light" || saved === "dark") return saved;
  } catch {
    // ignore storage errors
  }
  return "dark";
}

export function applyTheme(theme) {
  const next = theme === "light" ? "light" : "dark";
  if (typeof document !== "undefined") {
    document.documentElement.setAttribute("data-theme", next);
  }
  try {
    localStorage.setItem(THEME_STORAGE_KEY, next);
  } catch {
    // ignore storage errors
  }
  return next;
}

export function useTheme() {
  const [theme, setTheme] = useState(getInitialTheme);

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  const toggleTheme = () => setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  return { theme, setTheme, toggleTheme };
}

/**
 * Compact Sun/Moon toggle button used on both the Intro Page navbar and Inside App topbar.
 */
export function ThemeToggle({ theme, onToggle, compact = false }) {
  const isLight = theme === "light";
  return (
    <button
      type="button"
      className={`sk-theme-toggle ${isLight ? "is-light" : "is-dark"} ${compact ? "is-compact" : ""}`}
      onClick={onToggle}
      aria-label={isLight ? "Switch to dark theme" : "Switch to light theme"}
      title={isLight ? "Switch to Obsidian Gold (Dark)" : "Switch to Ivory Gold (Light)"}
    >
      <span className="sk-theme-toggle-icon" aria-hidden="true">
        {isLight ? <Moon size={15} /> : <Sun size={15} />}
      </span>
      {!compact && <span className="sk-theme-toggle-label">{isLight ? "Dark" : "Light"}</span>}
    </button>
  );
}
