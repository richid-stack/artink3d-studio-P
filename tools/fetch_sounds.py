"""Fetch CC0 audio listed in sounds/queries.json through the Openverse API (no key needed)."""
import json, pathlib, time, csv, urllib.request, urllib.parse

UA = {"User-Agent": "ArtInk3D-sound-fetch/1.0 (https://github.com/richid-stack/artink3d-studio-p)"}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()

rows, out = [], pathlib.Path("sounds/library")
for slug, cfg in json.load(open("sounds/queries.json")).items():
    url = "https://api.openverse.org/v1/audio/?" + urllib.parse.urlencode(
        {"q": cfg["q"], "license": "cc0", "page_size": 20})
    try:
        results = json.loads(get(url))["results"]
    except Exception as e:
        print(f"{slug}: search failed: {e}")
        continue
    kept = 0
    for r in results:
        secs = (r.get("duration") or 0) / 1000
        if kept >= cfg["max"] or r.get("license") != "cc0" or secs < cfg.get("min_seconds", 0) or secs > 400:
            continue
        try:
            data = get(r["url"])
        except Exception as e:
            print(f"{slug}: {r['id']}: {e}")
            continue
        if len(data) > 12_000_000:
            continue
        path = out / slug / f"{r['id']}.mp3"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        rows.append([str(path), r.get("title"), r.get("creator"), r["license"], r.get("foreign_landing_url"), round(secs, 1)])
        kept += 1
        time.sleep(1)
    print(f"{slug}: {kept} of {len(results)} results kept")
    time.sleep(4)  # anonymous rate limit

out.mkdir(parents=True, exist_ok=True)
with open(out / "CREDITS.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "title", "creator", "license", "source", "seconds"])
    w.writerows(rows)
if not rows:
    raise SystemExit("nothing downloaded")
