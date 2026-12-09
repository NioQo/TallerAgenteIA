# Taller Pulso — video de presentación

Demo animada de 50 segundos, 1920 × 1080, 30 fps. Las interfaces son recreaciones con datos de ejemplo, sin información del taller real.

```powershell
npm ci
npm run studio
npm run render
```

El render con música se guarda en `out/taller-pulso.mp4`. El guion con tiempos de locución está en `locucion.json`. Para sumar la voz sintética argentina al render, con `edge-tts` instalado en un entorno de Python y `ffmpeg`/`ffprobe` disponibles:

```powershell
python generar-locucion.py
node mezclar-locucion.mjs
```

La mezcla final queda en `out/taller-pulso.mp4` y el original con solo música, en `out/taller-pulso-sin-voz.mp4`.

Música: [Energetic Action Sport — AlexGrohl](https://pixabay.com/music/rock-energetic-action-sport-500409/), pista suministrada por el usuario, bajo la [licencia de contenido de Pixabay](https://pixabay.com/service/license-summary/).
