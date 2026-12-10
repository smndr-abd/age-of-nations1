"""Computer-controlled nations: development, recruiting, diplomacy and army orders."""
import random

RNG = random.Random()


def neighbours(w, n, own):
    return {w.provs[q].owner for p in own for q in p.adj} - {n.id}


def ai_turn(w):
    for n in w.nations:
        if not n.alive or n.id == w.player: continue
        own = w.by_owner.get(n.id) or []
        if not own: continue
        # invest in development
        if n.gold > 90 and RNG.random() < .25:
            ctl = [p for p in own if p.ctrl == n.id]
            if ctl: w.build(n.id, RNG.choice(ctl).id, RNG.choice(("market", "market", "barracks", "fort")))
        # recruit, preferably on the front line
        if n.gold > 8:
            front = [p for p in own if p.ctrl == n.id and any(w.hostile(n.id, q) for q in p.adj)] or [p for p in own if p.ctrl == n.id]
            if front:
                p = RNG.choice(front); k = min(int(n.gold * .6 / 2), int(p.manp))
                if k >= 1: w.recruit(n.id, p.id, k)
        # diplomacy
        if not n.wars and w.turn >= 3 and RNG.random() < .006 * (0.4, 1, 1.8)[w.diff]:
            tg = [t for t in neighbours(w, n, own) if w.nations[t].alive and t not in n.allies and w.power(t) < .7 * w.power(n.id)]
            if tg: w.declare(n.id, RNG.choice(tg))
        elif len(n.allies) < 3 and RNG.random() < .01:
            tg = [t for t in neighbours(w, n, own) if w.nations[t].alive and t != w.player and t not in n.allies and t not in n.wars
                  and len(w.nations[t].allies) < 3 and .5 < w.power(t) / max(w.power(n.id), 1) < 2]
            if tg: w.ally(n.id, RNG.choice(tg))
        for e in list(n.wars):
            if e == w.player: continue
            dur = w.turn - n.wars[e]
            if ((dur > 6 and RNG.random() < .08) or (w.power(n.id) < .5 * w.power(e) and RNG.random() < .25)) and w.ai_accepts_peace(e, n.id):
                w.peace(n.id, e)
        if n.wars:
            for a in [a for a in w.armies if a.owner == n.id and not a.path and not a.dead]:
                move(w, n, a)


def move(w, n, a):
    here = w.provs[a.loc]
    foes = [q for q in here.adj if w.hostile(n.id, q)]
    def defenders(q): return sum(d.size for d in w.armies if d.loc == q and d.owner in n.wars and not d.dead)
    if foes:
        q = min(foes, key=defenders)
        if a.size > defenders(q) * 1.2 * 1.15: w.order(n.id, a.loc, q)
        return
    path = w.front_path(n.id, a.loc)
    if len(path) > 1: a.path = path[:-1]  # march to the border, then re-evaluate
