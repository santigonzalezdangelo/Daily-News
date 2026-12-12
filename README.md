# Podcast de Noticias Diario

Sistema que genera automáticamente un podcast de noticias todos los días. Busca las novedades en distintas fuentes y escribe con IA un guion conversado entre dos conductores. Después lo convierte en audio, en inglés, y lo publica como feed de podcast, para escucharlo desde cualquier app.

Funciona sin costo: todo corre con herramientas gratuitas o capas gratis de servicios.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Gemini](https://img.shields.io/badge/LLM-Gemini-8E75B2?logo=googlegemini&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/CI-GitHub%20Actions-2088FF?logo=githubactions&logoColor=white)
![FFmpeg](https://img.shields.io/badge/Audio-FFmpeg-007808?logo=ffmpeg&logoColor=white)

## Qué hace

Cada mañana, sin intervención manual:

1. **Recolecta noticias** de más de 15 fuentes RSS, entre medios y búsquedas de Google Noticias.
2. **Filtra y elimina duplicados.** Descarta las notas viejas y, cuando varios medios publican el mismo hecho, deja una sola versión.
3. **Selecciona las 12 noticias más relevantes** con Gemini, repartidas en cuatro categorías.
4. **Escribe un guion conversado** entre dos conductores, Tom y Ellen, en inglés. Usa solo la información de las fuentes.
5. **Genera el audio** con la voz de Gemini (diálogo natural entre dos voces), con edge-tts como respaldo, y lo normaliza con FFmpeg.
6. **Publica el episodio** en un feed RSS de podcast.

El resultado es un episodio de unos 25 minutos, disponible en Pocket Casts, AntennaPod o Apple Podcasts.

### Contenido de cada episodio

| Categoría | Noticias |
|---|:---:|
| Technology, AI and Android | 4 |
| Physics and mathematics | 2 |
| Finance | 2 |
| World and general news | 4 |

## Arquitectura

```mermaid
flowchart LR
    A[GitHub Actions<br/>cron diario] --> B[fetch.py<br/>RSS, extracción<br/>y deduplicado]
    B --> C[script.py<br/>Gemini: selección<br/>y guion]
    C --> D[tts.py<br/>edge-tts + FFmpeg]
    D --> E[GitHub Releases<br/>MP3]
    E --> F[publish.py<br/>feed.xml]
    F --> G[GitHub Pages]
    G --> H[App de podcasts]
```

## Tecnologías

| Etapa | Tecnología |
|---|---|
| Noticias | `feedparser` para leer los feeds y `trafilatura` para extraer el texto completo de cada nota |
| Deduplicado | `rapidfuzz` (similitud de títulos) |
| Guion | API de Google Gemini (`google-genai`) con salida JSON estructurada |
| Voz | Gemini TTS (multi-speaker) y `edge-tts` como respaldo |
| Audio | FFmpeg: concatenación, silencios entre intervenciones y normalización a -16 LUFS |
| Automatización | GitHub Actions (cron) |
| Hosting | GitHub Releases para los MP3 y GitHub Pages para el feed |

## Estructura del proyecto

```
├── config.py            # Temas, fuentes RSS, conductores, voces y modelos
├── fetch.py             # Recolección, filtrado por fecha y deduplicado
├── script.py            # Selección de noticias y escritura del guion con Gemini
├── tts.py               # Síntesis de voz y armado del MP3
├── main.py              # Orquesta todo el proceso
├── publish.py           # Genera docs/feed.xml a partir del historial
├── requirements.txt
├── docs/                # Publicado por GitHub Pages (feed.xml, episodes.json)
└── .github/workflows/
    └── daily.yml        # Ejecución diaria
```

## Instalación

### Requisitos

- Python 3.12 o superior
- FFmpeg
- Una API key gratuita de [Google AI Studio](https://aistudio.google.com)

### Ejecución local

```bash
git clone https://github.com/santigonzalezdangelo/Daily-News.git
cd Daily-News
pip install -r requirements.txt
```

Crear un archivo `.env` en la raíz:

```
GEMINI_API_KEY=tu_api_key
```

Ejecutar:

```bash
python main.py --test --solo-guion   # 4 noticias, solo el guion (output/guion.txt)
python main.py --test                # 4 noticias con audio
python main.py                       # episodio completo
```

### Automatización con GitHub

1. En **Settings > Secrets and variables > Actions**, agregar el secret `GEMINI_API_KEY`.
2. En **Settings > Actions > General**, activar *Read and write permissions*.
3. En **Settings > Pages**, publicar desde la rama `main`, carpeta `/docs`.
4. Probarlo desde **Actions > Podcast diario > Run workflow**.
5. En la app de podcasts, suscribirse con esta URL:

```
https://santigonzalezdangelo.github.io/Daily-News/feed.xml
```

## Personalización

Todo se configura en `config.py`:

- **Temas y fuentes:** editar `CATEGORIES`. Con `gnews("búsqueda")` se puede sumar cualquier tema a través de Google Noticias.
- **Cantidad de noticias:** el campo `count` de cada categoría.
- **Duración:** `WORDS_PER_STORY`. En inglés, unas 160 palabras equivalen a un minuto de audio.
- **Conductores y voces:** `HOSTS`. Las voces disponibles se listan con `edge-tts --list-voices`.
- **Horario:** el `cron` de `.github/workflows/daily.yml`. Está en UTC; la hora de Argentina es UTC-3.

## Decisiones de diseño

- **El guion se escribe por partes.** Cada noticia se genera en una llamada separada, porque pedir 4.000 palabras de una sola vez produce textos cortos y repetitivos.
- **Control de alucinaciones.** El prompt obliga al modelo a usar solo la información de la fuente y a citar el medio.
- **Tolerancia a fallos.** Si un feed no responde, se saltea. Si Gemini devuelve un error de límite (429), se reintenta con espera. Si un modelo no está disponible, se prueba el siguiente de la lista.
- **Sin servidores propios.** Todo corre en GitHub, sin necesidad de tener una computadora prendida.

## Limitaciones

- `edge-tts` usa el servicio de lectura en voz alta de Microsoft Edge. No es una API oficial y podría dejar de funcionar.
- En la capa gratuita de Gemini, Google puede usar los datos enviados para mejorar sus productos. En este caso solo se envían noticias públicas.
- El contenido lo genera una IA a partir de las fuentes citadas en la descripción de cada episodio, y puede contener errores.

---

Desarrollado por Santiago González D'Angelo, estudiante de Ingeniería en Sistemas de Información (UTN FRLP).