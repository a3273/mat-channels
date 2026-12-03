"""Provider OnDemand (ondemand.st, ex DAMITV).

Gli ID canale NON sono statici: il catalogo vive su
ondemand.st/papi/matches/all e viene letto alla generazione della
playlist (GitHub Actions ogni 6h), quindi gli ID ruotanti non rompono
nulla. L'URL pubblicato e' STABILE: punta al worker Cloudflare
(endpoint /ondemand?id=..., v10.56+) che apre /c/<id>, estrae e
verifica l'm3u8 e proxya i segmenti al volo.

Opzioni ambiente:
  ONDEMAND_WORKER   base del worker (default: resolvers...workers.dev)
  ONDEMAND_COOKIE   cookie di sessione, se ondemand.st da' 403 dagli IP
                    datacenter (GitHub Actions). Secret omonimo in Actions.

Campo opzionale in channels.json: "ond_id": "<id>" nello stream forza
l'ID senza consultare il catalogo (utile se un titolo cambia nome).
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
CATALOG_URL = "https://ondemand.st/papi/matches/all"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

_CACHE = {"t": 0.0, "items": None}


def _norm(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-")


def _headers():
    h = {
        "User-Agent": UA,
        "Referer": "https://ondemand.st/",
        "Accept": "application/json",
    }
    cookie = os.environ.get("ONDEMAND_COOKIE", "").strip()
    if cookie:
        h["Cookie"] = cookie
    return h


def _fetch_catalog():
    now = time.time()
    if _CACHE["items"] is not None and now - _CACHE["t"] < 900:
        return _CACHE["items"]
    req = urllib.request.Request(CATALOG_URL, headers=_headers())
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8", "ignore"))
    if isinstance(data, dict):
        items = data.get("matches") or data.get("channels") or data.get("data") or []
    else:
        items = data
    items = [i for i in items if isinstance(i, dict) and i.get("id")]
    if not items:
        raise ValueError("OnDemand: catalogo vuoto o non parsato")
    _CACHE["t"] = now
    _CACHE["items"] = items
    return items


def resolve(channel, stream):
    static_id = str(stream.get("ond_id") or "").strip()
    if static_id:
        cid, title = static_id, channel.get("name", "")
    else:
        query = _norm(stream.get("query") or channel.get("name"))
        if not query:
            raise ValueError("OnDemand: query mancante")
        items = _fetch_catalog()
        best = None
        for it in items:
            t = _norm(it.get("title") or it.get("name"))
            if t and (query == t or query in t):
                best = it
                break
        if best is None:
            qtok = [x for x in query.split("-") if x]
            for it in items:
                t = _norm(it.get("title") or it.get("name"))
                if qtok and all(x in t for x in qtok):
                    best = it
                    break
        if best is None:
            raise ValueError(f"OnDemand: nessun match per '{query}'")
        cid, title = str(best["id"]), best.get("title", "")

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
