import React, { useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Sparkles, X } from "lucide-react";

/**
 * OrbitArcMenu — Reusable 220-degree orbital arc radial navigation menu.
 *
 * Opens a self-drawing glowing gold SVG orbit ring with staggered floating
 * glassmorphism buttons around a central hub. Supports Escape, click-outside,
 * keyboard focus, active states, and responsive mobile fallback.
 */
export function OrbitArcMenu({
  triggerLabel = "Workspace Explorer",
  hubTitle = "SMART",
  items = [],
  activeId = "",
  radius = 126,
  arcDegrees = 220,
  startAngleDeg = -200,
  triggerIcon: TriggerIcon = Sparkles,
  className = "",
}) {
  const [isOpen, setIsOpen] = useState(false);

  useEffect(() => {
    if (!isOpen) return undefined;
    const onKeyDown = (e) => {
      if (e.key === "Escape") setIsOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isOpen]);

  const count = items.length;
  const stepDeg = count > 1 ? arcDegrees / (count - 1) : 0;

  return (
    <div className={`sk-orbit-wrap ${isOpen ? "is-open" : ""} ${className}`}>
      {/* Trigger Button */}
      <button
        type="button"
        className={`sk-orbit-trigger ${isOpen ? "is-open" : ""}`}
        onClick={() => setIsOpen((v) => !v)}
        aria-expanded={isOpen}
        aria-label={triggerLabel}
        title={isOpen ? `Close ${triggerLabel}` : `Open ${triggerLabel}`}
      >
        <span className="sk-orbit-trigger-icon" aria-hidden="true">
          <TriggerIcon size={15} />
        </span>
        <span className="sk-orbit-trigger-label">{triggerLabel}</span>
      </button>

      {/* Orbital Overlay Portal — rendered in document.body to escape backdrop-filter stacking contexts */}
      {isOpen &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            className="sk-orbit-backdrop"
            onClick={() => setIsOpen(false)}
            role="dialog"
            aria-modal="true"
            aria-label={triggerLabel}
          >
            <div
              className="sk-orbit-stage"
              onClick={(e) => e.stopPropagation()}
            >
              {/* Self-Drawing Glowing Gold Orbital Ring */}
              <svg
                className="sk-orbit-svg"
                viewBox="-170 -170 340 340"
                aria-hidden="true"
              >
                <defs>
                  <linearGradient id="skOrbitGold" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#ffd978" />
                    <stop offset="50%" stopColor="#d9ae45" />
                    <stop offset="100%" stopColor="#9f761d" />
                  </linearGradient>
                </defs>
                <circle
                  cx="0"
                  cy="0"
                  r={radius}
                  className="sk-orbit-ring-bg"
                />
                <circle
                  cx="0"
                  cy="0"
                  r={radius}
                  className="sk-orbit-ring-draw"
                  stroke="url(#skOrbitGold)"
                />
                <circle
                  cx="0"
                  cy="0"
                  r={radius + 14}
                  className="sk-orbit-ring-outer"
                />
              </svg>

              {/* Central Gold Hub Close Button */}
              <button
                type="button"
                className="sk-orbit-hub"
                onClick={() => setIsOpen(false)}
                aria-label={`Close ${triggerLabel}`}
                title="Close (Esc)"
              >
                <span className="sk-orbit-hub-title">{hubTitle}</span>
                <span className="sk-orbit-hub-close">
                  <X size={16} />
                </span>
              </button>

              {/* Orbiting Glassmorphism Action Nodes */}
              <nav className="sk-orbit-nodes" aria-label={`${triggerLabel} options`}>
                {items.map((item, idx) => {
                  const Icon = item.icon;
                  const angleDeg = startAngleDeg + idx * stepDeg;
                  const rad = (angleDeg * Math.PI) / 180;
                  const tx = Math.cos(rad) * radius;
                  const ty = Math.sin(rad) * radius;
                  const isActive = item.id === activeId;

                  return (
                    <button
                      key={item.id}
                      type="button"
                      className={`sk-orbit-node ${isActive ? "is-active" : ""}`}
                      style={{
                        "--tx": `${tx.toFixed(1)}px`,
                        "--ty": `${ty.toFixed(1)}px`,
                        "--delay": `${idx * 48}ms`,
                      }}
                      onClick={() => {
                        setIsOpen(false);
                        item.action?.();
                      }}
                      title={item.label}
                      aria-label={item.label}
                    >
                      <span className="sk-orbit-node-icon">
                        <Icon size={19} />
                      </span>
                      <span className="sk-orbit-node-label">{item.label}</span>
                    </button>
                  );
                })}
              </nav>

              <div className="sk-orbit-hint">
                Click any node to navigate · Press <kbd>Esc</kbd> to close
              </div>
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}
