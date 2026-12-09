import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { C, ease, fade, grotesk, inter, pop } from "./theme";

export const Background: React.FC<{ glow?: string; glowX?: number; glowY?: number }> = ({
  glow = C.accent,
  glowX = 50,
  glowY = 40,
}) => {
  const frame = useCurrentFrame();
  const drift = (frame * 0.4) % 80;
  return (
    <AbsoluteFill style={{ background: C.bg }}>
      <AbsoluteFill
        style={{
          backgroundImage: `linear-gradient(${C.line}55 1px, transparent 1px), linear-gradient(90deg, ${C.line}55 1px, transparent 1px)`,
          backgroundSize: "80px 80px",
          backgroundPosition: `0 ${drift}px`,
          maskImage: "radial-gradient(ellipse at center, black 20%, transparent 75%)",
          WebkitMaskImage: "radial-gradient(ellipse at center, black 20%, transparent 75%)",
          opacity: 0.6,
        }}
      />
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at ${glowX}% ${glowY}%, ${glow}22 0%, transparent 45%)`,
        }}
      />
    </AbsoluteFill>
  );
};

/** Titular cinético: cada palabra entra con un pequeño rebote, escalonada. */
export const Kinetic: React.FC<{
  text: string;
  start: number;
  end?: number;
  size?: number;
  color?: string;
  highlight?: string[];
  align?: "left" | "center";
  stagger?: number;
  style?: React.CSSProperties;
}> = ({ text, start, end, size = 96, color = C.text, highlight = [], align = "center", stagger = 3, style }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame < start || (end !== undefined && frame >= end + 8)) return null;
  const out = end !== undefined ? fade(frame, end, 8, 1, 0) : 1;
  const lines = text.split("\n");
  let idx = 0;
  return (
    <div
      style={{
        fontFamily: grotesk,
        fontWeight: 700,
        fontSize: size,
        lineHeight: 1.05,
        letterSpacing: -size * 0.03,
        color,
        textAlign: align,
        opacity: out,
        transform: `translateY(${(1 - out) * -20}px)`,
        ...style,
      }}
    >
      {lines.map((line, li) => (
        <div key={li} style={{ display: "flex", flexWrap: "wrap", justifyContent: align === "center" ? "center" : "flex-start", gap: `0 ${size * 0.26}px` }}>
          {line.split(" ").map((w, wi) => {
            const p = pop(frame, fps, start + idx++ * stagger, 12, 0.5);
            const clean = w.replace(/[.,¿?]/g, "");
            const hl = highlight.includes(clean);
            return (
              <span
                key={wi}
                style={{
                  display: "inline-block",
                  transform: `translateY(${(1 - p) * size * 0.6}px) scale(${0.8 + 0.2 * p})`,
                  opacity: Math.min(1, p * 1.4),
                  color: hl ? C.accent : undefined,
                }}
              >
                {w}
              </span>
            );
          })}
        </div>
      ))}
    </div>
  );
};

/** Línea de pulso (electrocardiograma) que se dibuja. */
export const PulseLine: React.FC<{ progress: number; width?: number; color?: string; stroke?: number }> = ({
  progress,
  width = 220,
  color = C.accent,
  stroke = 10,
}) => {
  const d = "M0 50 L70 50 L90 50 L105 15 L125 88 L142 30 L156 62 L168 50 L240 50";
  const len = 420;
  return (
    <svg width={width} height={width * 0.42} viewBox="0 0 240 100" style={{ overflow: "visible" }}>
      <path
        d={d}
        fill="none"
        stroke={color}
        strokeWidth={stroke}
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeDasharray={len}
        strokeDashoffset={len * (1 - progress)}
        style={{ filter: `drop-shadow(0 0 12px ${color}aa)` }}
      />
    </svg>
  );
};

export const Logo: React.FC<{ start: number; size?: number }> = ({ start, size = 120 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const p = pop(frame, fps, start, 14);
  const line = ease(frame, [start, start + 22], [0, 1]);
  return (
    <div style={{ display: "flex", alignItems: "center", gap: size * 0.3, transform: `scale(${0.85 + 0.15 * p})`, opacity: Math.min(1, p * 1.5) }}>
      <div
        style={{
          width: size * 1.15,
          height: size * 1.15,
          borderRadius: size * 0.3,
          background: `linear-gradient(145deg, ${C.panel2}, ${C.bg2})`,
          border: `2px solid ${C.accent}66`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          boxShadow: `0 0 60px ${C.accent}33`,
        }}
      >
        <PulseLine progress={line} width={size * 0.85} stroke={12} />
      </div>
      <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: size * 0.82, color: C.text, letterSpacing: -size * 0.03 }}>
        Taller <span style={{ color: C.accent }}>Pulso</span>
      </div>
    </div>
  );
};

export const Phone: React.FC<{ children: React.ReactNode; style?: React.CSSProperties; title?: string }> = ({
  children,
  style,
  title = "Taller Pulso",
}) => (
  <div
    style={{
      width: 560,
      height: 1000,
      borderRadius: 64,
      background: "#05080B",
      border: `3px solid ${C.line}`,
      padding: 16,
      boxShadow: `0 40px 120px #000a, 0 0 0 10px #0d131a`,
      ...style,
    }}
  >
    <div style={{ width: "100%", height: "100%", borderRadius: 50, overflow: "hidden", background: C.bg2, display: "flex", flexDirection: "column" }}>
      <div
        style={{
          height: 128,
          background: C.panel,
          borderBottom: `1px solid ${C.line}`,
          display: "flex",
          alignItems: "flex-end",
          padding: "0 28px 20px",
          gap: 18,
        }}
      >
        <div style={{ width: 58, height: 58, borderRadius: 29, background: C.panel2, border: `2px solid ${C.accent}88`, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <PulseLine progress={1} width={40} stroke={14} />
        </div>
        <div style={{ fontFamily: inter }}>
          <div style={{ color: C.text, fontWeight: 700, fontSize: 26 }}>{title}</div>
          <div style={{ color: C.accent, fontSize: 19 }}>en línea</div>
        </div>
      </div>
      <div style={{ flex: 1, padding: "24px 22px", display: "flex", flexDirection: "column", justifyContent: "flex-end", gap: 16, overflow: "hidden" }}>
        {children}
      </div>
    </div>
  </div>
);

export const Bubble: React.FC<{ from: "me" | "bot"; at: number; children: React.ReactNode; width?: number | string }> = ({
  from,
  at,
  children,
  width,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (frame < at) return null;
  const p = pop(frame, fps, at, 14, 0.5);
  const me = from === "me";
  return (
    <div
      style={{
        alignSelf: me ? "flex-end" : "flex-start",
        maxWidth: "86%",
        width,
        background: me ? C.accentDim : C.panel2,
        color: C.text,
        fontFamily: inter,
        fontSize: 25,
        lineHeight: 1.35,
        padding: "16px 20px",
        borderRadius: 26,
        borderBottomRightRadius: me ? 6 : 26,
        borderBottomLeftRadius: me ? 26 : 6,
        transform: `translateY(${(1 - p) * 40}px) scale(${0.9 + 0.1 * p})`,
        transformOrigin: me ? "bottom right" : "bottom left",
        opacity: Math.min(1, p * 1.5),
      }}
    >
      {children}
    </div>
  );
};

export const Typing: React.FC<{ from: number; to: number }> = ({ from, to }) => {
  const frame = useCurrentFrame();
  if (frame < from || frame >= to) return null;
  return (
    <div style={{ alignSelf: "flex-start", background: C.panel2, borderRadius: 24, padding: "18px 22px", display: "flex", gap: 8 }}>
      {[0, 1, 2].map((i) => (
        <div
          key={i}
          style={{
            width: 12,
            height: 12,
            borderRadius: 6,
            background: C.muted,
            opacity: interpolate(Math.sin((frame - from) / 3 - i), [-1, 1], [0.3, 1]),
          }}
        />
      ))}
    </div>
  );
};

export const Browser: React.FC<{ url: string; children: React.ReactNode; style?: React.CSSProperties }> = ({ url, children, style }) => (
  <div
    style={{
      width: 1500,
      height: 860,
      borderRadius: 24,
      overflow: "hidden",
      background: C.bg2,
      border: `2px solid ${C.line}`,
      boxShadow: "0 40px 120px #000b",
      display: "flex",
      flexDirection: "column",
      ...style,
    }}
  >
    <div style={{ height: 60, background: C.panel, display: "flex", alignItems: "center", padding: "0 24px", gap: 12, borderBottom: `1px solid ${C.line}` }}>
      {[C.red, C.amber, C.accent].map((c) => (
        <div key={c} style={{ width: 16, height: 16, borderRadius: 8, background: c, opacity: 0.8 }} />
      ))}
      <div
        style={{
          marginLeft: 24,
          flex: 1,
          maxWidth: 640,
          height: 36,
          borderRadius: 18,
          background: C.bg2,
          color: C.muted,
          fontFamily: inter,
          fontSize: 18,
          display: "flex",
          alignItems: "center",
          padding: "0 20px",
        }}
      >
        {url}
      </div>
    </div>
    <div style={{ flex: 1, display: "flex", minHeight: 0 }}>
      <div style={{ width: 230, background: C.panel, borderRight: `1px solid ${C.line}`, padding: "28px 22px", display: "flex", flexDirection: "column", gap: 10 }}>
        <div style={{ marginBottom: 18, display: "flex", alignItems: "center", gap: 10, fontFamily: grotesk, fontWeight: 700, fontSize: 24, color: C.text }}>
          <PulseLine progress={1} width={42} stroke={14} /> Pulso
        </div>
        {["Inicio", "Presupuestos", "Vehículos", "Repuestos", "Indicadores"].map((l) => (
          <div key={l} style={{ fontFamily: inter, fontSize: 19, color: C.muted, padding: "10px 12px", borderRadius: 10 }}>
            {l}
          </div>
        ))}
      </div>
      <div style={{ flex: 1, padding: 36, position: "relative", minWidth: 0 }}>{children}</div>
    </div>
  </div>
);

export const Pill: React.FC<{ color: string; children: React.ReactNode; style?: React.CSSProperties }> = ({ color, children, style }) => (
  <span
    style={{
      display: "inline-flex",
      alignItems: "center",
      gap: 8,
      padding: "6px 16px",
      borderRadius: 999,
      fontFamily: inter,
      fontWeight: 600,
      fontSize: 18,
      color,
      background: color + "1f",
      border: `1.5px solid ${color}66`,
      ...style,
    }}
  >
    {children}
  </span>
);
