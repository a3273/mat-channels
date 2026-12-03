"""Ispezione ondemand.st: cosa c'e' davvero dietro le pagine /c/<id>.

Uso:
    python scripts/inspect.py --q="sky sport 24" --n=3
    ONDEMAND_COOKIE="..." python scripts/inspect.py --q="sky cinema"

Stampa per ogni canale: stato catalogo, pagina /c/, iframe, m3u8 in
chiaro, window._econfig, script XOR, pattern PNG/zlib/TikTok, fetch()
e script esterni. Serve a decidere se il flusso e' HLS servibile dal
worker v10.56 (/ondemand) o se e' solo decode lato browser.
"""
import json
import os
import re
import sys
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def headers():
    h = {"User-Agent": UA, "Referer": "https://ondemand.st/", "Accept": "*/*"}
    cookie = os.environ.get("ONDEMAND_COOKIE", "").strip()
    if cookie:
        h["Cookie"] = cookie
    return h


def get(url):
    req = urllib.request.Request(url, headers=headers())
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.status, r.read().decode("utf-8", "ignore")


def norm(s):
    return re.sub(r"[^a-z0-9]+", "-", str(s or "").lower()).strip("-")


def arg(name, default):
    for a in sys.argv[1:]:
        if a.startswith("--" + name + "="):
            return a.split("=", 1)[1]
    return default


def main():
    q = norm(arg("q", "sky sport"))
    n = int(arg("n", "3"))

    st, body = get("https://ondemand.st/papi/matches/all")
    print(f"catalogo: HTTP {st} len {len(body)}")
    data = json.loads(body)
    items = data if isinstance(data, list) else (
        data.get("matches") or data.get("channels") or data.get("data") or [])
    print(f"canali totali: {len(items)}")
    hits = [i for i in items if q in norm(i.get("title", ""))]
    print(f"match per '{q}': {len(hits)} -> " +
          ", ".join(f"{i['id']}::{i.get('title')}" for i in hits[:6]))

    for it in hits[:n]:
        cid = str(it["id"])
        print(f"\n=== /c/{cid} ({it.get('title')}) ===")
        try:
            st, b = get("https://ondemand.st/c/" + cid)
        except Exception as e:
            print("ERR", e)
            continue
        print(f"pagina: HTTP {st} len {len(b)}")
        ifr = re.findall(r'<iframe[^>]*src=["\']([^"\']+)["\']', b, re.I)
        print("iframe:", ifr[:4] or "nessuno")
        m3 = re.findall(r'https?://[^"\'\s\\]+\.m3u8[^"\'\s\\]*', b)
        print("m3u8 in chiaro:", m3[:3] or "nessuno")
        print("_econfig:", "SI" if re.search(r'window\._econfig\s*=', b) else "no")
        print("script XOR:", "SI" if re.search(
            r'var\s+\w+=\[[0-9,\s]+\]\s*,\s*\w+=\d+', b) else "no")
        print("png/zlib/tiktok:", "SI" if re.search(
            r'tiktok|\.png|zlib|pako|inflate|decompress', b, re.I) else "no")
        print("fetch():", re.findall(r'fetch\(["\'][^"\']+["\']', b)[:5] or "nessuna")
        print("script ext:", re.findall(
            r'<script[^>]*src=["\']([^"\']+)["\']', b, re.I)[:4] or "nessuno")
        for f in ifr[:2]:
            fu = f if f.startswith("http") else (
                "https:" + f if f.startswith("//") else "https://ondemand.st" + f)
            try:
                st2, b2 = get(fu)
                m2 = re.findall(r'https?://[^"\'\s\\]+\.m3u8[^"\'\s\\]*', b2)
                png = "SI" if re.search(r'tiktok|\.png|zlib|pako|inflate', b2, re.I) else "no"
                print(f"  iframe {fu[:70]}: HTTP {st2} len {len(b2)} "
                      f"m3u8={m2[:2] or 'nessuno'} png/zlib={png}")
            except Exception as e:
                print("  iframe ERR", e)


if __name__ == "__main__":
    main()
