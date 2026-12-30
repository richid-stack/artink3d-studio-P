"""Fetch CC0 / CC-BY models from Sketchfab (needs SKETCHFAB_TOKEN) and CC0 assets from Poly Haven."""
import csv, json, os, pathlib, time, urllib.request, urllib.parse

UA = {"User-Agent": "ArtInk3D-asset-fetch/1.0"}
TOK = os.environ.get("SKETCHFAB_TOKEN", "").strip()
cfg = json.load(open("assets/queries.json"))
files, thumbs = pathlib.Path("out"), pathlib.Path("assets/thumbs")
rows = []

def get(url, headers=None, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(10 * (i + 1))

def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)

def sketchfab(slug, q, want=4):
    seen, kept = set(), 0
    for lic in ("cc0", "by"):
        u = "https://api.sketchfab.com/v3/search?" + urllib.parse.urlencode(
            {"type": "models", "downloadable": "true", "license": lic, "q": q, "sort_by": "-likeCount", "count": 24})
        for m in json.loads(get(u))["results"]:
            if kept >= want:
                return
            uid = m["uid"]
            if uid in seen or m.get("isAgeRestricted"):
                continue
            seen.add(uid)
            try:
                imgs = sorted(m["thumbnails"]["images"], key=lambda i: i["width"])
                thumb = next((i for i in imgs if i["width"] >= 600), imgs[-1])["url"]
                if TOK:
                    dl = json.loads(get(f"https://api.sketchfab.com/v3/models/{uid}/download",
                                        {"Authorization": f"Token {TOK}"}))["gltf"]
                    if dl["size"] > 80_000_000:
                        continue
                    save(files / f"{slug}__{uid}.zip", get(dl["url"]))
                save(thumbs / f"{slug}__{uid}.jpg", get(thumb))
            except Exception as e:
                print(f"{slug} {uid}: {e}")
                continue
            rows.append(["sketchfab", slug, uid, m["name"], m["user"]["username"],
                         "CC0" if lic == "cc0" else "CC-BY 4.0", m["viewerUrl"], "yes" if TOK else "no"])
            kept += 1
            time.sleep(2)

def polyhaven(aid, kind):
    info = json.loads(get(f"https://api.polyhaven.com/files/{aid}"))
    if kind == "textures":
        for mp in ("Diffuse", "nor_gl", "Rough"):
            if mp in info:
                save(files / "polyhaven" / aid / f"{mp}.jpg", get(info[mp]["2k"]["jpg"]["url"]))
    else:
        g = info["gltf"]["1k"]["gltf"]
        d = files / "polyhaven" / aid
        save(d / f"{aid}.gltf", get(g["url"]))
        for name, f in g.get("include", {}).items():
            save(d / name, get(f["url"]))
    save(thumbs / f"polyhaven-{kind}__{aid}.png", get(f"https://cdn.polyhaven.com/asset_img/thumbs/{aid}.png?height=400"))
    rows.append(["polyhaven", kind, aid, aid, "Poly Haven", "CC0", f"https://polyhaven.com/a/{aid}", "yes"])

print("Sketchfab token present:", bool(TOK))
for slug, q in cfg["sketchfab"].items():
    try:
        sketchfab(slug, q)
    except Exception as e:
        print(f"{slug}: {e}")
for aid in cfg["polyhaven_textures"]:
    try:
        polyhaven(aid, "textures")
    except Exception as e:
        print(f"{aid}: {e}")
models = json.loads(get("https://api.polyhaven.com/assets?t=models"))
for term in cfg["polyhaven_search"]:
    hits = sorted((k for k, v in models.items() if term in (k + " " + v["name"]).lower()),
                  key=lambda k: -models[k]["download_count"])[:3]
    for aid in hits:
        try:
            polyhaven(aid, "models")
        except Exception as e:
            print(f"{aid}: {e}")
with open("assets/CREDITS.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["site", "group", "id", "title", "author", "license", "source", "downloaded"])
    w.writerows(rows)
print("items", len(rows))
