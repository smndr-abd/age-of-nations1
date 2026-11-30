"""pygame front end: map rendering, camera, clickable buttons, help screen."""
import json, os, time
import pygame
import data
from world import World

PANEL = 320
W, H = 1280, 780
MAPW = W - PANEL
OCEAN = (92, 138, 190)
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
SAVE = os.path.join(data.DIR, "save.json")

HELP = [
    ("GOAL", "Conquer the world: capture every province until you are the last nation standing."),
    ("1. CHOOSE A COUNTRY", "Click any country, then press START (or Enter)."),
    ("2. MOVE THE CAMERA", "Mouse wheel / trackpad scroll or the + and - buttons zoom. Drag with the left mouse button, or use the arrow keys, to move."),
    ("3. RECRUIT", "Click one of your provinces (your country's colour), then press RECRUIT. It costs gold and uses the province's manpower."),
    ("4. YOUR ARMIES", "Boxes with numbers on the map are armies (the number = thousands of troops). Yours have a white border."),
    ("5. DECLARE WAR", "Click a province of another country and press DECLARE WAR. You can only attack nations you are at war with."),
    ("6. ATTACK", "Click a province holding your army, press MARCH ARMIES, then click the target. Alternative: right-click the target, or Shift+click it. Armies move one province per turn."),
    ("7. END TURN", "Time only passes when you press END TURN (or Space). Then income arrives, armies move and fight, and the AI acts."),
    ("8. WINNING LAND", "An army that enters an enemy province occupies it (blended colour). When peace is made you keep what you occupied. A country whose provinces are all occupied surrenders."),
    ("9. DIPLOMACY", "PROPOSE PEACE ends a war. PROPOSE ALLIANCE makes a friend; allies are pulled into each other's wars."),
    ("KEYS", "Space end turn | R recruit | M march | W war | P peace | A alliance | H help | F5 save | F9 load | Esc cancel/quit"),
]


