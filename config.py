from datetime import timezone, timedelta
from urllib.parse import quote_plus

# Argentina no tiene horario de verano: UTC-3 fijo
TZ = timezone(timedelta(hours=-3))

PODCAST_TITLE = "Noticias del día"
PODCAST_AUTHOR = "Santiago"
PODCAST_DESCRIPTION = "Podcast diario generado automáticamente con las noticias de tecnología, ciencia, finanzas y actualidad."

HOSTS = {
    "A": {"name": "Tomás", "voice": "es-AR-TomasNeural"},
    "B": {"name": "Elena", "voice": "es-AR-ElenaNeural"},
}

WORDS_PER_STORY = 330  # 12 noticias x 330 palabras ≈ 25 min

# Se prueban en orden: si uno no existe o no está en tu capa gratis, pasa al siguiente
MODELS = ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]


def gnews(query):
    """Feed RSS de Google Noticias para una búsqueda, solo del último día."""
    q = quote_plus(f"{query} when:1d")
    return f"https://news.google.com/rss/search?q={q}&hl=es-419&gl=AR&ceid=AR:es-419"


CATEGORIES = [
    {
        "name": "Tecnología, IA y Android",
        "count": 4,
        "feeds": [
            "https://www.xataka.com/feedburner.xml",
            "https://www.xatakandroid.com/feedburner.xml",
            "https://www.theverge.com/rss/index.xml",
            "https://www.androidauthority.com/feed/",
            "https://feeds.arstechnica.com/arstechnica/index",
            gnews("inteligencia artificial"),
            gnews("Android"),
        ],
    },
    {
        "name": "Física y matemática",
        "count": 2,
        "feeds": [
            "https://phys.org/rss-feed/physics-news/",
            "https://phys.org/rss-feed/science-news/mathematics/",
            "https://www.quantamagazine.org/feed/",
            gnews("física descubrimiento"),
            gnews("matemática"),
        ],
    },
    {
        "name": "Finanzas",
        "count": 2,
        "feeds": [
            "https://www.cnbc.com/id/100003114/device/rss/rss.html",
            gnews("mercados financieros"),
            gnews("economía Argentina dólar"),
        ],
    },
    {
        "name": "Actualidad general",
        "count": 4,
        "feeds": [
            "https://feeds.bbci.co.uk/mundo/rss.xml",
            "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada",
            gnews("guerra"),
            gnews("famosos"),
        ],
    },
]