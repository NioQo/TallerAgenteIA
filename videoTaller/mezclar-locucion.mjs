import { spawnSync } from "node:child_process";
import { readFileSync, renameSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = dirname(fileURLToPath(import.meta.url));
const video = join(root, "out", "taller-pulso.mp4");
const original = join(root, "out", "taller-pulso-sin-voz.mp4");
const remix = process.argv.includes("--remix");
const cues = JSON.parse(readFileSync(join(root, "locucion.json"), "utf8"));
const voiceDir = join(root, "out", "locucion");
const files = cues.map((_, i) => join(voiceDir, `${i}.mp3`));
const filters = [];

for (const [i, cue] of cues.entries()) {
  const probe = spawnSync("ffprobe", [
    "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", files[i],
  ], { encoding: "utf8" });
  const seconds = Number(probe.stdout?.trim());
  if (probe.status !== 0 || !(seconds > 0)) throw new Error(`Audio de locución no válido: ${files[i]}`);
  const available = (cues[i + 1]?.segundo ?? 49.8) - cue.segundo - 0.16;
  const tempo = Math.max(1, seconds / available).toFixed(4);
  const delay = Math.round(cue.segundo * 1000);
  filters.push(`[${i + 1}:a]aresample=48000,atempo=${tempo},adelay=${delay}:all=1[v${i}]`);
}

const voice = cues.map((_, i) => `[v${i}]`).join("");
filters.push(`${voice}amix=inputs=${cues.length}:normalize=0,apad=whole_dur=50,aformat=channel_layouts=stereo,asplit=2[voz][control]`);
filters.push("[0:a]aresample=48000,aformat=channel_layouts=stereo,volume=0.45[musica]");
filters.push("[musica][control]sidechaincompress=threshold=0.035:ratio=8:attack=12:release=260[base]");
filters.push("[base][voz]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.93:level=false[audio]");

const output = join(root, "out", "taller-pulso-con-voz.mp4");
const result = spawnSync("ffmpeg", [
  "-v", "error", "-y", "-i", remix ? original : video, ...files.flatMap((file) => ["-i", file]),
  "-filter_complex", filters.join(";"), "-map", "0:v:0", "-map", "[audio]",
  "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", output,
], { stdio: "inherit" });
if (result.status !== 0) throw new Error("Falló la mezcla de locución");
if (!remix) renameSync(video, original);
renameSync(output, video);
