import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { Background, Browser, Kinetic, Pill, PulseLine } from "../components";
import { C, ease, fade, grotesk, inter, money, pop } from "../theme";
import { LABOR, PARTS, TOTAL_BUDGET } from "./Chat";

const PdfSheet: React.FC = () => (
  <div style={{ width: 640, height: 860, background: "#fff", borderRadius: 10, padding: "48px 50px", fontFamily: inter, color: C.ink, boxShadow: "0 40px 120px #000c", display: "flex", flexDirection: "column" }}>
    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <div style={{ width: 54, height: 54, borderRadius: 14, background: C.bg, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <PulseLine progress={1} width={40} stroke={14} />
        </div>
        <div>
          <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: 26 }}>Tu Taller</div>
          <div style={{ fontSize: 14, color: "#667" }}>Mecánica general</div>
        </div>
      </div>
      <div style={{ textAlign: "right" }}>
        <div style={{ fontWeight: 800, fontSize: 24, letterSpacing: 2 }}>PRESUPUESTO</div>
        <div style={{ fontSize: 16, color: "#556" }}>N.º P-000128 · 21/11/2026</div>
      </div>
    </div>
    <div style={{ height: 4, background: C.accent, margin: "24px 0", borderRadius: 2 }} />
    <div style={{ display: "flex", gap: 30, fontSize: 17 }}>
      <div style={{ flex: 1 }}>
        <div style={{ color: "#778", fontSize: 13, letterSpacing: 1 }}>CLIENTE</div>
        <div style={{ fontWeight: 600 }}>Juan Pérez</div>
      </div>
      <div style={{ flex: 1 }}>
        <div style={{ color: "#778", fontSize: 13, letterSpacing: 1 }}>VEHÍCULO</div>
        <div style={{ fontWeight: 600 }}>Ford Fiesta · AB 123 CD</div>
      </div>
    </div>
    <div style={{ marginTop: 26, fontSize: 17 }}>
      <div style={{ display: "flex", background: "#eef1f4", padding: "10px 12px", fontWeight: 700, fontSize: 14, letterSpacing: 1 }}>
        <span style={{ flex: 1 }}>DETALLE</span>
        <span>IMPORTE</span>
      </div>
      {[...PARTS.map((p) => [p.name, p.price] as const), ["Mano de obra", LABOR] as const].map(([n, v]) => (
        <div key={n} style={{ display: "flex", padding: "14px 12px", borderBottom: "1px solid #e3e6ea" }}>
          <span style={{ flex: 1 }}>{n}</span>
          <span>{money(v)}</span>
        </div>
      ))}
    </div>
    <div style={{ marginTop: 26, alignSelf: "flex-end", background: C.bg, color: "#fff", padding: "16px 26px", borderRadius: 10, fontWeight: 700, fontSize: 24 }}>
      TOTAL {money(TOTAL_BUDGET)}
    </div>
    <div style={{ flex: 1 }} />
    <div style={{ alignSelf: "flex-end", width: 240, borderTop: "1.5px solid #889", textAlign: "center", paddingTop: 8, fontSize: 14, color: "#667" }}>Firma del titular</div>
  </div>
);

const STATES = [
  { label: "Pendiente", color: C.amber, at: 140 },
  { label: "Aprobado", color: C.blue, at: 172 },
  { label: "Trabajo terminado", color: C.accent, at: 205 },
];

