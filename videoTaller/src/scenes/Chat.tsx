import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { Background, Bubble, Kinetic, Logo, Phone, Typing } from "../components";
import { C, ease, fade, inter, money, pop } from "../theme";

export const PARTS = [
  { name: "Pastillas de freno delanteras", qty: 1, price: 48000 },
  { name: "Líquido de frenos DOT4", qty: 1, price: 12500 },
];
export const LABOR = 35000;
export const TOTAL_BUDGET = PARTS.reduce((s, p) => s + p.qty * p.price, 0) + LABOR;

const Row: React.FC<{ l: string; r: string; bold?: boolean; color?: string }> = ({ l, r, bold, color }) => (
  <div style={{ display: "flex", justifyContent: "space-between", gap: 16, fontWeight: bold ? 700 : 400, color }}>
    <span>{l}</span>
    <span style={{ whiteSpace: "nowrap" }}>{r}</span>
  </div>
);

export const SummaryCard: React.FC<{ frame: number; tapAt: number }> = ({ frame, tapAt }) => {
  const pressed = frame >= tapAt && frame < tapAt + 6;
  const done = frame >= tapAt + 6;
  return (
    <div style={{ fontSize: 22, display: "flex", flexDirection: "column", gap: 8 }}>
      <div style={{ fontWeight: 700, fontSize: 24, color: C.accent }}>Resumen del presupuesto</div>
      <Row l="Vehículo" r="AB 123 CD · Ford Fiesta" />
      <Row l="Trabajo" r="Cambio de pastillas" />
      <div style={{ height: 1, background: C.line, margin: "4px 0" }} />
      {PARTS.map((p) => (
        <Row key={p.name} l={p.name} r={money(p.price)} />
      ))}
      <Row l="Mano de obra" r={money(LABOR)} />
      <div style={{ height: 1, background: C.line, margin: "4px 0" }} />
      <Row l="Total" r={money(TOTAL_BUDGET)} bold color={C.text} />
      <div style={{ display: "flex", gap: 12, marginTop: 10 }}>
        <div
          style={{
            flex: 1.4,
            textAlign: "center",
            padding: "14px 0",
            borderRadius: 14,
            fontWeight: 700,
            background: done ? C.accentDim : C.accent,
            color: done ? C.text : C.bg,
            transform: `scale(${pressed ? 0.93 : 1})`,
          }}
        >
          {done ? "✓ Confirmado" : "Confirmar"}
        </div>
        <div style={{ flex: 1, textAlign: "center", padding: "14px 0", borderRadius: 14, border: `1.5px solid ${C.line}`, color: C.muted }}>
          Corregir
        </div>
      </div>
    </div>
  );
};

export const TAP_AT = 254; // relativo a la escena (≈ 18,5 s en la pista, sobre un tiempo)

export const Chat: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const flash = fade(frame, 0, 8, 1, 0);
  const logoOut = ease(frame, [26, 38], [0, 1]);
  const phoneIn = pop(frame, fps, 30, 15, 0.7);
  const tapRipple = interpolate(frame, [TAP_AT, TAP_AT + 18], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  // Al final, el teléfono se aleja hacia la derecha para ceder el lugar al PDF.
  const exit = ease(frame, [270, 285], [0, 1]);
  return (
    <AbsoluteFill>
      <Background glow={C.accent} glowX={70} glowY={45} />
      {frame < 40 && (
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", opacity: 1 - logoOut, transform: `scale(${1 + logoOut * 0.3})` }}>
          <Logo start={0} size={150} />
        </AbsoluteFill>
      )}
      <AbsoluteFill style={{ left: 150, top: 0, width: 820, justifyContent: "center" }}>
        <div style={{ opacity: 1 - exit }}>
          <Kinetic text={"Presupuestá\ndesde un chat."} start={38} end={150} size={118} align="left" highlight={["chat"]} />
          <Kinetic text={"Revisás\nel total."} start={160} end={238} size={118} align="left" highlight={["total"]} />
          <Kinetic text={"Confirmás."} start={TAP_AT - 8} size={118} align="left" highlight={["Confirmás"]} />
          <div style={{ marginTop: 40, fontFamily: inter, fontSize: 34, color: C.muted, opacity: fade(frame, 60, 12) * fade(frame, 150, 8, 1, 0) }}>
            Vehículo, repuestos y mano de obra en un mensaje.
          </div>
        </div>
      </AbsoluteFill>
      <AbsoluteFill style={{ alignItems: "flex-end", justifyContent: "center", paddingRight: 220 }}>
        <div
          style={{
            position: "relative",
            transform: `translateY(${(1 - phoneIn) * 900 - exit * 40}px) rotate(${(1 - phoneIn) * 8}deg) scale(${1 - exit * 0.05})`,
            opacity: frame < 30 ? 0 : 1 - exit,
          }}
        >
          <Phone>
            <Bubble from="me" at={52}>
              Presupuesto para <b>AB 123 CD</b>: cambio de pastillas delanteras
            </Bubble>
            <Typing from={72} to={88} />
            <Bubble from="bot" at={88}>
              ✓ Ford Fiesta · Juan Pérez
              <br />
              <span style={{ color: C.muted }}>¿Qué repuestos llevás?</span>
            </Bubble>
            <Bubble from="me" at={112}>
              Pastillas 48.000, líquido de frenos 12.500, mano de obra 35.000
            </Bubble>
            <Typing from={134} to={150} />
            <Bubble from="bot" at={150} width="92%">
              <SummaryCard frame={frame} tapAt={TAP_AT} />
            </Bubble>
          </Phone>
          {tapRipple > 0 && tapRipple < 1 && (
            <div
              style={{
                position: "absolute",
                left: 190,
                bottom: 74,
                width: 40,
                height: 40,
                borderRadius: 20,
                border: `4px solid ${C.accent}`,
                transform: `translate(-50%, 50%) scale(${1 + tapRipple * 4})`,
                opacity: 1 - tapRipple,
              }}
            />
          )}
        </div>
      </AbsoluteFill>
      <AbsoluteFill style={{ background: "#fff", opacity: flash }} />
    </AbsoluteFill>
  );
};
