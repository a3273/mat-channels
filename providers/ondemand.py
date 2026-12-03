"""Provider OnDemand (ondemand.st, ex DAMITV) - v2.

Catalogo CORRETTO: /papi/tv-list (i 535 canali Live TV, 37 Italy).
/papi/matches/all contiene solo match live + pochi 24/7: NON usarlo per i canali.

Ogni stream in channels.json puo' avere "ond_id" (hash di tv-list): se presente
viene usato direttamente, altrimenti si cerca per nome nel catalogo.
L'URL pubblicato punta al worker: /ondemand?id=<hash> (worker v10.57+).
"""

import json
import logging
import os
import re
import time
import urllib.request

logger = logging.getLogger(__name__)

WORKER_BASE = os.environ.get(
    "ONDEMAND_WORKER",
    "https://resolvers.simone-scorrano-2011.workers.dev",
).rstrip("/")
TVLIST_URL = "https://ondemand.st/papi/tv-list"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

_CACHE = {"t": 0.0, "items": None}


def _norm(s):
    s = re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-")
    return re.sub(r"-italy$", "", s)


def _headers():
    h = {"User-Agent": UA, "Referer": "https://ondemand.st/livetv",
         "Accept": "application/json"}
    cookie = os.environ.get("ONDEMAND_COOKIE", "").strip()
    if cookie:
        h["Cookie"] = cookie
    return h


def _fetch_catalog():
    now = time.time()
    if _CACHE["items"] is not None and now - _CACHE["t"] < 900:
        return _CACHE["items"]
    req = urllib.request.Request(TVLIST_URL, headers=_headers())
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8", "ignore"))
    items = [c for c in (data.get("channels") or []) if isinstance(c, dict) and c.get("id")]
    if not items:
        raise ValueError("OnDemand: tv-list vuoto")
    _CACHE["t"] = now
    _CACHE["items"] = items
    return items


def resolve(channel, stream):
    cid = str(stream.get("ond_id") or "").strip()
    title = channel.get("name", "")
    if not cid:
        query = _norm(stream.get("query") or channel.get("name"))
        if not query:
            raise ValueError("OnDemand: query mancante")
        items = _fetch_catalog()
        best = None
        for it in items:
            t = _norm(it.get("name"))
            if t and (query == t or query in t):
                best = it
                break
        if best is None:
            qtok = [x for x in query.split("-") if x]
            for it in items:
                t = _norm(it.get("name"))
                if qtok and all(x in t for x in qtok):
                    best = it
                    break
        if best is None:
            raise ValueError(f"OnDemand: nessun match tv-list per '{query}'")
        cid, title = str(best["id"]), best.get("name", "")
    logger.info("OnDemand: %s -> id %s (%s)", channel.get("name"), cid, title)
    return {
        "url": f"{WORKER_BASE}/ondemand?id={cid}",
        "provider": "ondemand",
        "quality": "HD",
        "headers": {},
        "extra_vlcopts": [
            "network-caching=15000",
            "http-reconnect",
            "http-user-agent=" + UA,
        ],
    }
