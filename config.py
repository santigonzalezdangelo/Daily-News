from datetime import timezone, timedelta
from urllib.parse import quote_plus

# Argentina no tiene horario de verano: UTC-3 fijo
TZ = timezone(timedelta(hours=-3))

PODCAST_TITLE = "Daily News"
PODCAST_AUTHOR = "Santiago"
PODCAST_DESCRIPTION = "An automatically generated daily podcast covering tech, science, finance and world news."
PODCAST_LANGUAGE = "en-us"

HOSTS = {
    "A": {"name": "Tom", "voice": "en-US-AndrewMultilingualNeural", "gemini_voice": "Charon"},
    "B": {"name": "Ellen", "voice": "en-US-AvaMultilingualNeural", "gemini_voice": "Aoede"},
}

WORDS_PER_STORY = 350  # en inglés se habla un poco más rápido (~160 palabras/min)

# Modelos para escribir el guion: se prueban en orden
MODELS = ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]

# Voz: "gemini" (natural, diálogo) con edge-tts como respaldo, o "edge" solo
TTS_ENGINE = "gemini"
TTS_MODELS = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts"]
CHUNK_WORDS = 1200  # ~7-8 min de audio por pedido a Gemini


def gnews(query, lang="en"):
    """Feed de Google News del último día. lang='es' busca en la edición argentina."""
    if lang == "es":
        params = "hl=es-419&gl=AR&ceid=AR:es-419"
    else:
        params = "hl=en-US&gl=US&ceid=US:en"
    return f"https://news.google.com/rss/search?q={quote_plus(query + ' when:1d')}&{params}"


CATEGORIES = [
    {
        "name": "Technology, AI and Android",
        "count": 4,
        "feeds": [
            "https://www.theverge.com/rss/index.xml",
            "https://techcrunch.com/feed/",
            "https://www.androidauthority.com/feed/",
            "https://feeds.arstechnica.com/arstechnica/index",
            gnews("artificial intelligence"),
            gnews("Android"),
        ],
    },
    {
        "name": "Physics and mathematics",
        "count": 2,
        "feeds": [
            "https://phys.org/rss-feed/physics-news/",
            "https://phys.org/rss-feed/science-news/mathematics/",
            "https://www.quantamagazine.org/feed/",
            gnews("physics breakthrough"),
            gnews("mathematics discovery"),
        ],
    },
    {
        "name": "Finance",
        "count": 2,
        "feeds": [
            "https://www.cnbc.com/id/100003114/device/rss/rss.html",
            gnews("stock market"),
            gnews("economía Argentina dólar", lang="es"),
        ],
    },
    {
        "name": "World and general news",
        "count": 4,
        "feeds": [
            "https://feeds.bbci.co.uk/news/world/rss.xml",
            gnews("war"),
            gnews("celebrities"),
            gnews("odd news"),
        ],
    },
]
