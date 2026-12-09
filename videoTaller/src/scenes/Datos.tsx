import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig, Easing } from "remotion";
import { Background, Browser, Kinetic, Pill, PulseLine } from "../components";
import { C, ease, fade, grotesk, inter, money, pop } from "../theme";
import { TotalCard } from "./Hook";

const COLLECTED = 4860000;

/** Pausa de la música (28,5–29,3 s): línea plana y la pregunta vuelve. */
export const Corte: React.FC = () => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: C.bg, alignItems: "center", justifyContent: "center", gap: 30 }}>
      <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: 90, color: C.text, opacity: fade(frame, 0, 5) }}>
        ¿Y este mes?
      </div>
      <PulseLine progress={ease(frame, [0, 24], [0, 1])} width={520} />
    </AbsoluteFill>
  );
};

const Card: React.FC<{ children: React.ReactNode; style?: React.CSSProperties; on?: boolean }> = ({ children, style, on }) => (
  <div
    style={{
      background: C.panel,
      border: `1.5px solid ${on ? C.accent : C.line}`,
      boxShadow: on ? `0 0 40px ${C.accent}33` : "none",
      borderRadius: 18,
      padding: 22,
      fontFamily: inter,
      color: C.text,
      ...style,
    }}
  >
    {children}
  </div>
);

const Label: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div style={{ fontFamily: inter, color: C.muted, fontSize: 15, letterSpacing: 1.5, textTransform: "uppercase", fontWeight: 600 }}>{children}</div>
);

const grow = (frame: number, start: number, i: number) =>
  interpolate(frame, [start + i * 4, start + i * 4 + 22], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.22, 1, 0.36, 1),
  });

const Dashboard: React.FC<{ frame: number; focus: number }> = ({ frame, focus }) => {
  const { fps } = useVideoConfig();
  const kpis = [
    { l: "Total cobrado", v: money(22560000), n: "En trabajos terminados del período." },
    { l: "Trabajos terminados", v: "268", n: "Cerrados en el período." },
    { l: "Presupuestos emitidos", v: "390", n: "35 todavía sin respuesta." },
    { l: "Presupuestos aprobados", v: "312", n: "88 % de los que ya tuvieron respuesta." },
  ];
  const months = [
    ["jun", 3.1],
    ["jul", 3.4],
    ["ago", 3.0],
    ["sep", 3.9],
    ["oct", 4.3],
    ["nov", 4.86],
  ] as const;
  const budgets = [
    ["jun", 58, 44],
    ["jul", 62, 49],
    ["ago", 55, 43],
    ["sep", 66, 55],
    ["oct", 71, 60],
    ["nov", 78, 61],
  ] as const;
  const parts = [
    ["Filtro de aceite", 41],
    ["Pastillas de freno", 38],
    ["Aceite 5W30", 33],
    ["Kit de distribución", 14],
    ["Amortiguadores", 12],
  ] as const;
  const models = [
    ["VW Gol", 18],
    ["Fiat Cronos", 14],
    ["Toyota Hilux", 11],
    ["Ford Fiesta", 9],
    ["Peugeot 208", 7],
  ] as const;
  const ChartH = 240;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 22 }}>
      <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "space-between" }}>
        <div>
          <Label>Gestión del taller</Label>
          <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: 40, color: C.text }}>Cómo va el taller</div>
        </div>
        <Pill color={C.muted}>Últimos 6 meses · Datos de ejemplo</Pill>
      </div>
      <div style={{ display: "flex", gap: 18 }}>
        {kpis.map((k, i) => {
          const p = pop(frame, fps, 6 + i * 5, 13);
          const on = (focus === 0 && i < 2) || (focus === 1 && i >= 2);
          return (
            <Card key={k.l} on={on} style={{ flex: 1, opacity: p, transform: `translateY(${(1 - p) * 40}px)` }}>
              <Label>{k.l}</Label>
              <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: i === 0 ? 40 : 46, margin: "8px 0 4px", color: i === 0 ? C.accent : C.text }}>{k.v}</div>
              <div style={{ color: C.muted, fontSize: 15 }}>{k.n}</div>
            </Card>
          );
        })}
      </div>
      <div style={{ display: "flex", gap: 18 }}>
        <Card on={focus === 0} style={{ flex: 1 }}>
          <div style={{ fontWeight: 700, fontSize: 22, marginBottom: 14 }}>Cobrado por mes</div>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 20, height: ChartH }}>
            {months.map(([m, v], i) => {
              const g = grow(frame, 30, i);
              return (
                <div key={m} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
                  <div style={{ fontSize: 15, color: C.muted, opacity: g }}>$ {v.toFixed(1).replace(".", ",")} M</div>
                  <div
                    style={{
                      width: "100%",
                      height: (v / 5) * (ChartH - 60) * g,
                      borderRadius: "10px 10px 4px 4px",
                      background: i === 5 ? `linear-gradient(${C.accent}, ${C.accentDim})` : C.accent + "55",
                    }}
                  />
                  <div style={{ fontSize: 16, color: C.muted }}>{m}</div>
                </div>
              );
            })}
          </div>
        </Card>
        <Card on={focus === 1} style={{ flex: 1 }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 14 }}>
            <div style={{ fontWeight: 700, fontSize: 22 }}>Emitidos y aprobados</div>
            <div style={{ display: "flex", gap: 14, fontSize: 15, color: C.muted, alignItems: "center" }}>
              <span style={{ width: 14, height: 14, background: C.blue + "88", borderRadius: 3 }} /> Emitidos
              <span style={{ width: 14, height: 14, background: C.blue, borderRadius: 3 }} /> Aprobados
            </div>
          </div>
          <div style={{ display: "flex", alignItems: "flex-end", gap: 20, height: ChartH }}>
            {budgets.map(([m, e, a], i) => {
              const g = grow(frame, 60, i);
              return (
                <div key={m} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
                  <div style={{ fontSize: 15, color: C.muted, opacity: g }}>
                    {e}/{a}
                  </div>
                  <div style={{ display: "flex", alignItems: "flex-end", gap: 4, width: "100%" }}>
                    <div style={{ flex: 1, height: (e / 80) * (ChartH - 60) * g, background: C.blue + "55", borderRadius: "8px 8px 3px 3px" }} />
                    <div style={{ flex: 1, height: (a / 80) * (ChartH - 60) * g, background: C.blue, borderRadius: "8px 8px 3px 3px" }} />
                  </div>
                  <div style={{ fontSize: 16, color: C.muted }}>{m}</div>
                </div>
              );
            })}
          </div>
        </Card>
      </div>
      <div style={{ display: "flex", gap: 18 }}>
        {[
          { t: "Repuestos más usados", rows: parts, max: 41, color: C.amber, unit: "usos", start: 190 },
          { t: "Modelos que más vinieron", rows: models, max: 18, color: C.accent, unit: "", start: 200 },
        ].map((block) => (
          <Card key={block.t} on={focus === 2} style={{ flex: 1 }}>
            <div style={{ fontWeight: 700, fontSize: 22, marginBottom: 16 }}>{block.t}</div>
            {block.rows.map(([n, v], i) => {
              const g = grow(frame, block.start, i);
              return (
                <div key={n} style={{ display: "flex", alignItems: "center", gap: 14, marginBottom: 14, fontSize: 19 }}>
                  <span style={{ width: 220 }}>{n}</span>
                  <div style={{ flex: 1, height: 18, background: C.line + "88", borderRadius: 9, overflow: "hidden" }}>
                    <div style={{ width: `${(v / block.max) * 100 * g}%`, height: "100%", background: block.color, borderRadius: 9 }} />
                  </div>
                  <span style={{ width: 80, textAlign: "right", color: C.muted }}>
                    {Math.round(v * g)} {block.unit}
                  </span>
                </div>
              );
            })}
          </Card>
        ))}
      </div>
    </div>
  );
};

