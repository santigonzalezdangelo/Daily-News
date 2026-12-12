import argparse
import json
import os
import shutil
from datetime import datetime

from dotenv import load_dotenv

from config import CATEGORIES, TZ, PODCAST_TITLE, HOSTS
from fetch import fetch_category, fetch_full_text
from script import select_stories, write_intro, write_segment, write_outro
from tts import build_episode, duration_seconds

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
         "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def main():
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="1 noticia por categoría")
    parser.add_argument("--solo-guion", action="store_true", help="no genera audio")
    args = parser.parse_args()

    now = datetime.now(TZ)
    fecha = f"{DIAS[now.weekday()]} {now.day} de {MESES[now.month - 1]} de {now.year}"
    os.makedirs("output", exist_ok=True)

    # 1. Noticias
    stories = []
    for cat in CATEGORIES:
        n = 1 if args.test else cat["count"]
        candidates = fetch_category(cat)
        print(f"{cat['name']}: {len(candidates)} candidatas")
        if not candidates:
            continue
        for s in select_stories(cat["name"], candidates, n):
            s["category"] = cat["name"]
            s["text"] = fetch_full_text(s)
            stories.append(s)
            print(f"  ✓ {s['title']}")
    if not stories:
        raise SystemExit("No se encontraron noticias.")

    # 2. Guion
    print("Escribiendo guion...")
    lines = write_intro(stories, fecha)
    for i, s in enumerate(stories):
        prev = stories[i - 1]["title"] if i > 0 else None
        lines += write_segment(s, i, len(stories), prev)
    lines += write_outro(stories)

    words = sum(len(l["text"].split()) for l in lines)
    print(f"Guion: {len(lines)} líneas, {words} palabras (~{words // 150} min)")

    with open("output/guion.json", "w", encoding="utf-8") as f:
        json.dump(lines, f, ensure_ascii=False, indent=2)
    with open("output/guion.txt", "w", encoding="utf-8") as f:
        for l in lines:
            f.write(f"{HOSTS[l['speaker']]['name']}: {l['text']}\n\n")

    if args.solo_guion:
        print("Listo (solo guion): output/guion.txt")
        return

    # 3. Audio
    tag = now.strftime("%Y-%m-%d-%H%M")
    filename = f"podcast-{tag}.mp3"
    mp3 = os.path.join("output", filename)
    build_episode(lines, mp3, os.path.join("output", "tmp"))
    shutil.rmtree(os.path.join("output", "tmp"), ignore_errors=True)

    # 4. Metadatos para el feed
    description = "Noticias de hoy:\n" + "\n".join(
        f"- {s['title']} ({s['source']}) {s['link']}" for s in stories
    )
    meta = {
        "tag": tag,
        "filename": filename,
        "title": f"{PODCAST_TITLE} – {fecha}",
        "description": description,
        "pub_date": now.isoformat(),
        "duration": duration_seconds(mp3),
        "size": os.path.getsize(mp3),
    }
    with open("output/meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    with open("output/notes.md", "w", encoding="utf-8") as f:
        f.write(description)

    print(f"Listo: {mp3} ({meta['duration'] / 60:.1f} min)")


if __name__ == "__main__":
    main()