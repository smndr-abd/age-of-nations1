"""Game rules and state. No pygame in here, so it can be tested and simulated headlessly."""
import colorsys, math, random
from collections import deque
from types import SimpleNamespace as NS
from mapdata import G

RNG = random.Random()
LODS = (1, 3, 8)  # level-of-detail grid factors (0.05, 0.15, 0.4 degrees)


def make_lod(flat, f):
    pts, last = [], None
    for i in range(0, len(flat), 2):
        q = (round(flat[i] / f), round(flat[i + 1] / f))
        if q != last:
            pts.append((q[0] * f * G, q[1] * f * G)); last = q
    if len(pts) > 1 and pts[0] == pts[-1]: pts.pop()
    return pts


def shoelace(r):
    n = len(r)
    return abs(sum(r[i][0] * r[(i + 1) % n][1] - r[(i + 1) % n][0] * r[i][1] for i in range(n))) / 2


def in_ring(x, y, ring):
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi: inside = not inside
        j = i
    return inside


class World:
    COST = {"market": 30, "barracks": 25, "fort": 40}

    def __init__(s, d):
        s.log, s.turn, s.player, s.dirty, s.aid, s.armies, s.over = [], 0, None, True, 0, [], None
        s.alert, s.ver, s.diff = False, 0, 1  # alert pauses auto-play, ver = map version, diff = difficulty 0/1/2
        cids = sorted({p["c"] for p in d["provinces"]})
        s.nations, idx = [], {}
        for i, c in enumerate(cids):
            info = d["countries"].get(c) or {"name": c, "pop": 2e5, "gdp": 1000}
            r = random.Random(c)
            col = tuple(int(v * 255) for v in colorsys.hsv_to_rgb((i * .61803) % 1, r.uniform(.4, .65), r.uniform(.72, .92)))
            s.nations.append(NS(id=i, cid=c, name=info["name"], color=col, gold=10.0, wars={}, allies=set(), alive=True,
                                pop=max(info["pop"], 2e5) / 1e6, gdp=max(info["gdp"], 1000), cap=0))
            idx[c] = i
        s.provs, s.flat = [], []
        for j, pd in enumerate(d["provinces"]):
            lods = [[make_lod(r, f) for r in pd["r"]] for f in LODS]
            rings = lods[0]
            boxes = [(min(x for x, _ in r), min(y for _, y in r), max(x for x, _ in r), max(y for _, y in r)) for r in rings]
            big = max(range(len(rings)), key=lambda i: shoelace(rings[i]))
            b = boxes[big]
            s.provs.append(NS(id=j, name=pd["n"], lods=lods, boxes=boxes,
                              bbox=(min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)),
                              cen=((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), area=max(sum(shoelace(r) for r in rings), 1e-4),
                              owner=idx[pd["c"]], ctrl=idx[pd["c"]], land=set(), sea=set(), adj=set(), pop=0, income=0, manp=0, manpmax=0,
                              bld={"market": 0, "barracks": 0, "fort": 0}, bi=0, bm=0))
            s.flat.append(pd["r"])
        s._economy(); s._adjacency(); s._grid(); s.rebuild(); s.compute_labels()
        for n in s.nations:
            ps = s.by_owner[n.id]; tot = sum(p.area for p in ps)
            cx = sum(p.cen[0] * p.area for p in ps) / tot; cy = sum(p.cen[1] * p.area for p in ps) / tot
            cap = min(ps, key=lambda p: (p.cen[0] - cx) ** 2 + (p.cen[1] - cy) ** 2)
            n.cap = cap.id
            s.new_army(n.id, cap.id, max(3, round(math.sqrt(n.pop) * 3)))
        s.recount()

    # ---------- setup ----------
    def _economy(s):
        by = {}
        for p in s.provs: by.setdefault(p.owner, []).append(p)
        for o, ps in by.items():
            n = s.nations[o]; w = [p.area ** .6 for p in ps]; tw = sum(w)
            inc = 1 + math.sqrt(n.gdp) / 50
            for p, x in zip(ps, w):
                p.pop = n.pop * x / tw; p.income = inc * x / tw; p.manpmax = p.manp = max(.5, p.pop * 3); p.bi, p.bm = p.income, p.manpmax

    def _adjacency(s):
        ed = {}  # shared border segments between provinces (used to draw national borders)
        for p in s.provs:
            p.shared = []
            for r in s.flat[p.id]:
                n = len(r) // 2
                for i in range(n):
                    j = (i + 1) % n
                    a, b = (r[2 * i], r[2 * i + 1]), (r[2 * j], r[2 * j + 1])
                    if a == b: continue
                    k = (a, b) if a < b else (b, a)
                    o = ed.setdefault(k, p.id)
                    if o != p.id:
                        seg = (a[0] * G, a[1] * G, b[0] * G, b[1] * G)
                        p.shared.append((seg, o)); s.provs[o].shared.append((seg, p.id))
        del ed
        vt, cells = {}, {}
        for p in s.provs:
            for r in s.flat[p.id]:
                for i in range(0, len(r), 2):
                    u, v = r[i], r[i + 1]; key = (u + 4000) * 10000 + v + 2000
                    o = vt.setdefault(key, p.id)
                    if o != p.id: p.land.add(o); s.provs[o].land.add(p.id)
                    if i % 8 == 0: cells.setdefault((u // 30, v // 30), set()).add(p.id)
        comp, cid = {}, 0
        for p in s.provs:
            if p.id in comp: continue
            comp[p.id] = cid; st = [p.id]
            while st:
                for q in s.provs[st.pop()].land:
                    if q not in comp: comp[q] = cid; st.append(q)
            cid += 1
        for ids in cells.values():
            ids = list(ids)
            for a in ids:
                for b in ids:
                    if comp[a] != comp[b]: s.provs[a].sea.add(b)
        for cm in range(cid):  # islands with no sea link yet: connect to the 2 nearest foreign provinces
            mem = [p for p in s.provs if comp[p.id] == cm]
            if any(p.sea for p in mem): continue
            rep = max(mem, key=lambda p: p.area)
            near = sorted((o for o in s.provs if comp[o.id] != cm),
                          key=lambda o: (o.cen[0] - rep.cen[0]) ** 2 + (o.cen[1] - rep.cen[1]) ** 2)[:2]
            for o in near: rep.sea.add(o.id); o.sea.add(rep.id)
        for p in s.provs: p.sea -= p.land; p.adj = p.land | p.sea

    def _grid(s):
        s.grid = {}
        for p in s.provs:
            for cx in range(int(p.bbox[0] // 5), int(p.bbox[2] // 5) + 1):
                for cy in range(int(p.bbox[1] // 5), int(p.bbox[3] // 5) + 1): s.grid.setdefault((cx, cy), []).append(p)

    def hit(s, x, y):
        best = None
        for p in s.grid.get((int(x // 5), int(y // 5)), []):
            if p.bbox[0] <= x <= p.bbox[2] and p.bbox[1] <= y <= p.bbox[3]:
                for r, b in zip(p.lods[0], p.boxes):
                    if b[0] <= x <= b[2] and b[1] <= y <= b[3] and in_ring(x, y, r):
                        if best is None or p.area < best.area: best = p
                        break
        return best

    # ---------- bookkeeping ----------
    def say(s, t): s.log = (s.log + [t])[-7:]

    def note(s, t, *ids):
        if s.player in ids:
            s.say(t)
            if "declared war" in t or t.startswith("Battle"): s.alert = True

    def rebuild(s):
        s.by_owner = {n.id: [] for n in s.nations}
        s.inc = [0.0] * len(s.nations)
        for p in s.provs:
            s.by_owner[p.owner].append(p)
            if p.ctrl == p.owner: s.inc[p.owner] += p.income
            else: s.inc[p.ctrl] += .5 * p.income
        s.dirty = True; s.ver += 1

    def recount(s):
        s.tr = {}
        for a in s.armies: s.tr[a.owner] = s.tr.get(a.owner, 0) + a.size

    def troops(s, n): return s.tr.get(n, 0)
    def power(s, n): return s.tr.get(n, 0) + s.nations[n].gold / 2
    def upkeep(s, n): return .15 * s.troops(n)

    def compute_labels(s):
        seen, best = set(), {}
        for p in s.provs:
            if p.id in seen: continue
            o, comp, st = p.owner, [p.id], [p.id]; seen.add(p.id)
            while st:
                for q in s.provs[st.pop()].land:
                    if q not in seen and s.provs[q].owner == o: seen.add(q); comp.append(q); st.append(q)
            a = sum(s.provs[i].area for i in comp)
            if o not in best or a > best[o][0]: best[o] = (a, comp)
        s.labels = []
        for o, (a, comp) in best.items():
            ps = [s.provs[i] for i in comp]
            s.labels.append((s.nations[o].name, sum(p.cen[0] * p.area for p in ps) / a, sum(p.cen[1] * p.area for p in ps) / a,
                             min(max(p.bbox[2] for p in ps) - min(p.bbox[0] for p in ps), 3 * math.sqrt(a))))

    def new_army(s, n, loc, size):
        s.aid += 1
        a = NS(id=s.aid, owner=n, loc=loc, size=size, path=[], dead=False)
        s.armies.append(a); return a

    # ---------- access and pathfinding ----------
    def friends(s, n): return {n} | s.nations[n].allies
    def hostile(s, n, pid): p = s.provs[pid]; w = s.nations[n].wars; return p.owner in w or p.ctrl in w
    def accessible(s, n, pid):
        ok = s.friends(n) | set(s.nations[n].wars); p = s.provs[pid]
        return p.owner in ok or p.ctrl in ok

    def route(s, n, src, dst):
        if src == dst: return []
        prev, dq = {src: None}, deque([src])
        while dq:
            c = dq.popleft()
            for q in s.provs[c].adj:
                if q in prev or not s.accessible(n, q): continue
                prev[q] = c
                if q == dst:
                    path = []
                    while q != src: path.append(q); q = prev[q]
                    return path[::-1]
                dq.append(q)
        return []

    def front_path(s, n, src):
        """Path to the nearest hostile province (last element is the hostile one)."""
        prev, dq = {src: None}, deque([src])
        while dq:
            c = dq.popleft()
            for q in s.provs[c].adj:
                if q in prev: continue
                if s.hostile(n, q):
                    prev[q] = c; path = []
                    while q != src: path.append(q); q = prev[q]
                    return path[::-1]
                if s.accessible(n, q): prev[q] = c; dq.append(q)
        return []

    # ---------- diplomacy ----------
    def declare(s, a, b):
        A, B = s.nations[a], s.nations[b]
        if a == b or b in A.wars: return
        A.allies.discard(b); B.allies.discard(a)
        A.wars[b] = B.wars[a] = s.turn
        s.note(f"{A.name} declared war on {B.name}!", a, b)
        for x in list(B.allies):
            if x != a and x not in A.allies: s.join(x, a)
        for x in list(A.allies):
            if x != b and x not in B.allies and RNG.random() < .5: s.join(x, b)

    def join(s, x, e):
        X, E = s.nations[x], s.nations[e]
        if e in X.wars or e in X.allies: return
        X.wars[e] = E.wars[x] = s.turn
        s.note(f"{X.name} joins the war against {E.name}.", x, e)

    def ally(s, a, b):
        s.nations[a].allies.add(b); s.nations[b].allies.add(a)
        s.note(f"{s.nations[a].name} and {s.nations[b].name} are now allies.", a, b)

    def ai_accepts_peace(s, acceptor, proposer):
        dur = s.turn - s.nations[acceptor].wars.get(proposer, s.turn)
        return s.power(acceptor) < 1.1 * s.power(proposer) or dur > 24 or RNG.random() < .15

    def peace(s, a, b):
        A, B = s.nations[a], s.nations[b]
        A.wars.pop(b, None); B.wars.pop(a, None)
        for p in s.provs:
            if p.ctrl != p.owner and ((p.owner == b and p.ctrl == a) or (p.owner == a and p.ctrl == b)): p.owner = p.ctrl
        s.rebuild(); s.note(f"Peace between {A.name} and {B.name}.", a, b)
        for n in (a, b): s.check_dead(n)
        for ar in s.armies:  # expel armies that are now in foreign territory
            if ar.owner in (a, b) and not s.accessible(ar.owner, ar.loc):
                ar.path = []; ps = s.by_owner[ar.owner]
                if ps: ar.loc = s.nations[ar.owner].cap if s.provs[s.nations[ar.owner].cap].owner == ar.owner else ps[0].id

    def check_dead(s, n):
        if s.nations[n].alive and not s.by_owner[n]: s.kill(n)

    def kill(s, n):
        N = s.nations[n]; N.alive = False
        for a in s.armies:
            if a.owner == n: a.dead = True
        s.armies = [a for a in s.armies if not a.dead]
        for o in list(N.wars): s.nations[o].wars.pop(n, None)
        for o in list(N.allies): s.nations[o].allies.discard(n)
        N.wars.clear(); N.allies.clear()
        s.say(f"{N.name} has been destroyed.")
        if n == s.player: s.over = "DEFEAT - your nation has fallen."
        elif s.player is not None and sum(x.alive for x in s.nations) == 1: s.over = "VICTORY - you rule the world!"

    # ---------- military and economy ----------
    def recruit(s, n, loc, k):
        p, N = s.provs[loc], s.nations[n]
        if p.owner != n or p.ctrl != n: return s.note("You can only recruit in provinces you control.", n)
        k = min(k, int(p.manp))
        if k < 1: return s.note("No manpower left in this province.", n)
        if N.gold < 2 * k: k = int(N.gold // 2)
        if k < 1: return s.note("Not enough gold.", n)
        N.gold -= 2 * k; p.manp -= k
        s.new_army(n, loc, k); s.merge()

    def build(s, n, pid, kind):
        p, N = s.provs[pid], s.nations[n]
        if p.owner != n or p.ctrl != n: return s.note("You can only build in provinces you control.", n)
        lv = p.bld[kind]
        if lv >= 3: return s.note(f"{kind.title()} is already at the maximum level.", n)
        cost = s.COST[kind] * (lv + 1)
        if N.gold < cost: return s.note(f"Not enough gold ({cost} needed).", n)
        N.gold -= cost; p.bld[kind] = lv + 1
        s.apply_buildings(p); s.rebuild(); s.note(f"Built {kind} level {lv + 1} in {p.name}.", n)

    def apply_buildings(s, p):
        p.income = p.bi * (1 + .4 * p.bld["market"])
        old = p.manpmax; p.manpmax = p.bm * (1 + .5 * p.bld["barracks"]); p.manp = min(p.manpmax, p.manp + max(0, p.manpmax - old))

    def order(s, n, src, dst, frac=1.0):
        mine = [a for a in s.armies if a.owner == n and a.loc == src]
        if not mine: return s.note("No armies in that province.", n)
        path = s.route(n, src, dst)
        if not path: return s.note("No route (declare war first?).", n)
        for a in mine:
            if frac < 1:  # split: send only part of the army
                if a.size < 2: continue
                take = a.size * frac; a.size -= take
                s.new_army(n, src, take).path = list(path)
            else: a.path = list(path)

    def merge(s):
        d, out = {}, []
        for a in s.armies:
            if a.path: out.append(a); continue
            k = (a.owner, a.loc)
            if k in d: d[k].size += a.size
            else: d[k] = a
        s.armies = out + list(d.values())

    def occupy(s, n, pid):
        p = s.provs[pid]; w = s.nations[n].wars
        if p.ctrl != n and (p.owner in w or p.ctrl in w):
            p.ctrl = n; s.chg = True

    def advance(s):
        s.chg = False
        for a in list(s.armies):
            if a.dead or not a.path: continue
            q = a.path[0]; N = s.nations[a.owner]
            if not s.accessible(a.owner, q): a.path = []; continue
            deff = [d for d in s.armies if d.loc == q and not d.dead and d.owner in N.wars]
            if deff:
                D = sum(d.size * (1.2 + .15 * s.provs[q].bld["fort"] if d.owner == s.provs[q].owner else 1) for d in deff) * RNG.uniform(.9, 1.1)
                A = a.size * RNG.uniform(.9, 1.1)
                if A > D:
                    a.size = max(1, a.size * (1 - .7 * D / A))
                    for d in deff: d.dead = True
                    s.note(f"Battle of {s.provs[q].name}: {N.name} wins!", a.owner, *[d.owner for d in deff])
                else:
                    for d in deff: d.size = max(1, d.size * (1 - .7 * A / D))
                    a.dead = True
                    s.note(f"Battle of {s.provs[q].name}: {N.name} repelled.", a.owner, *[d.owner for d in deff])
                    continue
            a.loc = q; a.path.pop(0); s.occupy(a.owner, q)
        s.armies = [a for a in s.armies if not a.dead]
        if s.chg: s.rebuild()

    def end_turn(s):
        from ai import ai_turn
        if s.player is None or s.over: return
        s.recount(); ai_turn(s); s.advance(); s.recount()
        for n in s.nations:
            if not n.alive: continue
            n.gold += s.inc[n.id] * ((0.8, 1, 1.25)[s.diff] if n.id != s.player else 1) - s.upkeep(n.id)
            if n.gold < 0:
                n.gold = 0
                for a in s.armies:
                    if a.owner == n.id: a.size *= .9
        for p in s.provs: p.manp = min(p.manpmax, p.manp + p.manpmax * .04)
        for n in s.nations:  # capitulation: every province occupied -> the occupiers annex them
            if not n.alive: continue
            ps = s.by_owner[n.id]
            if ps and all(p.ctrl != p.owner for p in ps):
                for e in {p.ctrl for p in ps if p.ctrl in n.wars}:
                    if n.alive: s.peace(e, n.id)
        s.turn += 1; s.merge(); s.recount()

    # ---------- save / load ----------
    def to_dict(s):
        return {"turn": s.turn, "player": s.player, "aid": s.aid, "diff": s.diff,
                "bld": [[p.bld["market"], p.bld["barracks"], p.bld["fort"]] for p in s.provs],
                "owner": [p.owner for p in s.provs], "ctrl": [p.ctrl for p in s.provs], "manp": [round(p.manp, 2) for p in s.provs],
                "nations": [{"gold": n.gold, "wars": {str(k): v for k, v in n.wars.items()}, "allies": sorted(n.allies), "alive": n.alive} for n in s.nations],
                "armies": [[a.id, a.owner, a.loc, a.size, a.path] for a in s.armies]}

    def from_dict(s, d):
        s.turn, s.player, s.aid, s.over, s.diff = d["turn"], d["player"], d["aid"], None, d.get("diff", 1)
        for p, b in zip(s.provs, d.get("bld", [])): p.bld = {"market": b[0], "barracks": b[1], "fort": b[2]}; s.apply_buildings(p)
        for p, o, c, m in zip(s.provs, d["owner"], d["ctrl"], d["manp"]): p.owner, p.ctrl, p.manp = o, c, m
        for n, x in zip(s.nations, d["nations"]):
            n.gold, n.alive, n.allies = x["gold"], x["alive"], set(x["allies"]); n.wars = {int(k): v for k, v in x["wars"].items()}
        s.armies = [NS(id=i, owner=o, loc=l, size=z, path=list(pa), dead=False) for i, o, l, z, pa in d["armies"]]
        s.rebuild(); s.recount()
