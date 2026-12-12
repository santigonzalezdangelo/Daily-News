import asyncio
import os
import subprocess
import time
import wave

import edge_tts
from google import genai
from google.genai import types, errors

from config import HOSTS, TTS_ENGINE, TTS_MODELS, CHUNK_WORDS


def _run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _ff(path):
    return os.path.abspath(path).replace(os.sep, "/")


def _concat_to_wav(paths, out, gap=0.0):
    """Une archivos de audio en un WAV mono 24 kHz, con silencio opcional entre cada uno."""
    workdir = os.path.dirname(out)
    silence = os.path.join(workdir, f"silence_{gap}.mp3")
    if gap and not os.path.exists(silence):
        _run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
              "-t", str(gap), "-c:a", "libmp3lame", "-b:a", "48k", silence])
    listfile = out + ".txt"
    with open(listfile, "w", encoding="utf-8") as f:
        for p in paths:
            f.write(f"file '{_ff(p)}'\n")
            if gap:
                f.write(f"file '{_ff(silence)}'\n")
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listfile,
          "-ar", "24000", "-ac", "1", "-c:a", "pcm_s16le", out])


# ---------- Motor 1: Gemini (diálogo natural, bloques grandes) ----------

_client = None


def _gclient():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def gemini_chunk(lines, workdir, idx):
    dialogo = "\n".join(f"{HOSTS[l['speaker']]['name']}: {l['text']}" for l in lines)
    prompt = (
        "Read this news podcast conversation aloud. Two hosts talking naturally, "
        "warm and engaging, like a professional podcast. Do not add or remove words.\n\n" + dialogo
    )
    config = types.GenerateContentConfig(
        response_modalities=["AUDIO"],
        speech_config=types.SpeechConfig(
            multi_speaker_voice_config=types.MultiSpeakerVoiceConfig(
                speaker_voice_configs=[
                    types.SpeakerVoiceConfig(
                        speaker=h["name"],
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=h["gemini_voice"])
                        ),
                    )
                    for h in HOSTS.values()
                ]
            )
        ),
    )
    for model in TTS_MODELS:
        for attempt in range(2):
            try:
                resp = _gclient().models.generate_content(model=model, contents=prompt, config=config)
                pcm = resp.candidates[0].content.parts[0].inline_data.data
                out = os.path.join(workdir, f"chunk_{idx:02d}.wav")
                with wave.open(out, "wb") as w:
                    w.setnchannels(1)
                    w.setsampwidth(2)
                    w.setframerate(24000)
                    w.writeframes(pcm)
                print(f"  Bloque {idx}: Gemini ({model})")
                time.sleep(25)  # respeta el límite de pedidos por minuto
                return out
            except errors.APIError as e:
                if e.code == 429 and attempt == 0:
                    print(f"  [{model}] límite alcanzado, espero 60s")
                    time.sleep(60)
                    continue
                print(f"  [{model}] error {e.code}")
                break
            except Exception as e:  # respuesta sin audio, error de red, etc.
                print(f"  [{model}] falló ({type(e).__name__}), pruebo el siguiente")
                break
    return None


# ---------- Motor 2: edge-tts (respaldo, línea por línea) ----------

def edge_chunk(lines, workdir, idx):
    async def one(i, line, sem):
        path = os.path.join(workdir, f"e{idx:02d}_{i:04d}.mp3")
        voice = HOSTS[line["speaker"]]["voice"]
        async with sem:
            for attempt in range(3):
                try:
                    await edge_tts.Communicate(line["text"], voice).save(path)
                    return path
                except Exception:
                    await asyncio.sleep(2 * (attempt + 1))
        raise RuntimeError(f"edge-tts falló en la línea {i} del bloque {idx}")

    async def run_all():
        sem = asyncio.Semaphore(5)
        return await asyncio.gather(*[one(i, l, sem) for i, l in enumerate(lines)])

    paths = asyncio.run(run_all())
    out = os.path.join(workdir, f"chunk_{idx:02d}.wav")
    _concat_to_wav(paths, out, gap=0.35)
    print(f"  Bloque {idx}: edge-tts")
    return out


# ---------- Armado del episodio ----------

def _chunks(lines, max_words):
    chunk, words = [], 0
    for l in lines:
        w = len(l["text"].split())
        if chunk and words + w > max_words:
            yield chunk
            chunk, words = [], 0
        chunk.append(l)
        words += w
    if chunk:
        yield chunk


def build_episode(lines, out_mp3, workdir):
    os.makedirs(workdir, exist_ok=True)
    parts = []
    for idx, chunk in enumerate(_chunks(lines, CHUNK_WORDS)):
        path = gemini_chunk(chunk, workdir, idx) if TTS_ENGINE == "gemini" else None
        if path is None:
            path = edge_chunk(chunk, workdir, idx)
        parts.append(path)

    full = os.path.join(workdir, "full.wav")
    _concat_to_wav(parts, full, gap=0.6)

    print("Normalizando y exportando MP3...")
    _run(["ffmpeg", "-y", "-i", full,
          "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
          "-ac", "1", "-ar", "44100", "-b:a", "64k", out_mp3])


def duration_seconds(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())
