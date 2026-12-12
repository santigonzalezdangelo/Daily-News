import json
import os
import time

from google import genai
from google.genai import types, errors

from config import MODELS, HOSTS, WORDS_PER_STORY

_client = None


def client():
    global _client
    if _client is None:
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def ask_json(prompt):
    """Llama a Gemini pidiendo JSON, con reintentos y modelos de respaldo."""
    last_error = None
    for model in MODELS:
        for attempt in range(4):
            try:
                resp = client().models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.9,
                    ),
                )
                data = json.loads(resp.text)
                time.sleep(4)  # para no pasarse del límite por minuto
                return data
            except errors.APIError as e:
                last_error = e
                if e.code == 429 or (e.code or 0) >= 500:
                    wait = 15 * (attempt + 1)
                    print(f"  [{model}] error {e.code}, reintento en {wait}s")
                    time.sleep(wait)
                    continue
                print(f"  [{model}] no disponible ({e.code}), pruebo el siguiente")
                break
            except (json.JSONDecodeError, TypeError) as e:
                last_error = e
                print(f"  [{model}] respuesta inválida, reintento")
    raise RuntimeError(f"Gemini falló con todos los modelos: {last_error}")


A, B = HOSTS["A"]["name"], HOSTS["B"]["name"]

RULES = f"""You are the scriptwriter of a daily news podcast in natural, conversational American English.
Hosts:
- {A} (speaker "A"): drives the conversation and explains the news clearly.
- {B} (speaker "B"): asks questions, adds context, gives opinions with light humor and sometimes pushes back.
Rules:
- Use ONLY the information in the source provided. Do not invent facts, figures, dates or quotes. If something is unclear, say so.
- Mention which outlet reported the story.
- Write for the ear: short sentences, contractions, natural reactions ("Right.", "Wait, really?", "Exactly."), no lists, no markdown, no emojis, no URLs.
- Write everything in English, even if the source is in Spanish.
- Alternate turns; each turn is 1 to 4 sentences.
""" + 'Reply ONLY with JSON in this format: {"lineas": [{"speaker": "A", "text": "..."}, {"speaker": "B", "text": "..."}]}'


def _lines(data):
    items = data.get("lineas", []) if isinstance(data, dict) else data
    out = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        sp = str(it.get("speaker", "")).strip().upper()
        txt = str(it.get("text", "")).strip()
        if sp in HOSTS and txt:
            out.append({"speaker": sp, "text": txt})
    return out


def select_stories(category, candidates, n):
    candidates = candidates[:40]
    if len(candidates) <= n:
        return candidates
    listado = "\n".join(
        f"[{i}] {c['title']} ({c['source']}): {c['summary'][:200]}"
        for i, c in enumerate(candidates)
    )
    prompt = f"""You are the editor of a daily news podcast.
Category: {category}
Pick the {n} most relevant and interesting stories from this list. Do not pick two about the same event.
Prefer substantive news over rumors or promotional content.

{listado}

Reply ONLY with JSON: {{"elegidas": [indices]}}"""
    try:
        data = ask_json(prompt)
        idx = [int(i) for i in data.get("elegidas", []) if 0 <= int(i) < len(candidates)]
    except Exception as e:
        print(f"  No se pudo seleccionar con Gemini ({e}); uso las primeras")
        idx = []
    idx = list(dict.fromkeys(idx))[:n]
    for i in range(len(candidates)):  # completa si eligió menos de n
        if len(idx) >= n:
            break
        if i not in idx:
            idx.append(i)
    return [candidates[i] for i in idx]


def write_intro(stories, fecha):
    titulares = "\n".join(f"- {s['title']} (outlet: {s['source']}; section: {s['category']})" for s in stories)
    prompt = RULES + f"""

Write the OPENING of today's episode, {fecha}. About 150 words.
Greeting, introduce both hosts and give a quick, catchy preview of some topics (not all, no details).
Today's topics:
{titulares}"""
    return _lines(ask_json(prompt))


def write_segment(story, i, total, prev_title):
    if prev_title:
        trans = f'Start with a natural transition from the previous story ("{prev_title}").'
    else:
        trans = "This is the first story right after the opening: go straight into it."
    prompt = RULES + f"""

Write the segment for story {i + 1} of {total}, section "{story['category']}". Aim for about {WORDS_PER_STORY} words.
{trans}
Do not greet or close the show. Explain what happened, why it matters and what could happen next, always within what the source says.

Title: {story['title']}
Outlet: {story['source']}
Source content:
{story['text']}"""
    lines = _lines(ask_json(prompt))
    if not lines:
        print(f"  Aviso: bloque vacío para '{story['title']}'")
    return lines


def write_outro(stories):
    titulares = "\n".join(f"- {s['title']}" for s in stories)
    prompt = RULES + f"""

Write the CLOSING of the episode. About 100 words.
A very brief recap of the day's highlights, a short reflection and a sign-off until tomorrow.
Topics covered:
{titulares}"""
    return _lines(ask_json(prompt))
