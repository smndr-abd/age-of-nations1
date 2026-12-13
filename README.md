# Age of Nations

A turn-based world conquest strategy game in the style of *Age of History*, played on a real
map of the world with about 4,400 real provinces (Bavaria, Texas, Gyeonggi, ...). It runs
locally on your computer with Python and pygame.

# Created by Samandar Abdujabbar

## 1. Install and run

You need Python 3.9 or newer and pygame.

```bash
pip3 install pygame
cd age_of_nations
python3 main.py
```

**Tip:** unzip into a fresh, empty folder. Do not copy the files over an older version.

**First launch:** the game downloads about 40 MB of map data and processes it. This takes
around a minute and the window shows "Loading world map...". Later launches take a few
seconds and work offline. The data is stored in the `data/` folder next to the game.

## 2. How to play (quick version)

1. **Choose a country** - click any country on the map, pick a difficulty (Easy / Normal / Hard
   = how aggressive the AI is), then click **START AS THIS COUNTRY**.
2. **Move around** - drag the map with the left (or middle) mouse button, hold the **arrow keys**,
   use **two-finger scroll on a trackpad**, or click / drag the **minimap** (top right) to jump
   anywhere. **Zoom** with the mouse wheel, the **+ / -** buttons, or Ctrl + scroll. **Home**
   re-centres on your capital. The **Scroll** button (left of the map) chooses what scrolling does:
   AUTO (trackpad moves, mouse wheel zooms), ZOOM, or MOVE.
3. **Select a province** - click one of your provinces (your country's colour). The yellow ring
   marks your capital. Numbered boxes are armies; the number is thousands of troops. Your armies
   have a white border.
4. **Recruit and build** - with your province selected, click **RECRUIT**. This costs gold and uses
   up that province's manpower, which slowly regenerates. You can also build up to level 3 of:
   **Market** (+40% gold per level), **Barracks** (+50% manpower per level) and **Fort** (+15%
   defence per level). Cost rises with each level.
5. **Declare war** - click a province that belongs to another country, then click **DECLARE WAR**.
   You can only attack nations you are at war with.
6. **Attack** - click a province that holds your army, click **MARCH ALL** (or **MARCH HALF** to split
   the army), then click the target province. Armies move one province per turn along the path
   (white line). Right-click or Shift+click on a target does the same without the button.
7. **End the turn** - press **END TURN** (or Space), or switch **AUTO** on (top of the map) to let
   turns pass by themselves at 1x / 2x / 4x speed; it pauses when a war or battle involves you.
   One turn is one month.
8. **Win land** - an army that enters an enemy province occupies it (shown in a blended colour).
   When a war ends in peace you keep what you occupied. A country whose provinces are all occupied
   surrenders, and its provinces go to the occupiers.
9. **Win the game** - be the last nation standing.

Press **H** (or the **Help** button) at any time for the in-game guide. The bar at the bottom of
the map always tells you what to do next.

## 3. Controls

| Action | Mouse / buttons | Key |
|---|---|---|
| Zoom | Scroll wheel / trackpad, **+ / -** buttons | `+` `-` |
| Move the map | Drag with left button, click the minimap | Arrow keys |
| Select province | Left click | |
| March armies | **MARCH ALL / MARCH HALF**, then click target; or right-click / Shift+click target | `M` |
| Recruit 5k / 20k troops | **RECRUIT** buttons | `R` / `Shift+R` |
| Build Market / Barracks / Fort | **Build** buttons | |
| Declare war | **DECLARE WAR** | `W` |
| Propose peace | **PROPOSE PEACE** | `P` |
| Propose alliance | **PROPOSE ALLIANCE** | `A` |
| End turn | **END TURN** | `Space` |
| Auto-play | **AUTO** and **Speed** buttons (top of the map) | |
| Save / load | **Save / Load** buttons | `F5` / `F9` |
| Help | **Help** button | `H` |
| Cancel / quit | | `Esc` |

## 4. Rules in detail

- **Income:** each province produces gold from its country's economy. Provinces occupied by an
  enemy give you nothing and give the occupier half.
- **Upkeep:** every 1k troops costs 0.15 gold per turn. If your gold runs out, troops desert.
- **Recruiting:** 2 gold per 1k troops, limited by the province's manpower.
- **Buildings:** Market, Barracks and Fort, levels 1-3, cost 30 / 25 / 40 gold times the next level.
  They stay with the province if it is captured.
- **Battles:** when an army marches into a province with enemy armies, they fight. Strength is
  troop numbers with some randomness, and defenders get +20% on their own land (plus Fort bonus).
  The loser is destroyed, and the winner loses part of its strength.
- **Occupation:** a province has an *owner* and a *controller*. Winning a battle or marching into
  an empty enemy province makes you its controller. Peace turns control into ownership.
- **Alliances:** up to 3 allies. When a war is declared, the defender's allies join, and the
  attacker's allies may join. Attacking an ally breaks the alliance.
- **AI countries:** they build, recruit, declare wars on weaker neighbours, form alliances, march
  to the front and make peace.
- **Difficulty:** Easy = the AI declares fewer wars and earns 20% less; Hard = more wars and 25%
  more income for the AI.
- **Saving:** F5 or the Save button, plus an automatic save every 12 turns and when you quit.
  There is one save slot (`data/save.json`).

## 5. Troubleshooting

- **`ImportError` when starting:** you probably have files from an older version mixed in. Delete the
  folder, then unzip again into a new empty folder.
- **SSL / certificate error on macOS:** the game falls back to `curl` automatically. If it still
  fails, run `Install Certificates.command` inside `/Applications/Python 3.x/`, or download the two
  files below into the `data/` folder yourself, then start the game again:
  - `https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson`
  - `https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson`
- **Map data looks broken after an update:** delete `data/world_cache.json` and start again.
- **Window too big/small:** the window can be resized by dragging its corner.
- **No right mouse button (trackpad):** use the **MARCH ALL** button or Shift+click.
- **Scrolling does the wrong thing / feels inverted:** click the **Scroll** button on the map to switch
  between AUTO, ZOOM and MOVE.
- **Slow when fully zoomed out:** the world has thousands of provinces. Zoom in a little or close
  other heavy apps.

## 6. Project layout

```
main.py      entry point
mapdata.py   downloads and caches the map data
world.py     game state and rules (no graphics, easy to test)
ai.py        computer-controlled countries
ui.py        pygame window, buttons, minimap, help screen, rendering
data/        downloaded map files, cache and save.json (created on first run)
```

Map data: [Natural Earth](https://www.naturalearthdata.com/) (public domain).