const History: React.FC<{ frame: number }> = ({ frame }) => {
  const rows = [
    ["P-000128", "AB 123 CD", "Ford Fiesta", "Juan Pérez", TOTAL_BUDGET, "Pendiente"],
    ["P-000127", "AC 456 EF", "VW Gol Trend", "Municipalidad", 210000, "Aprobado"],
    ["P-000126", "AD 789 GH", "Toyota Hilux", "Laura Gómez", 342000, "Trabajo terminado"],
    ["P-000125", "AA 321 ZZ", "Fiat Cronos", "Municipalidad", 128500, "Pendiente"],
    ["P-000124", "AE 654 KL", "Peugeot 208", "Carlos Ruiz", 97000, "Rechazado"],
  ] as const;
  const colorOf = (s: string) => (s === "Pendiente" ? C.amber : s === "Aprobado" ? C.blue : s === "Rechazado" ? C.red : C.accent);
  const newIn = ease(frame, [92, 108], [0, 1]);
  return (
    <div style={{ fontFamily: inter, color: C.text }}>
      <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: 40, marginBottom: 24 }}>Presupuestos</div>
      <div style={{ display: "flex", color: C.muted, fontSize: 17, padding: "0 20px 12px", letterSpacing: 1 }}>
        {["N.º", "Patente", "Vehículo", "Cliente", "Total", "Estado"].map((h, i) => (
          <span key={h} style={{ flex: i === 3 ? 1.4 : 1 }}>{h.toUpperCase()}</span>
        ))}
      </div>
      {rows.map((r, i) => {
        const isNew = i === 0;
        return (
          <div
            key={r[0]}
            style={{
              display: "flex",
              alignItems: "center",
              fontSize: 21,
              padding: "20px",
              marginBottom: 10,
              borderRadius: 14,
              background: isNew ? C.accent + "18" : C.panel,
              border: `1.5px solid ${isNew ? C.accent : C.line}`,
              transform: isNew ? `scaleY(${newIn})` : `translateY(${(1 - newIn) * -78}px)`,
              opacity: isNew ? newIn : 1,
            }}
          >
            <span style={{ flex: 1, fontWeight: 700 }}>{r[0]}</span>
            <span style={{ flex: 1 }}>{r[1]}</span>
            <span style={{ flex: 1 }}>{r[2]}</span>
            <span style={{ flex: 1.4 }}>{r[3]}</span>
            <span style={{ flex: 1 }}>{money(r[4])}</span>
            <span style={{ flex: 1 }}>
              <Pill color={colorOf(r[5])}>{r[5]}</Pill>
            </span>
          </div>
        );
      })}
    </div>
  );
};

const Ficha: React.FC<{ frame: number }> = ({ frame }) => {
  const { fps } = useVideoConfig();
  const current = [...STATES].reverse().find((s) => frame >= s.at) ?? STATES[0];
  const used = [
    ["Pastillas de freno delanteras", "1", 48000],
    ["Líquido de frenos DOT4", "1", 12500],
  ] as const;
  const usedIn = (i: number) => pop(frame, fps, 214 + i * 6, 14);
  const paid = pop(frame, fps, 234, 12);
  return (
    <div style={{ fontFamily: inter, color: C.text, display: "flex", flexDirection: "column", gap: 26 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
        <div style={{ background: "#fff", color: "#111", fontWeight: 800, fontSize: 34, padding: "8px 22px", borderRadius: 10, border: "4px solid #222", letterSpacing: 3 }}>AB 123 CD</div>
        <div>
          <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: 40 }}>Ford Fiesta</div>
          <div style={{ color: C.muted, fontSize: 20 }}>Juan Pérez · particular · 3 presupuestos en el historial</div>
        </div>
      </div>
      <div style={{ display: "flex", gap: 24 }}>
        <div style={{ flex: 1, background: C.panel, border: `1.5px solid ${C.line}`, borderRadius: 18, padding: 26 }}>
          <div style={{ color: C.muted, fontSize: 17, letterSpacing: 1 }}>PRESUPUESTO P-000128</div>
          <div style={{ fontSize: 26, fontWeight: 700, margin: "8px 0 18px" }}>Cambio de pastillas · {money(TOTAL_BUDGET)}</div>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            {STATES.map((s, i) => {
              const on = frame >= s.at;
              const p = pop(frame, fps, s.at, 12);
              return (
                <React.Fragment key={s.label}>
                  {i > 0 && <div style={{ width: 40, height: 3, background: on ? s.color : C.line }} />}
                  <div style={{ transform: `scale(${on ? 0.9 + 0.1 * p + (current === s ? 0.06 : 0) : 0.92})`, opacity: on ? 1 : 0.35 }}>
                    <Pill color={on ? s.color : C.muted}>{on && "●"} {s.label}</Pill>
                  </div>
                </React.Fragment>
              );
            })}
          </div>
        </div>
      </div>
      <div style={{ display: "flex", gap: 24 }}>
        <div style={{ flex: 1.5, background: C.panel, border: `1.5px solid ${C.line}`, borderRadius: 18, padding: 26, opacity: frame >= 210 ? 1 : 0.25 }}>
          <div style={{ color: C.muted, fontSize: 17, letterSpacing: 1, marginBottom: 12 }}>REPUESTOS UTILIZADOS</div>
          {used.map(([n, q, v], i) => (
            <div key={n} style={{ display: "flex", fontSize: 22, padding: "10px 0", borderBottom: `1px solid ${C.line}`, opacity: usedIn(i), transform: `translateX(${(1 - usedIn(i)) * 40}px)` }}>
              <span style={{ flex: 1 }}>{n}</span>
              <span style={{ width: 60, color: C.muted }}>× {q}</span>
              <span>{money(v)}</span>
            </div>
          ))}
        </div>
        <div
          style={{
            flex: 1,
            borderRadius: 18,
            padding: 26,
            background: frame >= 234 ? C.accent + "1c" : C.panel,
            border: `1.5px solid ${frame >= 234 ? C.accent : C.line}`,
            transform: `scale(${0.96 + 0.04 * paid})`,
          }}
        >
          <div style={{ color: C.muted, fontSize: 17, letterSpacing: 1 }}>IMPORTE FINAL COBRADO</div>
          <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: 60, marginTop: 12, color: frame >= 234 ? C.accent : C.line }}>
            {frame >= 234 ? money(TOTAL_BUDGET * paid) : "—"}
          </div>
        </div>
      </div>
    </div>
  );
};

