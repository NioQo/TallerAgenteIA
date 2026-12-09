import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { Background, Kinetic } from "../components";
import { C, caveat, ease, fade, inter, pop } from "../theme";

const Notebook: React.FC = () => (
  <div
    style={{
      width: 560,
      height: 640,
      background: C.paper,
      borderRadius: 14,
      padding: "50px 46px 40px 90px",
      position: "relative",
      backgroundImage: `repeating-linear-gradient(transparent 0 58px, #b9cbe0 58px 60px)`,
      backgroundPosition: "0 40px",
      boxShadow: "0 30px 80px #000c",
      fontFamily: caveat,
      fontSize: 46,
      color: "#24325a",
      lineHeight: "60px",
    }}
  >
    <div style={{ position: "absolute", left: 66, top: 0, bottom: 0, width: 3, background: "#e88" }} />
    <div>AB123CD — Fiesta</div>
    <div>pastillas del. <s>45.000</s> 48.000?</div>
    <div>liquido frenos ¿?</div>
    <div style={{ color: "#a33" }}>M.O. preguntar</div>
    <div>Gol — llamar!!</div>
    <div style={{ transform: "rotate(-4deg)" }}>total = ???</div>
  </div>
);

const Sheet: React.FC = () => {
  const rows = [
    ["Patente", "Trabajo", "Precio", "Total"],
    ["AB123CD", "pastillas", "48000", "#¡REF!"],
    ["AC456EF", "embrague", "", "#¡VALOR!"],
    ["", "frenos?", "12500", ""],
    ["AD789GH", "service", "35000", "=C5*"],
    ["", "", "", ""],
  ];
  return (
    <div style={{ width: 720, background: "#fff", borderRadius: 12, overflow: "hidden", boxShadow: "0 30px 80px #000c", fontFamily: inter }}>
      <div style={{ background: "#1f7a45", color: "#fff", padding: "14px 22px", fontSize: 22, fontWeight: 600 }}>presupuestos_FINAL_v3 (2).xlsx</div>
      {rows.map((r, i) => (
        <div key={i} style={{ display: "flex", borderBottom: "1px solid #d5d9de" }}>
          <div style={{ width: 46, background: "#eef0f2", color: "#777", fontSize: 18, display: "flex", alignItems: "center", justifyContent: "center" }}>{i + 1}</div>
          {r.map((c, j) => (
            <div
              key={j}
              style={{
                flex: 1,
                padding: "16px 14px",
                fontSize: 22,
                borderLeft: "1px solid #d5d9de",
                fontWeight: i === 0 ? 700 : 400,
                background: i === 0 ? "#f3f5f7" : "#fff",
                color: c.startsWith("#") ? "#c62828" : "#222",
              }}
            >
              {c}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
};

const Chat: React.FC = () => {
  const msgs: [boolean, string][] = [
    [false, "¿Cuánto le pasaste al del Fiesta?"],
    [true, "No me acuerdo, fijate en la libreta"],
    [false, "¿Y el Excel?"],
    [true, "Lo tiene el otro celu 🤷"],
  ];
  return (
    <div style={{ width: 520, background: "#0f1a14", borderRadius: 30, padding: 26, boxShadow: "0 30px 80px #000c", display: "flex", flexDirection: "column", gap: 14, fontFamily: inter }}>
      {msgs.map(([me, t], i) => (
        <div
          key={i}
          style={{
            alignSelf: me ? "flex-end" : "flex-start",
            background: me ? "#1f5c3d" : "#24302a",
            color: "#e8f0ea",
            padding: "14px 20px",
            borderRadius: 20,
            fontSize: 25,
            maxWidth: "85%",
          }}
        >
          {t}
        </div>
      ))}
    </div>
  );
};

export const Caos: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const items = [
    { el: <Notebook />, at: 4, x: -560, y: 30, r: -7 },
    { el: <Sheet />, at: 44, x: 40, y: -150, r: 4 },
    { el: <Chat />, at: 84, x: 560, y: 120, r: 8 },
  ];
  // 110–170: la música baja antes del drop; todo tiembla y se va comprimiendo.
  const tension = ease(frame, [110, 166], [0, 1]);
  const collapse = ease(frame, [150, 170], [0, 1]);
  const flash = interpolate(frame, [164, 170], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <AbsoluteFill>
      <Background glow={C.red} glowY={50} />
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
        {items.map((it, i) => {
          const p = pop(frame, fps, it.at, 11, 0.6);
          if (frame < it.at) return null;
          const jitter = Math.sin(frame * 1.7 + i * 2) * 10 * tension;
          const x = it.x * (1 - collapse) + jitter;
          const y = it.y * (1 - collapse) + (1 - p) * 300;
          const s = (0.9 + 0.1 * p) * (1 - collapse * 0.75);
          return (
            <div
              key={i}
              style={{
                position: "absolute",
                transform: `translate(${x}px, ${y}px) rotate(${it.r * (1 + tension)}deg) scale(${s})`,
                opacity: Math.min(1, p * 1.5) * (1 - collapse),
                filter: `blur(${collapse * 10}px)`,
              }}
            >
              {it.el}
            </div>
          );
        })}
      </AbsoluteFill>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "flex-end", paddingBottom: 70 }}>
        <Kinetic text="Una libreta." start={6} end={40} size={84} />
      </AbsoluteFill>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "flex-end", paddingBottom: 70 }}>
        <Kinetic text="Un Excel." start={46} end={80} size={84} />
      </AbsoluteFill>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "flex-end", paddingBottom: 70 }}>
        <Kinetic text="Mensajes sueltos." start={86} end={112} size={84} />
      </AbsoluteFill>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
        <div style={{ background: "#000b", padding: "30px 60px", borderRadius: 30, opacity: fade(frame, 116, 6) * (1 - collapse) }}>
          <Kinetic text="Nada suma." start={116} size={150} color={C.red} />
        </div>
      </AbsoluteFill>
      <AbsoluteFill style={{ background: "#fff", opacity: flash }} />
    </AbsoluteFill>
  );
};
