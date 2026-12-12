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

RULES = f"""Sos el guionista de un podcast diario de noticias en español rioplatense (voseo, tono cercano pero informado).
Conductores:
- {A} (speaker "A"): lleva el hilo y explica las noticias con claridad.
- {B} (speaker "B"): hace preguntas, suma contexto, opina con humor moderado y a veces discute.
Reglas:
- Usá SOLO la información de la fuente que te paso. No inventes datos, cifras, fechas ni citas. Si falta información, decilo.
- Mencioná de qué medio sale la noticia.
- Escribí para ser escuchado: oraciones cortas, nada de listas, markdown, emojis ni URLs.
- Si la fuente está en inglés, contala en español.
- Alterná turnos; cada intervención tiene entre 1 y 4 oraciones.
""" + 'Respondé SOLO con JSON con este formato: {"lineas": [{"speaker": "A", "text": "..."}, {"speaker": "B", "text": "..."}]}'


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
    prompt = f"""Sos editor de un podcast de noticias para un oyente argentino.
Categoría: {category}
Elegí las {n} noticias más relevantes e interesantes de esta lista. No elijas dos sobre el mismo hecho.
Preferí noticias con sustancia por sobre rumores o publicidad.

{listado}

Respondé SOLO con JSON: {{"elegidas": [índices]}}"""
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
    titulares = "\n".join(f"- {s['title']} (medio: {s['source']}; sección: {s['category']})" for s in stories)
    prompt = RULES + f"""

Escribí la APERTURA del episodio de hoy, {fecha}. Unas 150 palabras.
Saludo, presentación de los dos conductores y un adelanto rápido y atractivo de algunos temas (no todos, sin detalles).
Temas del día:
{titulares}"""
    return _lines(ask_json(prompt))


def write_segment(story, i, total, prev_title):
    if prev_title:
        trans = f'Empezá con una transición natural desde la noticia anterior ("{prev_title}").'
    else:
        trans = "Es la primera noticia después de la apertura: entrá directo al tema."
    prompt = RULES + f"""

Escribí el bloque de la noticia {i + 1} de {total}, categoría "{story['category']}". Apuntá a unas {WORDS_PER_STORY} palabras.
{trans}
No saludes ni cierres el programa. Explicá qué pasó, por qué importa y qué puede pasar después, siempre dentro de lo que dice la fuente.

Título: {story['title']}
Medio: {story['source']}
Contenido de la fuente:
{story['text']}"""
    lines = _lines(ask_json(prompt))
    if not lines:
        print(f"  Aviso: bloque vacío para '{story['title']}'")
    return lines


def write_outro(stories):
    titulares = "\n".join(f"- {s['title']}" for s in stories)
    prompt = RULES + f"""

Escribí el CIERRE del episodio. Unas 100 palabras.
Un repaso muy breve de lo más importante del día, una reflexión corta y la despedida hasta mañana.
Temas que se trataron:
{titulares}"""
    return _lines(ask_json(prompt))