#!/usr/bin/env python3
"""Probe mat-channels: per ogni query in channels.json chiama il worker
/matchora?ch=<query>&probe=1 e stampa canale trovato (nome + cc) ed esito.
Serve a tarare le query finche' tutte rispondono [IT] e OK m3u8.

Uso:
    python scripts/probe_channels.py
    python scripts/probe_channels.py --worker=https://alt.workers.dev
"""
import json
import pathlib
import re
import sys
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKER = "https://resolvers.simone-scorrano-2011.workers.dev"
for a in sys.argv[1:]:
    if a.startswith("--worker="):
        WORKER = a.split("=", 1)[1].rstrip("/")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "mat-probe/1.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return r.read().decode("utf-8", "ignore")


def main():
    data = json.loads((ROOT / "channels.json").read_text(encoding="utf-8"))
    ok = ko = 0
    for ch in data["channels"]:
        for st in ch["streams"]:
            q = st.get("query") or ch["name"]
            url = f"{WORKER}/matchora?ch={urllib.parse.quote(q)}&probe=1"
            try:
                out = get(url)
            except Exception as e:
                print(f"{ch['name']:<18} q={q!r:<20} ERR {e}")
                ko += 1
                continue
            m = re.search(r"canale: (\S+) (.+?) \[([A-Z]{2})\]", out)
            found = f"{m.group(2)} [{m.group(3)}]" if m else "nessun canale"
            good = "OK m3u8" in out
            ok += good
            ko += (not good)
            print(f"{ch['name']:<18} q={q!r:<20} -> {'OK ' if good else 'KO '} {found}")
            if not good:
                for line in out.splitlines():
                    if line.startswith(("play[", "ESITO", "pp[")):
                        print("    ", line[:130])
    print(f"\nTotale: {ok} OK / {ko} KO")


if __name__ == "__main__":
    main()
