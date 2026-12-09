import React from "react";
import { AbsoluteFill, Audio, interpolate, Sequence, staticFile } from "remotion";
import { Caos } from "./scenes/Caos";
import { Chat } from "./scenes/Chat";
import { Cierre } from "./scenes/Cierre";
import { Corte, Datos } from "./scenes/Datos";
import { Doc } from "./scenes/Doc";
import { Hook } from "./scenes/Hook";
import { C, S, TOTAL } from "./theme";

const scenes: [keyof typeof S, React.FC][] = [
  ["hook", Hook],
  ["caos", Caos],
  ["chat", Chat],
  ["doc", Doc],
  ["corte", Corte],
  ["datos", Datos],
  ["cierre", Cierre],
];

export const TallerPulso: React.FC = () => (
  <AbsoluteFill style={{ background: C.bg }}>
    <Audio
      src={staticFile("musica.mp3")}
      volume={(f) =>
        interpolate(f, [0, 6, TOTAL - 75, TOTAL - 5], [0, 0.9, 0.9, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
      }
    />
    {scenes.map(([key, Scene]) => (
      <Sequence key={key} from={S[key][0]} durationInFrames={S[key][1] - S[key][0]} name={key}>
        <Scene />
      </Sequence>
    ))}
  </AbsoluteFill>
);
