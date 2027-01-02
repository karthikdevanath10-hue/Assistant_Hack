import React, { useEffect, useRef } from "react";

/**
 * GoldWaveBackground — Lightweight 60fps 3D moving particle wave & gold neural mesh.
 * Combines a perspective-projected flowing golden dot ribbon with drifting
 * constellation lines reacting softly to the cursor. Zero external dependencies.
 */
export function GoldWaveBackground({ theme = "dark" }) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    const ctx = canvas.getContext("2d");
    if (!ctx) return undefined;

    let rafId = 0;
    let width = 0;
    let height = 0;
    let dpr = 1;
    const mouse = { x: 0.5, y: 0.45, tx: 0.5, ty: 0.45 };

    // Neural constellation nodes in normalized space
    const nodeCount = 42;
    const nodes = Array.from({ length: nodeCount }, (_, i) => ({
      x: (Math.sin(i * 12.9898) * 43758.5453) % 1,
      y: (Math.cos(i * 78.233) * 19283.421) % 1,
      vx: (((i * 37) % 100) / 100 - 0.5) * 0.0011,
      vy: (((i * 53) % 100) / 100 - 0.5) * 0.00085,
      r: 1.5 + ((i * 19) % 10) * 0.18,
    })).map((n) => ({
      ...n,
      x: Math.abs(n.x),
      y: Math.abs(n.y),
    }));

    function resize() {
      dpr = Math.min(window.devicePixelRatio || 1, 1.75);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = Math.floor(width * dpr);
      canvas.height = Math.floor(height * dpr);
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function onMouseMove(e) {
      mouse.tx = e.clientX / Math.max(1, width);
      mouse.ty = e.clientY / Math.max(1, height);
    }

    resize();
    window.addEventListener("resize", resize, { passive: true });
    window.addEventListener("mousemove", onMouseMove, { passive: true });

    let t = 0;

    function drawFrame() {
      const isLight = theme === "light";
      mouse.x += (mouse.tx - mouse.x) * 0.04;
      mouse.y += (mouse.ty - mouse.y) * 0.04;

      ctx.clearRect(0, 0, width, height);

      // Soft cursor-following gold spotlight aura
      const mx = mouse.x * width;
      const my = mouse.y * height;
      const aura = ctx.createRadialGradient(mx, my, 10, mx, my, Math.max(width, height) * 0.34);
      if (isLight) {
        aura.addColorStop(0, "rgba(184, 134, 24, 0.20)");
        aura.addColorStop(1, "rgba(184, 134, 24, 0)");
      } else {
        aura.addColorStop(0, "rgba(236, 203, 113, 0.10)");
        aura.addColorStop(1, "rgba(212, 168, 67, 0)");
      }
      ctx.fillStyle = aura;
      ctx.fillRect(0, 0, width, height);

      // 1) 3D Perspective-Projected Flowing Gold Particle Wave
      const cols = width < 720 ? 30 : 48;
      const rows = width < 720 ? 12 : 16;
      const baseLineY = height * 0.62;
      const tiltX = (mouse.x - 0.5) * 110;
      const tiltY = (mouse.y - 0.5) * 44;

      for (let rz = 0; rz < rows; rz += 1) {
        const zNorm = rz / (rows - 1); // 0 = near, 1 = far
        const depth = 0.34 + (1 - zNorm) * 0.96;
        const rowAlpha = isLight ? (0.34 + (1 - zNorm) * 0.52) : (0.28 + (1 - zNorm) * 0.58);

        ctx.beginPath();
        for (let cx = 0; cx < cols; cx += 1) {
          const xNorm = cx / (cols - 1);
          const worldX = (xNorm - 0.5) * width * 1.32;
          const wave =
            Math.sin(xNorm * 5.6 + t * 1.2 + rz * 0.44) * 54 +
            Math.cos(xNorm * 9.2 - t * 0.9 + rz * 0.3) * 26;
          const px = width * 0.5 + worldX * depth + tiltX * zNorm;
          const py = baseLineY - zNorm * (height * 0.34) + wave * depth + tiltY * zNorm;

          if (cx === 0) ctx.moveTo(px, py);
          else ctx.lineTo(px, py);

          // Luminous gold particle dot at grid vertex
          const dotRadius = (1.5 + (1 - zNorm) * 2.1) * (0.85 + 0.25 * Math.sin(cx + t * 2 + rz));
          ctx.fillStyle = isLight
            ? `rgba(146, 102, 16, ${rowAlpha.toFixed(3)})`
            : `rgba(255, 224, 130, ${rowAlpha.toFixed(3)})`;
          ctx.fillRect(px - dotRadius * 0.5, py - dotRadius * 0.5, dotRadius, dotRadius);
        }
        ctx.strokeStyle = isLight
          ? `rgba(168, 118, 22, ${(rowAlpha * 0.56).toFixed(3)})`
          : `rgba(236, 198, 98, ${(rowAlpha * 0.42).toFixed(3)})`;
        ctx.lineWidth = isLight ? 1.15 : 1.05;
        ctx.stroke();
      }

      // 2) Neural Constellation Network (drifting connected gold dots)
      const maxDist = width < 720 ? 115 : 155;
      for (let i = 0; i < nodes.length; i += 1) {
        const a = nodes[i];
        a.x += a.vx;
        a.y += a.vy;
        if (a.x < 0 || a.x > 1) a.vx *= -1;
        if (a.y < 0 || a.y > 1) a.vy *= -1;
        const ax = a.x * width;
        const ay = a.y * height;

        for (let j = i + 1; j < nodes.length; j += 1) {
          const b = nodes[j];
          const bx = b.x * width;
          const by = b.y * height;
          const dx = ax - bx;
          const dy = ay - by;
          const dist = Math.hypot(dx, dy);
          if (dist < maxDist) {
            const lineAlpha = (1 - dist / maxDist) * (isLight ? 0.42 : 0.38);
            ctx.beginPath();
            ctx.moveTo(ax, ay);
            ctx.lineTo(bx, by);
            ctx.strokeStyle = isLight
              ? `rgba(146, 102, 16, ${lineAlpha.toFixed(3)})`
              : `rgba(248, 214, 120, ${lineAlpha.toFixed(3)})`;
            ctx.lineWidth = isLight ? 1.15 : 1.05;
            ctx.stroke();
          }
        }

        ctx.beginPath();
        ctx.arc(ax, ay, a.r + 0.5, 0, Math.PI * 2);
        ctx.fillStyle = isLight
          ? "rgba(146, 102, 16, 0.85)"
          : "rgba(255, 224, 130, 0.78)";
        ctx.fill();
      }

      t += 0.022;
      rafId = window.requestAnimationFrame(drawFrame);
    }

    drawFrame();

    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("mousemove", onMouseMove);
    };
  }, [theme]);

  return (
    <canvas
      ref={canvasRef}
      className="sk-gold-wave-canvas"
      aria-hidden="true"
    />
  );
}
