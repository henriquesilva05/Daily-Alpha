// Junta os slides verticais num vídeo MP4 (1080x1920, 30 fps) com transições suaves e uma barra de progresso.
// Recebe os JPEG em memória e devolve o MP4 em memória (usa o ffmpeg do pacote ffmpeg-static).
import { spawn } from 'child_process';
import { writeFile, readFile, mkdtemp, rm } from 'fs/promises';
import { tmpdir } from 'os';
import { join } from 'path';

// tempo de cada slide (s): capa, notícias, convite final
export const durs = n => Array.from({ length: n }, (_, i) => i === 0 ? 3.5 : i === n - 1 ? 3.5 : 5.5);
const XF = 0.45;

export function ffArgs(files, out) {
  const D = durs(files.length), args = ['-y', '-loglevel', 'error'];
  files.forEach(f => args.push('-framerate', '30', '-i', f));
  let fc = files.map((_, i) => `[${i}:v]scale=1080:1920,setsar=1,format=yuv420p,loop=-1:1,trim=duration=${(D[i] + XF).toFixed(2)},setpts=PTS-STARTPTS,fps=30[v${i}]`).join(';'), prev = 'v0', off = 0;
  for (let i = 1; i < files.length; i++) { off += D[i - 1]; fc += `;[${prev}][v${i}]xfade=transition=${i === files.length - 1 ? 'fade' : 'slideleft'}:duration=${XF}:offset=${off.toFixed(2)}[x${i}]`; prev = `x${i}`; }
  const T = D.reduce((a, b) => a + b, 0);
  fc += `;[${prev}]drawbox=x=0:y=0:w='iw*min(1,t/${T})':h=10:color=0x6c9bff@1:t=fill,trim=duration=${T}[out]`;
  args.push('-filter_complex', fc, '-map', '[out]', '-r', '30', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-movflags', '+faststart', out);
  return args;
}

export async function makeReel(jpgs, ffmpegPath) {
  const dir = await mkdtemp(join(tmpdir(), 'reel-'));
  try {
    const files = [];
    for (let i = 0; i < jpgs.length; i++) { const f = join(dir, `s${i}.jpg`); await writeFile(f, jpgs[i]); files.push(f); }
    const out = join(dir, 'reel.mp4');
    await new Promise((ok, ko) => {
      const p = spawn(ffmpegPath, ffArgs(files, out)); let err = '';
      p.stderr.on('data', d => { err += d; }); p.on('error', ko);
      p.on('close', c => c === 0 ? ok() : ko(new Error('ffmpeg ' + c + ': ' + err.slice(0, 300))));
    });
    return await readFile(out);
  } finally { rm(dir, { recursive: true, force: true }).catch(() => {}); }
}
