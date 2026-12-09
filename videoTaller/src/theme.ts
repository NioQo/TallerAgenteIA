import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadGrotesk } from "@remotion/google-fonts/SpaceGrotesk";
import { loadFont as loadCaveat } from "@remotion/google-fonts/Caveat";
import { interpolate, spring, Easing } from "remotion";

export const FPS = 30;
export const TOTAL = 1500; // 50 s

// Escenas (frames). Sincronizadas con la pista: el drop cae en 10,0 s y el corte de 28,5–29,3 s.
export const S = {
  hook: [0, 130],
  caos: [130, 300],
  chat: [300, 585],
  doc: [585, 855],
  corte: [855, 880],
  datos: [880, 1290],
  cierre: [1290, 1500],
} as const;

export const inter = loadInter("normal", { weights: ["400", "500", "600", "700", "800"], subsets: ["latin"] }).fontFamily;
export const grotesk = loadGrotesk("normal", { weights: ["500", "700"], subsets: ["latin"] }).fontFamily;
export const caveat = loadCaveat("normal", { weights: ["500", "700"], subsets: ["latin"] }).fontFamily;

export const C = {
  bg: "#0A0E13",
  bg2: "#0F151C",
  panel: "#141B24",
  panel2: "#1A2330",
  line: "#263243",
  text: "#EEF2F6",
  muted: "#8B97A8",
  accent: "#2EE6A6",
  accentDim: "#1B8F68",
  amber: "#FFB547",
  red: "#FF5A62",
  blue: "#5AA9FF",
  paper: "#F7F3E8",
  ink: "#1C2430",
};

export const money = (n: number) =>
  "$ " + Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ".");

export const pop = (frame: number, fps: number, delay = 0, damping = 13, mass = 0.6) =>
  spring({ frame: frame - delay, fps, config: { damping, mass, stiffness: 160 } });

export const fade = (frame: number, start: number, dur = 10, from = 0, to = 1) =>
  interpolate(frame, [start, start + dur], [from, to], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

export const ease = (frame: number, range: [number, number], out: [number, number]) =>
  interpolate(frame, range, out, {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.bezier(0.22, 1, 0.36, 1),
  });
