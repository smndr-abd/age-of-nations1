"""Map data: downloads Natural Earth (province + country level) once, simplifies it, caches it."""
import json, os, ssl, subprocess, urllib.request

BASE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
FILES = {"a1": "ne_10m_admin_1_states_provinces.geojson", "a0": "ne_50m_admin_0_countries.geojson"}
DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
CACHE = os.path.join(DIR, "world_cache.json")
G = 0.05  # base grid in degrees; all coordinates are stored as integer multiples of G


def download(url, dest):
    """certifi if available, otherwise curl (macOS curl uses the system certificates)."""
    try:
        try:
            import certifi
            ctx = ssl.create_default_context(cafile=certifi.where())
        except ImportError:
            ctx = ssl.create_default_context()
        with urllib.request.urlopen(url, context=ctx, timeout=120) as r, open(dest, "wb") as f:
            f.write(r.read())
    except Exception as e:
        print("  python download failed (%s) - trying curl" % e)
        if os.path.exists(dest): os.remove(dest)
        subprocess.run(["curl", "-L", "-f", "-o", dest, url], check=True)


def snap(ring):
    out, last = [], None
    for x, y in ring:  # world coords: x = lon, y = -lat
        q = (round(x / G), round(y / G))
        if q != last:
            out.append(q); last = q
    if len(out) > 1 and out[0] == out[-1]: out.pop()
    return out


def build_cache():
    os.makedirs(DIR, exist_ok=True)
    paths = {}
    for k, f in FILES.items():
        dest = os.path.join(DIR, f)
        if not os.path.exists(dest):
            print("Downloading %s (one time only)..." % f)
            download(BASE + f, dest)
        paths[k] = dest
    print("Processing map (one time only, ~20s)...")
    with open(paths["a0"], encoding="utf-8") as f:
        a0 = json.load(f)
    countries = {}
    for ft in a0["features"]:
        p = ft["properties"]
        countries[p["ADM0_A3"]] = {"name": p["NAME"], "pop": p["POP_EST"] or 0, "gdp": p["GDP_MD"] or 0}
    with open(paths["a1"], encoding="utf-8") as f:
        a1 = json.load(f)
    provs = []
    for ft in a1["features"]:
        p, g = ft["properties"], ft["geometry"]
        c = p["adm0_a3"]
        if g is None or c == "ATA": continue
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        rings = []
        for poly in polys:
            r = snap([(x, -y) for x, y in poly[0]])
            if len(r) >= 3: rings.append([v for pt in r for v in pt])
        if not rings: continue
        countries.setdefault(c, {"name": p.get("admin") or c, "pop": 2e5, "gdp": 1000})
        provs.append({"n": p.get("name_en") or p.get("name") or "?", "c": c, "r": rings})
    with open(CACHE, "w") as f:
        json.dump({"countries": countries, "provinces": provs}, f)
    print("Map ready: %d provinces." % len(provs))


def load():
    if not os.path.exists(CACHE): build_cache()
    with open(CACHE) as f:
        return json.load(f)
