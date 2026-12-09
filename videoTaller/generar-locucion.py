"""Genera los archivos de voz a partir del guion (requiere edge-tts)."""

import asyncio
import json
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent
VOICE_DIR = ROOT / "out" / "locucion"


async def main():
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    cues = json.loads((ROOT / "locucion.json").read_text(encoding="utf-8"))
    for index, cue in enumerate(cues):
        voice = edge_tts.Communicate(cue["texto"], "es-AR-TomasNeural", rate="+12%")
        await voice.save(str(VOICE_DIR / f"{index}.mp3"))


if __name__ == "__main__":
    asyncio.run(main())