class Game:
    def __init__(s):
        global W, H, MAPW
        pygame.init()
        info = pygame.display.Info()
        W = max(980, min(1360, info.current_w - 60)); H = max(640, min(820, info.current_h - 140)); MAPW = W - PANEL
        s.screen = pygame.display.set_mode((W, H), pygame.RESIZABLE)
        pygame.display.set_caption("Age of Nations")
        s.fonts = {}
        s.splash("Loading world map... (the first launch downloads and processes it - about a minute)")
        s.w = World(data.load())
        s.cx, s.cy, s.zoom, s.shift = 0.0, -15.0, 1.0, [0, 0]
        s.sel = s.pick = s.hover = s.map = None
        s.dirty, s.buttons, s.march, s.help = True, [], False, True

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
    def clamp(s): s.cx = max(-180, min(180, s.cx)); s.cy = max(-85, min(80, s.cy))

    def zoom_at(s, pos, d):
        bx, by = s.tow(*pos)
        s.zoom = max(1.0, min(120.0, s.zoom * 1.25 ** d))
        ax, ay = s.tow(*pos)
        s.cx += bx - ax; s.cy += by - ay; s.clamp(); s.dirty = True

    def pan(s, dx, dy): s.cx += dx / s.k; s.cy += dy / s.k; s.clamp(); s.dirty = True

    def home(s):
        w = s.w
        if w.player is not None: s.cx, s.cy = w.provs[w.nations[w.player].cap].cen; s.zoom = 4.0
        else: s.cx, s.cy, s.zoom = 0.0, -15.0, 1.0
        s.dirty = True

    # ---------- map rendering ----------
    def lod(s): return 2 if s.k < 4 else (1 if s.k < 12 else 0)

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
        w, k, lv = s.w, s.k, s.lod()
        surf = pygame.Surface((MAPW, H)); surf.fill(OCEAN)
        vis = [p for p in w.provs if s.visible(p.bbox)]
        for p in sorted(vis, key=lambda p: -p.area):
            c1, c2 = w.nations[p.owner].color, w.nations[p.ctrl].color
            col = c1 if p.ctrl == p.owner else tuple((a + b) // 2 for a, b in zip(c1, c2))
            edge = tuple(int(v * (.9 if k < 6 else .8)) for v in col)
            for i, b in enumerate(p.boxes):
                if not s.visible(b): continue
                pts = s.ring_pts(p, i, lv)
                pygame.draw.polygon(surf, col, pts)
                if (b[2] - b[0]) * k > 2: pygame.draw.polygon(surf, edge, pts, 1)
        width = 1 if k < 3 else 2
        for p in vis:  # national borders: shared edges between provinces with different owners
            for (x1, y1, x2, y2), o in p.shared:
                if p.id < o and w.provs[o].owner != p.owner:
                    pygame.draw.line(surf, (40, 40, 52), s.tos(x1, y1), s.tos(x2, y2), width)
        w.compute_labels()
        for name, x, y, wd in w.labels:
            fs = int(min(30, wd * k / (len(name) * .62 + 1)))
            if fs < 9: continue
            sx, sy = s.tos(x, y)
            if 0 < sx < MAPW and 0 < sy < H:
                img = s.font(fs, True).render(name, True, (20, 20, 28)); sh = s.font(fs, True).render(name, True, (255, 255, 255)); sh.set_alpha(110)
                pos = (sx - img.get_width() / 2, sy - img.get_height() / 2)
                surf.blit(sh, (pos[0] + 1, pos[1] + 1)); surf.blit(img, pos)
        if k > 30:
            for p in vis:
                sx, sy = s.tos(*p.cen)
                if 0 < sx < MAPW and 0 < sy < H and (p.bbox[2] - p.bbox[0]) * k > 60:
                    img = s.font(11).render(p.name, True, (40, 40, 40)); surf.blit(img, (sx - img.get_width() / 2, sy + 10))
        s.map, s.dirty, w.dirty, s.shift = surf, False, False, [0, 0]

    def outline(s, pid, col, width):
        p = s.w.provs[pid]; lv = s.lod()
        for i, b in enumerate(p.boxes):
            if s.visible(b): pygame.draw.polygon(s.screen, col, s.ring_pts(p, i, lv), width)

    # ---------- widgets ----------
    def text(s, t, x, y, col=(235, 235, 235), size=15, bold=False):
        s.screen.blit(s.font(size, bold).render(t, True, col), (x, y))

    def button(s, rect, label, cb, enabled=True, kind="normal", size=15):
        r = pygame.Rect(rect)
        cols = {"normal": (62, 74, 108), "primary": (44, 128, 72), "danger": (156, 56, 56), "accent": (70, 110, 160)}
        base = cols[kind] if enabled else (48, 50, 58)
        if enabled and s.hover and r.collidepoint(s.hover): base = tuple(min(255, c + 28) for c in base)
        pygame.draw.rect(s.screen, base, r, border_radius=7)
        img = s.font(size, True).render(label, True, (255, 255, 255) if enabled else (125, 125, 135))
        s.screen.blit(img, img.get_rect(center=r.center))
        s.buttons.append((r, cb, enabled))

    def click_buttons(s, pos):
        for r, cb, en in reversed(s.buttons):
            if r.collidepoint(pos):
                if en: cb()
                return True
        return False

    # ---------- actions ----------
    def start(s):
        w = s.w
        if s.pick is None: return
        w.player = s.pick; n = w.nations[s.pick]; n.gold = 30
        s.sel = n.cap; s.home(); w.say(f"You rule {n.name}. Good luck!")

    def recruit(s, k):
        if s.sel is not None and s.w.player is not None: s.w.recruit(s.w.player, s.sel, k)

    def diplo(s, what):
        w = s.w; me = w.player
        if s.sel is None or me is None: return
        o = w.provs[s.sel].owner
        if o == me: return
        if what == "war" and o not in w.nations[me].wars: w.declare(me, o)
        elif what == "peace" and o in w.nations[me].wars:
            if w.ai_accepts_peace(o, me): w.peace(me, o)
            else: w.say(f"{w.nations[o].name} refuses peace.")
        elif what == "ally" and o not in w.nations[me].wars and o not in w.nations[me].allies:
            r = w.power(o) / max(w.power(me), 1)
            if len(w.nations[me].allies) < 3 and len(w.nations[o].allies) < 3 and .3 < r < 3.5 and time.time() % 1 < .6: w.ally(me, o)
            else: w.say(f"{w.nations[o].name} declines the alliance.")

    def save(s):
        os.makedirs(data.DIR, exist_ok=True)
        with open(SAVE, "w") as f: json.dump(s.w.to_dict(), f)
        s.w.say("Game saved.")

    def load(s):
        if os.path.exists(SAVE):
            with open(SAVE) as f: s.w.from_dict(json.load(f))
            s.sel = s.pick = None; s.march = False; s.home(); s.w.say("Game loaded.")

    # ---------- hints ----------
    def hint(s):
        w = s.w
        if w.over: return ["Game over. Press Esc to quit, or F9 to load a saved game."]
        if w.player is None:
            if s.pick is None: return ["STEP 1:  Click any country on the map to preview it.", "Zoom with the mouse wheel or the + / - buttons, and drag the map to move it."]
            return [f"STEP 2:  Press START (right side) to rule {w.nations[s.pick].name}, or click another country."]
        me = w.player; n = w.nations[me]
        if s.march: return ["MARCH:  click the province you want your armies to go to.   (Esc cancels)"]
        if s.sel is None: return ["Click one of your provinces (your country's colour) to select it. The yellow ring marks your capital.", "Numbered boxes are armies (thousands of troops)."]
        p = w.provs[s.sel]; o = p.owner; name = w.nations[o].name
        mine = any(a.owner == me and a.loc == p.id for a in w.armies)
        if o == me:
            if mine: return ["This province holds your army. Press MARCH ARMIES, then click where it should go.", "RECRUIT adds more troops here. Press END TURN when you are ready - time only moves when you do."]
            return ["RECRUIT trains troops here (costs gold). Then click the army box that appears and march it.", "Press END TURN when you are ready."]
        if o in n.wars: return [f"You are at war with {name}. Select a province with your army, MARCH it into theirs, and occupy it.", "PROPOSE PEACE to keep the provinces you occupied."]
        if o in n.allies: return [f"{name} is your ally and will join your wars."]
        return [f"To attack {name}: press DECLARE WAR, then march an army into one of their provinces."]

    # ---------- drawing ----------
    def draw(s):
        w = s.w; w.recount(); s.buttons = []
        if s.dirty or w.dirty: s.render_map()
        s.screen.fill(OCEAN); s.screen.blit(s.map, tuple(s.shift))
        if s.pick is not None and w.player is None:
            for p in w.by_owner[s.pick]: s.outline(p.id, (255, 255, 255), 2)
        if s.sel is not None: s.outline(s.sel, (255, 230, 0), 3)
        me = w.player
        if me is not None:
            cx, cy = s.tos(*w.provs[w.nations[me].cap].cen)
            if 0 < cx < MAPW and 0 < cy < H: pygame.draw.circle(s.screen, (255, 215, 0), (int(cx), int(cy)), 11, 3)
            for a in w.armies:
                if a.owner == me and a.path:
                    pts = [s.tos(*w.provs[i].cen) for i in [a.loc] + a.path[:25]]
                    pygame.draw.lines(s.screen, (255, 255, 255), False, pts, 2)
        byloc, wars = {}, (w.nations[me].wars if me is not None else {})
        for a in w.armies: byloc.setdefault(a.loc, []).append(a)
        for loc, lst in byloc.items():
            x, y = s.tos(*w.provs[loc].cen)
            if not (0 < x < MAPW and 0 < y < H): continue
            shown = [a for a in sorted(lst, key=lambda a: a.owner) if a.owner == me or a.owner in wars or s.k > 35]
            for i, a in enumerate(shown):
                r = pygame.Rect(x - 14 + i * 30 - (len(shown) - 1) * 15, y - 8, 28, 16)
                pygame.draw.rect(s.screen, w.nations[a.owner].color, r)
                pygame.draw.rect(s.screen, (255, 255, 255) if a.owner == me else (0, 0, 0), r, 2)
                s.text(str(int(a.size)), r.x + 3, r.y, (0, 0, 0), 13)
        # map buttons
        s.button((12, 12, 38, 38), "+", lambda: s.zoom_at((MAPW / 2, H / 2), 1.5), size=22)
        s.button((12, 54, 38, 38), "-", lambda: s.zoom_at((MAPW / 2, H / 2), -1.5), size=22)
        s.button((12, 96, 38, 38), "Home", s.home, size=11)
        s.hintbar(); s.panel()
        if s.hover is not None and s.hover[0] < MAPW and not s.help:
            p = w.hit(*s.tow(*s.hover))
            if p:
                t = f"{p.name} - {w.nations[p.owner].name}" + (f" (held by {w.nations[p.ctrl].name})" if p.ctrl != p.owner else "")
                img = s.font(14).render(t, True, (255, 255, 255)); r = img.get_rect(topleft=(s.hover[0] + 14, s.hover[1] + 14))
                pygame.draw.rect(s.screen, (20, 20, 28), r.inflate(12, 8), border_radius=4); s.screen.blit(img, r)
        if w.over:
            ov = pygame.Surface((W, 120), pygame.SRCALPHA); ov.fill((0, 0, 0, 190)); s.screen.blit(ov, (0, H // 2 - 60))
            s.text(w.over, 60, H // 2 - 20, (255, 255, 255), 30, True)
        if s.help: s.help_overlay()
        pygame.display.flip()

    def wrap(s, t, size, width, bold=False):
        f, out, line = s.font(size, bold), [], ""
        for word in t.split():
            if f.size((line + " " + word).strip())[0] > width: out.append(line); line = word
            else: line = (line + " " + word).strip()
        return out + [line]

    def hintbar(s):
        lines = []
        for i, t in enumerate(s.hint()): lines += [(l, i == 0) for l in s.wrap(t, 15, MAPW - 28, i == 0)]
        h = 14 + 21 * len(lines)
        bar = pygame.Surface((MAPW, h), pygame.SRCALPHA); bar.fill((18, 20, 28, 220)); s.screen.blit(bar, (0, H - h))
        for i, (t, first) in enumerate(lines): s.text(t, 14, H - h + 8 + i * 21, (255, 240, 170) if first else (215, 215, 225), 15, first)

    def panel(s):
        w = s.w; me = w.player
        pygame.draw.rect(s.screen, (28, 30, 40), (MAPW, 0, PANEL, H))
        x, y, bw = MAPW + 14, 12, PANEL - 28
        if me is None:
            s.text("AGE OF NATIONS", x, y, (255, 255, 255), 24, True)
            s.text("A world conquest strategy game", x, y + 32, (170, 175, 190), 14)
            if s.pick is None:
                s.text("Click a country on the map", x, y + 80, size=17, bold=True); s.text("to preview it.", x, y + 102, size=17, bold=True)
            else:
                n = w.nations[s.pick]
                pygame.draw.rect(s.screen, n.color, (x, y + 70, bw, 6), border_radius=3)
                s.text(n.name, x, y + 86, size=22, bold=True)
                s.text(f"Provinces: {len(w.by_owner[n.id])}", x, y + 120); s.text(f"Population: {n.pop:.1f} million", x, y + 140)
                s.text(f"Income: {w.inc[n.id]:.1f} gold/turn", x, y + 160); s.text(f"Army: {w.troops(n.id):.0f}k troops", x, y + 180)
            s.button((x, y + 220, bw, 46), "START AS THIS COUNTRY" if s.pick is not None else "START (pick a country)", s.start, s.pick is not None, "primary")
            s.button((x, y + 276, bw, 34), "How to play (H)", lambda: setattr(s, "help", True), kind="accent")
            s.button((x, y + 316, bw, 34), "Load saved game (F9)", s.load, os.path.exists(SAVE))
            return
        n = w.nations[me]
        pygame.draw.rect(s.screen, n.color, (x, y, bw, 5), border_radius=3)
        s.text(n.name, x, y + 10, size=21, bold=True)
        s.text(f"{MONTHS[w.turn % 12]} {1900 + w.turn // 12}  -  turn {w.turn}", x, y + 38, (170, 175, 190), 14)
        net = w.inc[n.id] - w.upkeep(n.id)
        s.text(f"Gold {n.gold:.0f}  ({net:+.1f} per turn)", x, y + 58, (255, 225, 120), 15, True)
        s.text(f"Troops {w.troops(n.id):.0f}k    Provinces {len(w.by_owner[n.id])}", x, y + 78)
        s.text("At war: " + (", ".join(w.nations[e].name for e in list(n.wars)[:3]) or "nobody"), x, y + 98, (255, 150, 150) if n.wars else (190, 190, 200), 14)
        s.text("Allies: " + (", ".join(w.nations[e].name for e in list(n.allies)[:3]) or "nobody"), x, y + 117, (150, 220, 150) if n.allies else (190, 190, 200), 14)
        by = 150
        if s.sel is not None:
            p = w.provs[s.sel]; o = p.owner
            pygame.draw.line(s.screen, (70, 72, 86), (x, by), (x + bw, by))
            s.text(p.name, x, by + 8, size=19, bold=True)
            s.text(("Yours" if o == me else w.nations[o].name) + (f"  -  occupied by {w.nations[p.ctrl].name}" if p.ctrl != o else ""), x, by + 33, (150, 220, 150) if o == me else (235, 235, 235), 14)
            s.text(f"Pop {p.pop:.1f}M   Income {p.income:.1f}   Manpower {p.manp:.0f}k", x, by + 52, (190, 190, 200), 13)
            ars = [a for a in w.armies if a.loc == p.id]
            for i, a in enumerate(ars[:3]):
                s.text(f"Army: {w.nations[a.owner].name} {a.size:.0f}k" + (" (marching)" if a.path else ""), x, by + 72 + i * 17, (190, 190, 200), 13)
            ay = by + 72 + max(1, min(3, len(ars))) * 17 + 8
            mine = any(a.owner == me and a.loc == p.id for a in ars)
            if o == me:
                can = p.ctrl == me
                s.button((x, ay, bw, 32), f"RECRUIT 5k  (-10 gold)  [R]", lambda: s.recruit(5), can, "primary"); ay += 38
                s.button((x, ay, bw, 32), f"RECRUIT 20k  (-40 gold)", lambda: s.recruit(20), can, "primary"); ay += 38
                s.button((x, ay, bw, 32), "MARCH ARMIES  [M]", lambda: setattr(s, "march", True), mine, "accent")
            else:
                at_war, ally = o in n.wars, o in n.allies
                s.button((x, ay, bw, 32), "DECLARE WAR  [W]", lambda: s.diplo("war"), not at_war, "danger"); ay += 38
                s.button((x, ay, bw, 32), "PROPOSE PEACE  [P]", lambda: s.diplo("peace"), at_war); ay += 38
                s.button((x, ay, bw, 32), "PROPOSE ALLIANCE  [A]", lambda: s.diplo("ally"), not at_war and not ally)
        ly = H - 232
        for i, t in enumerate(w.log[-6:]): s.text(t, x, ly + i * 17, (215, 210, 140), 13)
        s.button((x, H - 112, bw, 54), "END TURN  [Space]", w.end_turn, not w.over, "primary", 19)
        bw3 = (bw - 12) // 3
        s.button((x, H - 48, bw3, 32), "Save", s.save, size=13)
        s.button((x + bw3 + 6, H - 48, bw3, 32), "Load", s.load, os.path.exists(SAVE), size=13)
        s.button((x + 2 * (bw3 + 6), H - 48, bw3, 32), "Help", lambda: setattr(s, "help", True), kind="accent", size=13)

    def help_overlay(s):
        shade = pygame.Surface((W, H), pygame.SRCALPHA); shade.fill((0, 0, 0, 170)); s.screen.blit(shade, (0, 0))
        bw = min(860, W - 60); r = pygame.Rect((W - bw) // 2, 24, bw, H - 48)
        pygame.draw.rect(s.screen, (30, 33, 44), r, border_radius=12); pygame.draw.rect(s.screen, (90, 100, 140), r, 2, border_radius=12)
        s.text("HOW TO PLAY", r.x + 24, r.y + 16, (255, 255, 255), 24, True)
        y, f = r.y + 56, s.font(14)
        for head, body in HELP:
            s.text(head, r.x + 24, y, (255, 225, 120), 14, True); y += 19
            line = ""
            for word in body.split():
                if f.size(line + " " + word)[0] > bw - 60: s.text(line, r.x + 24, y, (225, 225, 235), 14); y += 18; line = word
                else: line = (line + " " + word).strip()
            s.text(line, r.x + 24, y, (225, 225, 235), 14); y += 22
        s.text("Click anywhere or press any key to start playing", r.x + 24, r.bottom - 30, (150, 230, 160), 16, True)

    # ---------- input ----------
    def lclick(s, pos, shift):
        w = s.w; p = w.hit(*s.tow(*pos))
        if (s.march or shift) and w.player is not None and s.sel is not None and p and not w.over:
            w.order(w.player, s.sel, p.id); s.march = False; return
        s.march = False; s.sel = p.id if p else None
        if w.player is None: s.pick = p.owner if p else None

    def rclick(s, pos):
        p = s.w.hit(*s.tow(*pos))
        if p and s.sel is not None and s.w.player is not None and not s.w.over: s.w.order(s.w.player, s.sel, p.id)

    def key(s, e):
        w = s.w
        if s.help: s.help = False; return
        if e.key == pygame.K_ESCAPE:
            if s.march: s.march = False; return
            raise SystemExit
        step = 120
        if e.key == pygame.K_LEFT: return s.pan(-step, 0)
        if e.key == pygame.K_RIGHT: return s.pan(step, 0)
        if e.key == pygame.K_UP: return s.pan(0, -step)
        if e.key == pygame.K_DOWN: return s.pan(0, step)
        if e.key in (pygame.K_PLUS, pygame.K_EQUALS, pygame.K_KP_PLUS): return s.zoom_at((MAPW / 2, H / 2), 1.5)
        if e.key in (pygame.K_MINUS, pygame.K_KP_MINUS): return s.zoom_at((MAPW / 2, H / 2), -1.5)
        if e.key == pygame.K_h: s.help = True; return
        if e.key == pygame.K_F9: return s.load()
        if w.player is None:
            if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER): s.start()
            return
        if e.key == pygame.K_F5: return s.save()
        if w.over: return
        if e.key == pygame.K_SPACE: return w.end_turn()
        if e.key == pygame.K_m: s.march = True; return
        if s.sel is None: return
        if e.key == pygame.K_r: s.recruit(20 if e.mod & pygame.KMOD_SHIFT else 5)
        elif e.key == pygame.K_w: s.diplo("war")
        elif e.key == pygame.K_p: s.diplo("peace")
        elif e.key == pygame.K_a: s.diplo("ally")

    def run(s):
        global W, H, MAPW
        clock, drag, dist = pygame.time.Clock(), False, 0
        while True:
            for e in pygame.event.get():
                if e.type == pygame.QUIT: return
                if e.type == pygame.VIDEORESIZE:
                    W, H = max(980, e.w), max(640, e.h); MAPW = W - PANEL
                    s.screen = pygame.display.set_mode((W, H), pygame.RESIZABLE); s.dirty = True
                elif e.type == pygame.KEYDOWN: s.key(e)
                elif e.type == pygame.MOUSEWHEEL and not s.help:
                    s.zoom_at(pygame.mouse.get_pos(), max(-3, min(3, getattr(e, "precise_y", e.y))))
                elif e.type == pygame.MOUSEBUTTONDOWN and e.button in (1, 3):
                    if s.help: s.help = False; continue
                    if e.button == 1:
                        if s.click_buttons(e.pos): continue
                        if e.pos[0] < MAPW: drag, dist = True, 0
                    elif e.pos[0] < MAPW: s.rclick(e.pos)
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
