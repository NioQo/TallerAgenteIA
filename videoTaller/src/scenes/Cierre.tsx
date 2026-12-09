import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { Background, Logo, PulseLine } from "../components";
import { C, ease, fade, grotesk, inter, pop } from "../theme";

const Mini: React.FC<{ icon: React.ReactNode; label: string; color: string }> = ({ icon, label, color }) => (
  <div
    style={{
      width: 380,
      height: 400,
      borderRadius: 36,
      background: `linear-gradient(160deg, ${C.panel2}, ${C.panel})`,
      border: `2px solid ${color}66`,
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      justifyContent: "center",
      gap: 34,
      boxShadow: "0 30px 90px #000a",
    }}
  >
    <div style={{ height: 170, display: "flex", alignItems: "center" }}>{icon}</div>
    <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: 48, color: C.text }}>{label}</div>
  </div>
);

const ChatIcon = () => (
  <div style={{ display: "flex", flexDirection: "column", gap: 12, width: 200 }}>
    <div style={{ alignSelf: "flex-start", width: 140, height: 44, borderRadius: 22, background: C.panel2, border: `2px solid ${C.line}` }} />
    <div style={{ alignSelf: "flex-end", width: 160, height: 44, borderRadius: 22, background: C.accentDim }} />
    <div style={{ alignSelf: "flex-start", width: 110, height: 44, borderRadius: 22, background: C.panel2, border: `2px solid ${C.line}` }} />
  </div>
);
const PdfIcon = () => (
  <div style={{ width: 128, height: 166, background: "#fff", borderRadius: 10, padding: 18, display: "flex", flexDirection: "column", gap: 10 }}>
    <div style={{ height: 8, background: C.accent, borderRadius: 4 }} />
    {[1, 0.7, 0.85, 0.6].map((w, i) => (
      <div key={i} style={{ height: 8, width: `${w * 100}%`, background: "#c9ced6", borderRadius: 4 }} />
    ))}
    <div style={{ marginTop: "auto", alignSelf: "flex-end", fontFamily: inter, fontWeight: 800, fontSize: 18, color: C.ink }}>PDF</div>
  </div>
);
const ChartIcon = () => (
  <div style={{ display: "flex", alignItems: "flex-end", gap: 14, height: 160 }}>
    {[0.45, 0.6, 0.5, 0.8, 1].map((h, i) => (
      <div key={i} style={{ width: 30, height: 160 * h, borderRadius: 8, background: i === 4 ? C.accent : C.accent + "66" }} />
    ))}
  </div>
);

export const Cierre: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const cards = [
    { icon: <ChatIcon />, label: "Presupuestás", color: C.accent, x: -460 },
    { icon: <PdfIcon />, label: "Compartís", color: C.blue, x: 0 },
    { icon: <ChartIcon />, label: "Decidís", color: C.amber, x: 460 },
  ];
  // El golpe más fuerte de la pista (≈ 46 s) cae en el frame 90 de esta escena: aparece el logo.
  const merge = ease(frame, [70, 90], [0, 1]);
  const black = fade(frame, 192, 18);
  return (
    <AbsoluteFill>
      <Background glow={C.accent} glowY={50} />
      {merge < 1 &&
        cards.map((c, i) => {
          const p = pop(frame, fps, 4 + i * 13, 12, 0.6);
          return (
            <AbsoluteFill key={c.label} style={{ alignItems: "center", justifyContent: "center" }}>
              <div
                style={{
                  transform: `translate(${c.x * (1 - merge)}px, ${(1 - p) * 500}px) scale(${(0.85 + 0.15 * p) * (1 - merge * 0.8)}) rotate(${(1 - p) * (i - 1) * 10}deg)`,
                  opacity: Math.min(1, p * 1.5) * (1 - merge),
                }}
              >
                <Mini {...c} />
              </div>
            </AbsoluteFill>
          );
        })}
      {frame >= 86 && (
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", gap: 70 }}>
          <div style={{ position: "absolute", width: 1400, height: 1400, borderRadius: 700, border: `3px solid ${C.accent}`, opacity: 1 - ease(frame, [88, 118], [0, 1]), transform: `scale(${ease(frame, [88, 118], [0.1, 1])})` }} />
          <Logo start={88} size={150} />
          <div style={{ textAlign: "center", fontFamily: grotesk, fontWeight: 700, fontSize: 64, color: C.text, lineHeight: 1.25 }}>
            <div style={{ opacity: fade(frame, 104, 10), transform: `translateY(${(1 - fade(frame, 104, 10)) * 30}px)` }}>Presupuestá desde el chat.</div>
            <div style={{ opacity: fade(frame, 118, 10), transform: `translateY(${(1 - fade(frame, 118, 10)) * 30}px)`, color: C.accent }}>Decidí con datos.</div>
          </div>
          <div style={{ opacity: fade(frame, 140, 12) * 0.8, display: "flex", alignItems: "center", gap: 16, fontFamily: inter, fontSize: 28, color: C.muted }}>
            <PulseLine progress={1} width={60} stroke={12} /> Software de gestión para talleres mecánicos
          </div>
        </AbsoluteFill>
      )}
      <AbsoluteFill style={{ background: "#000", opacity: black }} />
    </AbsoluteFill>
  );
};
