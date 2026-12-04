"""Provider Matchora (matchora.pro / .st / .to) via worker Cloudflare.

URL STABILI: il worker risolve al volo la catena
search(cc=IT) -> schedule live (fx) -> play API con pp-token e polling,
e serve la playlist HLS proxyata (segmenti PNG tiktokcdn decodificati
in /seg). Nessuno id statico: canali ed eventi ruotano, la query e'
l'unica chiave. Campo opzionale "fx" per forzare un evento specifico.
"""

import logging
import os
from urllib.parse import quote

logger = logging.getLogger(__name__)

WORKER_BASE = os.environ.get(
    "MATCHORA_WORKER",
    "https://resolvers.simone-scorrano-2011.workers.dev",
).rstrip("/")


def resolve(channel, stream):
    query = str(stream.get("query") or channel.get("name") or "").strip()
    if not query:
        raise ValueError("Matchora: query mancante")
    url = f"{WORKER_BASE}/matchora?ch={quote(query)}"
    fx = str(stream.get("fx") or "").strip()
    if fx:
        url += f"&fx={quote(fx)}"
    logger.info("Matchora: %s -> %s", channel.get("name"), url)
    return {
        "url": url,
        "provider": "matchora",
        "quality": "HD",
        "headers": {},
        "extra_vlcopts": [
            "network-caching=15000",
            "http-reconnect",
        ],
    }
