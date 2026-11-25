"""pygame front end: map rendering, camera, input, panels."""
import json, math, os, time
import pygame
import data
from world import World

W, H, PANEL = 1280, 780, 300
MAPW = W - PANEL
OCEAN = (112, 150, 196)
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
SAVE = os.path.join(data.DIR, "save.json")


class Game:
    def __init__(s):
        pygame.init()
        s.screen = pygame.display.set_mode((W, H))
        pygame.display.set_caption("Age of Nations")
        s.fonts = {}
        s.splash("Loading world map... (first launch downloads and processes it, ~1 min)")
        s.w = World(data.load())
        s.cx, s.cy, s.zoom, s.shift = 0.0, -15.0, 1.0, [0, 0]
        s.sel, s.pick, s.map, s.dirty, s.hover = None, None, None, True, None

    def font(s, size, bold=False):
        k = (size, bold)
        if k not in s.fonts: s.fonts[k] = pygame.font.SysFont("helvetica", size, bold=bold)
        return s.fonts[k]

    def splash(s, msg):
        s.screen.fill((24, 26, 34))
        s.screen.blit(s.font(20).render(msg, True, (230, 230, 230)), (40, H // 2))
        pygame.display.flip(); pygame.event.pump()

    # ---------- camera ----------
    @property
    def k(s): return MAPW / 360 * s.zoom
    def tos(s, x, y): return ((x - s.cx) * s.k + MAPW / 2, (y - s.cy) * s.k + H / 2)
    def tow(s, sx, sy): return ((sx - MAPW / 2) / s.k + s.cx, (sy - H / 2) / s.k + s.cy)

    def clamp(s):
        s.cx = max(-180, min(180, s.cx)); s.cy = max(-85, min(80, s.cy))

    def zoom_at(s, pos, d):
        bx, by = s.tow(*pos)
        s.zoom = max(1.0, min(120.0, s.zoom * 1.25 ** d))
        ax, ay = s.tow(*pos)
        s.cx += bx - ax; s.cy += by - ay; s.clamp(); s.dirty = True

    # ---------- rendering ----------
    def ring_pts(s, p, i, lv):
        for l in range(lv, -1, -1):
            r = p.lods[l][i]
            if len(r) >= 3: break
        k, cx, cy = s.k, s.cx, s.cy
        return [((x - cx) * k + MAPW / 2, (y - cy) * k + H / 2) for x, y in r]

    def visible(s, b):
        x0, y0 = s.tos(b[0], b[1]); x1, y1 = s.tos(b[2], b[3])
        return not (x1 < 0 or x0 > MAPW or y1 < 0 or y0 > H)

    def render_map(s):
        w, k = s.w, s.k
        lv = 2 if k < 4 else (1 if k < 12 else 0)
        surf = pygame.Surface((MAPW, H)); surf.fill(OCEAN)
        for p in sorted(w.provs, key=lambda p: -p.area):
            if not s.visible(p.bbox): continue
            c1, c2 = w.nations[p.owner].color, w.nations[p.ctrl].color
            col = c1 if p.ctrl == p.owner else tuple((a + b) // 2 for a, b in zip(c1, c2))
            edge = tuple(int(v * .72) for v in col)
            for i, b in enumerate(p.boxes):
                if not s.visible(b): continue
                pts = s.ring_pts(p, i, lv)
                pygame.draw.polygon(surf, col, pts)
                if (b[2] - b[0]) * k > 3: pygame.draw.polygon(surf, edge, pts, 1)
        w.compute_labels()
        for name, x, y, wd in w.labels:
            fs = int(min(30, wd * k / (len(name) * .62 + 1)))
            if fs < 9: continue
            sx, sy = s.tos(x, y)
            if 0 < sx < MAPW and 0 < sy < H:
                img = s.font(fs, True).render(name, True, (25, 25, 30)); surf.blit(img, (sx - img.get_width() / 2, sy - img.get_height() / 2))
        if k > 30:
            for p in w.provs:
                sx, sy = s.tos(*p.cen)
                if 0 < sx < MAPW and 0 < sy < H and (p.bbox[2] - p.bbox[0]) * k > 60:
                    img = s.font(11).render(p.name, True, (40, 40, 40)); surf.blit(img, (sx - img.get_width() / 2, sy + 10))
        s.map, s.dirty, w.dirty, s.shift = surf, False, False, [0, 0]

    def outline(s, pid, col, width):
        p = s.w.provs[pid]; lv = 2 if s.k < 4 else (1 if s.k < 12 else 0)
        for i, b in enumerate(p.boxes):
            if s.visible(b): pygame.draw.polygon(s.screen, col, s.ring_pts(p, i, lv), width)

    def text(s, t, x, y, col=(235, 235, 235), size=15, bold=False):
        s.screen.blit(s.font(size, bold).render(t, True, col), (x, y))

    def draw(s):
        w = s.w; w.recount()
        if s.dirty or w.dirty: s.render_map()
        s.screen.fill(OCEAN); s.screen.blit(s.map, tuple(s.shift))
        if s.pick is not None:
            for p in w.by_owner[s.pick]: s.outline(p.id, (255, 255, 255), 2)
        if s.sel is not None: s.outline(s.sel, (255, 230, 0), 3)
        me = w.player
        if me is not None:
            for a in w.armies:
                if a.owner == me and a.path:
                    pts = [s.tos(*w.provs[i].cen) for i in [a.loc] + a.path[:25]]
                    pygame.draw.lines(s.screen, (255, 255, 255), False, pts, 2)
        byloc, wars = {}, (w.nations[me].wars if me is not None else {})
        for a in w.armies: byloc.setdefault(a.loc, []).append(a)
        for loc, lst in byloc.items():
            x, y = s.tos(*w.provs[loc].cen)
            if not (0 < x < MAPW and 0 < y < H): continue
            shown = [a for a in sorted(lst, key=lambda a: a.owner) if a.owner == me or a.owner in wars or s.k > 10]
            for i, a in enumerate(shown):
                r = pygame.Rect(x - 14 + i * 30 - (len(shown) - 1) * 15, y - 8, 28, 16)
                pygame.draw.rect(s.screen, w.nations[a.owner].color, r)
                pygame.draw.rect(s.screen, (255, 255, 255) if a.owner == me else (0, 0, 0), r, 2)
                s.text(str(int(a.size)), r.x + 3, r.y, (0, 0, 0), 13)
        s.panel()
        if s.hover is not None and s.hover[0] < MAPW:
            p = w.hit(*s.tow(*s.hover))
            if p:
                t = f"{p.name} - {w.nations[p.owner].name}" + (f" (held by {w.nations[p.ctrl].name})" if p.ctrl != p.owner else "")
                img = s.font(14).render(t, True, (255, 255, 255)); r = img.get_rect(topleft=(s.hover[0] + 14, s.hover[1] + 14))
                pygame.draw.rect(s.screen, (20, 20, 28), r.inflate(10, 6)); s.screen.blit(img, r)
        if w.over: s.text(w.over, 60, 30, (255, 255, 255), 28, True)
        pygame.display.flip()

    def panel(s):
        w = s.w
        pygame.draw.rect(s.screen, (28, 30, 38), (MAPW, 0, PANEL, H))
        x, y = MAPW + 14, 12
        if w.player is None:
            s.text("AGE OF NATIONS", x, y, size=22, bold=True)
            s.text("Click a country to preview it,", x, y + 40); s.text("then press ENTER to rule it.", x, y + 60)
            if s.pick is not None:
                n = w.nations[s.pick]
                s.text(n.name, x, y + 100, n.color, 20, True)
                s.text(f"Provinces: {len(w.by_owner[n.id])}   Pop: {n.pop:.1f}M", x, y + 130)
                s.text(f"Income: {w.inc[n.id]:.1f}/turn   Troops: {w.troops(n.id):.0f}k", x, y + 150)
            s.text("Wheel: zoom   Drag: pan   ESC: quit", x, 740, (150, 150, 160), 13)
            s.text("F9: load saved game", x, 758, (150, 150, 160), 13)
            return
        n = w.nations[w.player]
        s.text(n.name, x, y, n.color, 22, True)
        s.text(f"{MONTHS[w.turn % 12]} {1900 + w.turn // 12}   (turn {w.turn})", x, y + 30)
        net = w.inc[n.id] - w.upkeep(n.id)
        s.text(f"Gold: {n.gold:.0f}  ({net:+.1f}/turn)", x, y + 52)
        s.text(f"Troops: {w.troops(n.id):.0f}k   Provinces: {len(w.by_owner[n.id])}", x, y + 72)
        s.text("Wars: " + (", ".join(w.nations[e].name for e in list(n.wars)[:3]) or "none"), x, y + 92, (255, 150, 150) if n.wars else (235, 235, 235))
        s.text("Allies: " + (", ".join(w.nations[e].name for e in list(n.allies)[:3]) or "none"), x, y + 112, (150, 220, 150))
        if s.sel is not None:
            p = w.provs[s.sel]; y = 155
            s.text(p.name, x, y, size=20, bold=True)
            s.text(f"Owner: {w.nations[p.owner].name}", x, y + 28)
            if p.ctrl != p.owner: s.text(f"Occupied by {w.nations[p.ctrl].name}", x, y + 46, (255, 150, 150))
            s.text(f"Pop {p.pop:.1f}M  Income {p.income:.1f}  Manpower {p.manp:.0f}k", x, y + 66)
            for i, a in enumerate(a for a in w.armies if a.loc == p.id):
                s.text(f"Army: {w.nations[a.owner].name} {a.size:.0f}k" + (" (marching)" if a.path else ""), x, y + 92 + i * 18, size=14)
        for i, t in enumerate(w.log): s.text(t, x, 470 + i * 18, (210, 210, 130), 13)
        for i, t in enumerate(["SPACE end turn   R/Shift+R recruit 5k/20k", "Right-click or Shift+click: march armies",
                               "W declare war   P propose peace", "A propose alliance   F5 save   F9 load"]):
            s.text(t, x, 690 + i * 18, (150, 150, 160), 13)

    # ---------- input ----------
    def lclick(s, pos, shift):
        p = s.w.hit(*s.tow(*pos))
        if shift and s.w.player is not None and s.sel is not None and p and not s.w.over:
            s.w.order(s.w.player, s.sel, p.id); return
        s.sel = p.id if p else None
        if s.w.player is None: s.pick = p.owner if p else None

    def rclick(s, pos):
        p = s.w.hit(*s.tow(*pos))
        if p and s.sel is not None and s.w.player is not None and not s.w.over: s.w.order(s.w.player, s.sel, p.id)

    def save(s):
        os.makedirs(data.DIR, exist_ok=True)
        with open(SAVE, "w") as f: json.dump(s.w.to_dict(), f)
        s.w.say("Game saved.")

    def load(s):
        if os.path.exists(SAVE):
            with open(SAVE) as f: s.w.from_dict(json.load(f))
            s.sel = s.pick = None; s.w.say("Game loaded.")

    def key(s, e):
        w = s.w
        if e.key == pygame.K_ESCAPE: raise SystemExit
        if e.key == pygame.K_F9: return s.load()
        if w.player is None:
            if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and s.pick is not None:
                w.player = s.pick; w.nations[s.pick].gold = 30
                p = w.provs[w.nations[s.pick].cap]; s.cx, s.cy = p.cen; s.zoom = 4.0; s.sel = p.id; s.dirty = True
                w.say(f"You rule {w.nations[s.pick].name}. Good luck!")
            return
        if e.key == pygame.K_F5: return s.save()
        if w.over: return
        if e.key == pygame.K_SPACE: return w.end_turn()
        if s.sel is None: return
        me, p = w.player, w.provs[s.sel]
        if e.key == pygame.K_r: w.recruit(me, p.id, 20 if e.mod & pygame.KMOD_SHIFT else 5)
        elif p.owner != me:
            o = p.owner
            if e.key == pygame.K_w and o not in w.nations[me].wars: w.declare(me, o)
            elif e.key == pygame.K_p and o in w.nations[me].wars:
                if w.ai_accepts_peace(o, me): w.peace(me, o)
                else: w.say(f"{w.nations[o].name} refuses peace.")
            elif e.key == pygame.K_a and o not in w.nations[me].wars and o not in w.nations[me].allies:
                r = w.power(o) / max(w.power(me), 1)
                if len(w.nations[me].allies) < 3 and len(w.nations[o].allies) < 3 and .3 < r < 3.5 and time.time() % 1 < .6: w.ally(me, o)
                else: w.say(f"{w.nations[o].name} declines the alliance.")

    def run(s):
        clock, drag, dist = pygame.time.Clock(), False, 0
        while True:
            for e in pygame.event.get():
                if e.type == pygame.QUIT: return
                if e.type == pygame.KEYDOWN: s.key(e)
                elif e.type == pygame.MOUSEWHEEL: s.zoom_at(pygame.mouse.get_pos(), e.y)
                elif e.type == pygame.MOUSEBUTTONDOWN and e.pos[0] < MAPW:
                    if e.button == 1: drag, dist = True, 0
                    elif e.button == 3: s.rclick(e.pos)
                elif e.type == pygame.MOUSEMOTION:
                    s.hover = e.pos
                    if drag:
                        s.cx -= e.rel[0] / s.k; s.cy -= e.rel[1] / s.k; s.clamp()
                        s.shift[0] += e.rel[0]; s.shift[1] += e.rel[1]; dist += abs(e.rel[0]) + abs(e.rel[1])
                elif e.type == pygame.MOUSEBUTTONUP and e.button == 1:
                    if drag and dist < 5 and e.pos[0] < MAPW: s.lclick(e.pos, bool(pygame.key.get_mods() & pygame.KMOD_SHIFT))
                    elif drag: s.dirty = True
                    drag = False
            s.draw(); clock.tick(60)
