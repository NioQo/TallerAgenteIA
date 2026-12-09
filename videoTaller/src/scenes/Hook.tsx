import React from "react";
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from "remotion";
import { Background, Kinetic } from "../components";
import { C, ease, fade, grotesk, inter, pop } from "../theme";

/** Tarjeta "Total cobrado" que reaparece, con el valor, en la escena de datos. */
export const TotalCard: React.FC<{ value: React.ReactNode; glow?: number; scale?: number }> = ({ value, glow = 0, scale = 1 }) => (
  <div
    style={{
      width: 980,
      padding: "44px 60px",
      borderRadius: 36,
      background: `linear-gradient(160deg, ${C.panel2}, ${C.panel})`,
      border: `2px solid ${glow > 0 ? C.accent : C.line}`,
      boxShadow: `0 30px 100px #000a, 0 0 ${80 * glow}px ${C.accent}${glow > 0 ? "66" : "00"}`,
      transform: `scale(${scale})`,
    }}
  >
    <div style={{ fontFamily: inter, fontWeight: 600, fontSize: 30, color: C.muted, letterSpacing: 4, textTransform: "uppercase" }}>
      Total cobrado · este mes
    </div>
    <div style={{ fontFamily: grotesk, fontWeight: 700, fontSize: 150, color: C.text, marginTop: 6, letterSpacing: -4, display: "flex", alignItems: "center" }}>
      {value}
    </div>
  </div>
);

export const Hook: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const cardIn = pop(frame, fps, 62, 14);
  const lift = ease(frame, [56, 74], [0, -230]);
  const blink = Math.floor(frame / 8) % 2 === 0;
  const out = fade(frame, 120, 10, 1, 0);
  const shake = frame > 96 ? Math.sin(frame * 2.2) * ease(frame, [96, 104], [0, 6]) * fade(frame, 112, 8, 1, 0) : 0;
  return (
    <AbsoluteFill style={{ opacity: out }}>
      <Background glow={C.amber} glowY={55} />
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center" }}>
        <div style={{ transform: `translateY(${lift}px)` }}>
          <Kinetic text={"¿Sabés cuánto cobró\ntu taller este mes?"} start={4} size={124} stagger={6} highlight={["cobró"]} />
        </div>
      </AbsoluteFill>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", top: 260 }}>
        <div style={{ opacity: cardIn, transform: `translateY(${(1 - cardIn) * 120}px) translateX(${shake}px)` }}>
          <TotalCard
            value={
              <>
                <span style={{ color: C.muted }}>$</span>
                <span style={{ marginLeft: 30, color: C.line }}>_ _ _ _ _ _</span>
                <span style={{ width: 8, height: 130, marginLeft: 18, background: blink ? C.amber : "transparent", display: "inline-block" }} />
              </>
            }
          />
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
