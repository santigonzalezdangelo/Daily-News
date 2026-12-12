import asyncio
import os
import subprocess

import edge_tts

from config import HOSTS


async def _synth(i, line, outdir, sem):
    path = os.path.join(outdir, f"{i:04d}.mp3")
    voice = HOSTS[line["speaker"]]["voice"]
    async with sem:
        for attempt in range(3):
            try:
                await edge_tts.Communicate(line["text"], voice, rate="+8%").save(path)
                return path
            except Exception as e:
                print(f"  TTS línea {i} falló ({e}), reintento")
                await asyncio.sleep(2 * (attempt + 1))
    raise RuntimeError(f"No se pudo generar la línea {i}")


async def _synth_all(lines, outdir):
    sem = asyncio.Semaphore(5)  # hasta 5 en paralelo
    tasks = [_synth(i, l, outdir, sem) for i, l in enumerate(lines)]
    return await asyncio.gather(*tasks)


def _run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def build_episode(lines, out_mp3, workdir):
    os.makedirs(workdir, exist_ok=True)
    print(f"Generando {len(lines)} líneas de audio...")
    paths = asyncio.run(_synth_all(lines, workdir))

    silence = os.path.join(workdir, "silence.mp3")
    _run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
          "-t", "0.35", "-c:a", "libmp3lame", "-b:a", "48k", silence])

    listfile = os.path.join(workdir, "list.txt")
    with open(listfile, "w", encoding="utf-8") as f:
        for p in paths:
            f.write(f"file '{os.path.abspath(p).replace(os.sep, '/')}'\n")
            f.write(f"file '{os.path.abspath(silence).replace(os.sep, '/')}'\n")

    print("Uniendo y normalizando audio...")
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listfile,
          "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
          "-ac", "1", "-ar", "44100", "-b:a", "64k", out_mp3])


def duration_seconds(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())