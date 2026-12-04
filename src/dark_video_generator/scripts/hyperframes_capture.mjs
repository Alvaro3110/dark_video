// hyperframes_capture.mjs — captura frames de um HTML com Chromium headless.
//
// Chamado por stages/hyperframes.py (nunca direto pelo humano):
//   node hyperframes_capture.mjs --html <arquivo.html> --frames-dir <dir>
//     --duration <s> --fps <n> --width <px> --height <px>
//     --playwright-core <dir> --chromium <executavel>
//
// O HTML deve ler `window.HF_TIME` (segundos) quando definido e renderizar
// o frame daquele instante (ver templates/threejs-scene.html). Nenhum
// download acontece aqui: o Chromium e o playwright-core já estão na VM
// (validação do Museu Isabela, 2026-12-04).

import { createRequire } from 'node:module';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

function arg(name, fallback = null) {
  const i = process.argv.indexOf(name);
  return i >= 0 && i + 1 < process.argv.length ? process.argv[i + 1] : fallback;
}

const html = arg('--html');
const framesDir = arg('--frames-dir');
const duration = parseFloat(arg('--duration', '5'));
const fps = parseInt(arg('--fps', '10'), 10);
const width = parseInt(arg('--width', '1280'), 10);
const height = parseInt(arg('--height', '720'), 10);
const pwCoreDir = arg('--playwright-core');
const chromiumPath = arg('--chromium');

if (!html || !framesDir || !pwCoreDir || !chromiumPath) {
  console.error('uso: node hyperframes_capture.mjs --html <html> --frames-dir <dir> --duration <s> --fps <n> --width <px> --height <px> --playwright-core <dir> --chromium <exe>');
  process.exit(2);
}

const require = createRequire(import.meta.url);
const { chromium } = require(pwCoreDir);

fs.mkdirSync(framesDir, { recursive: true });
const frames = Math.max(1, Math.round(duration * fps));

const browser = await chromium.launch({
  executablePath: chromiumPath,
  headless: true,
  args: ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--allow-file-access-from-files'],
});
try {
  const page = await browser.newPage({ viewport: { width, height } });
  await page.goto(pathToFileURL(path.resolve(html)).href, { waitUntil: 'load' });
  await page.waitForTimeout(400);
  for (let i = 0; i < frames; i += 1) {
    const t = i / fps;
    await page.evaluate((tt) => { window.HF_TIME = tt; }, t);
    await page.waitForTimeout(60);
    await page.screenshot({ path: path.join(framesDir, `frame-${String(i + 1).padStart(4, '0')}.png`) });
  }
  console.log(JSON.stringify({ frames, fps, duration, width, height, frames_dir: framesDir }));
} finally {
  await browser.close();
}