export const Datos: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  // 0–80: la tarjeta del inicio, ahora con la respuesta.
  const count = interpolate(frame, [2, 46], [0, COLLECTED], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.16, 1, 0.3, 1),
  });
  const cardIn = pop(frame, fps, 0, 12, 0.5);
  const glow = fade(frame, 44, 6) * fade(frame, 70, 14, 1, 0.5);
  const cardOut = ease(frame, [76, 92], [0, 1]);
  const dashIn = ease(frame, [82, 100], [0, 1]);
  const df = frame - 84; // reloj interno del panel
  const focus = frame < 180 ? 0 : frame < 266 ? 1 : frame < 344 ? 2 : -1;
  const scroll = ease(frame, [250, 282], [0, -385]);
  const zoomOut = ease(frame, [344, 370], [0, 1]);
  return (
    <AbsoluteFill>
      <Background glow={C.accent} glowY={45} />
      {cardOut < 1 && (
        <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", opacity: 1 - cardOut }}>
          <div style={{ position: "absolute", top: 170 }}>
            <Kinetic text="Ahora sí sabés." start={40} size={100} highlight={["sabés"]} />
          </div>
          <div style={{ marginTop: 160, transform: `scale(${(0.85 + 0.15 * cardIn) * (1 - cardOut * 0.3)})` }}>
            <TotalCard
              glow={glow}
              value={
                <>
                  <span style={{ color: C.muted }}>$</span>
                  <span style={{ marginLeft: 30, color: frame > 44 ? C.accent : C.text, fontVariantNumeric: "tabular-nums" }}>
                    {money(count).slice(2)}
                  </span>
                </>
              }
            />
          </div>
        </AbsoluteFill>
      )}
      {frame >= 80 && (
        <>
          <AbsoluteFill style={{ alignItems: "center", paddingTop: 44 }}>
            <Kinetic text="Cuánto cobraste de verdad." start={92} end={174} size={66} highlight={["verdad"]} />
            <Kinetic text="Cuántos presupuestos se aprueban." start={180} end={260} size={66} highlight={["aprueban"]} />
            <Kinetic text="Qué repuestos y autos se repiten." start={268} end={338} size={66} highlight={["repuestos", "autos"]} />
          </AbsoluteFill>
          <AbsoluteFill style={{ alignItems: "center", justifyContent: "flex-end", paddingBottom: 26 }}>
            <div
              style={{
                opacity: dashIn * (1 - zoomOut * 0.75),
                transform: `translateY(${(1 - dashIn) * 120}px) scale(${0.92 - zoomOut * 0.06})`,
                transformOrigin: "bottom center",
                filter: `blur(${zoomOut * 6}px)`,
              }}
            >
              <Browser url="Taller Pulso / Indicadores" style={{ height: 840 }}>
                <div style={{ position: "absolute", inset: 0, overflow: "hidden" }}>
                  <div style={{ position: "absolute", left: 36, right: 36, top: 30 + scroll }}>
                    <Dashboard frame={df} focus={focus} />
                  </div>
                </div>
              </Browser>
            </div>
          </AbsoluteFill>
          <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
            {frame >= 350 && (
              <div style={{ background: C.bg + "cc", padding: "40px 80px", borderRadius: 40 }}>
                <Kinetic text={"Decidí con datos,\nno de memoria."} start={350} size={130} highlight={["datos"]} />
              </div>
            )}
          </AbsoluteFill>
        </>
      )}
    </AbsoluteFill>
  );
};