export const Doc: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  // 0–75: aparece el PDF.  75–110: viaja al historial web.  125+: ficha del vehículo.
  const pdfIn = pop(frame, fps, 0, 14, 0.7);
  const fly = ease(frame, [74, 100], [0, 1]);
  const browserIn = ease(frame, [76, 100], [0, 1]);
  const toFicha = ease(frame, [122, 134], [0, 1]);
  const badges = ["Descargar PDF", "Enviar al cliente"];
  return (
    <AbsoluteFill>
      <Background glow={C.accent} glowX={60} glowY={50} />
      {/* PDF */}
      {fly < 1 && (
        <AbsoluteFill style={{ alignItems: "flex-end", justifyContent: "center", paddingRight: 260 }}>
          <div
            style={{
              transform: `translate(${(1 - pdfIn) * 120 - fly * 520}px, ${(1 - pdfIn) * 60 + fly * 120}px) scale(${(0.5 + 0.5 * pdfIn) * (1 - fly * 0.82)}) rotate(${(1 - pdfIn) * 6 - fly * 4}deg)`,
              opacity: Math.min(1, pdfIn * 2) * (1 - fade(frame, 94, 6)),
            }}
          >
            <PdfSheet />
          </div>
        </AbsoluteFill>
      )}
      {frame < 80 && (
        <AbsoluteFill style={{ left: 150, width: 820, justifyContent: "center", opacity: fade(frame, 70, 8, 1, 0) }}>
          <Kinetic text={"Tu PDF,\nlisto para\ncompartir."} start={6} size={118} align="left" highlight={["PDF"]} />
          <div style={{ display: "flex", gap: 16, marginTop: 40 }}>
            {badges.map((b, i) => {
              const p = pop(frame, fps, 26 + i * 6, 12);
              return (
                <div key={b} style={{ opacity: p, transform: `translateY(${(1 - p) * 30}px)` }}>
                  <Pill color={C.accent} style={{ fontSize: 26, padding: "12px 24px" }}>
                    {i === 0 ? "↓" : "↗"} {b}
                  </Pill>
                </div>
              );
            })}
          </div>
        </AbsoluteFill>
      )}
      {/* Web */}
      {frame >= 76 && (
        <>
          <AbsoluteFill style={{ alignItems: "center", paddingTop: 52 }}>
            <Kinetic text="Y queda guardado en la web." start={84} end={128} size={70} highlight={["web"]} />
            <Kinetic text="Qué usaste y cuánto cobraste." start={134} size={70} highlight={["cobraste"]} />
          </AbsoluteFill>
          <AbsoluteFill style={{ alignItems: "center", justifyContent: "flex-end", paddingBottom: 30 }}>
            <div style={{ transform: `translateY(${(1 - browserIn) * 700}px) scale(0.92)`, transformOrigin: "bottom center" }}>
              <Browser url={toFicha < 0.5 ? "Taller Pulso / Presupuestos" : "Taller Pulso / Vehículos / AB 123 CD"} style={{ height: 820 }}>
                <div style={{ position: "absolute", inset: 36, opacity: 1 - toFicha, transform: `translateX(${-toFicha * 60}px)` }}>
                  <History frame={frame} />
                </div>
                {toFicha > 0 && (
                  <div style={{ position: "absolute", inset: 36, opacity: toFicha, transform: `translateX(${(1 - toFicha) * 60}px)` }}>
                    <Ficha frame={frame} />
                  </div>
                )}
              </Browser>
            </div>
          </AbsoluteFill>
        </>
      )}
      <AbsoluteFill style={{ background: C.bg, opacity: interpolate(frame, [258, 270], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) }} />
    </AbsoluteFill>
  );
};
