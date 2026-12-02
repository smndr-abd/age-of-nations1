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

**First launch:** the game downloads about 40 MB of map data and processes it. This takes
around a minute and the window shows "Loading world map...". Later launches take a few
seconds and work offline. The data is stored in the `data/` folder next to the game.

## 2. How to play (quick version)

1. **Choose a country** - click any country on the map, then click **START AS THIS COUNTRY**.
2. **Look around** - scroll to zoom (or use the **+ / -** buttons), drag to move the map,
   **Home** re-centres. Arrow keys also move the map.
3. **Select a province** - click one of your provinces (your country's colour). The yellow ring
   marks your capital. Numbered boxes are armies; the number is thousands of troops. Your armies
   have a white border.
4. **Recruit** - with your province selected, click **RECRUIT**. This costs gold and uses up that
   province's manpower, which slowly regenerates.
5. **Declare war** - click a province that belongs to another country, then click **DECLARE WAR**.
   You can only attack nations you are at war with.
6. **Attack** - click a province that holds your army, click **MARCH ARMIES**, then click the
   target province. Armies move one province per turn along the path (white line).
   Right-click or Shift+click on a target does the same without the button.
7. **End the turn** - press **END TURN** (or Space). Time only passes when you do this: income
   arrives, armies move and fight, and the AI countries act. One turn is one month.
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
| Move the map | Drag with left button | Arrow keys |
| Select province | Left click | |
| March armies | **MARCH ARMIES**, then click target; or right-click / Shift+click target | `M` |
| Recruit 5k / 20k troops | **RECRUIT** buttons | `R` / `Shift+R` |
| Declare war | **DECLARE WAR** | `W` |
| Propose peace | **PROPOSE PEACE** | `P` |
| Propose alliance | **PROPOSE ALLIANCE** | `A` |
| End turn | **END TURN** | `Space` |
| Save / load | **Save / Load** buttons | `F5` / `F9` |
| Help | **Help** button | `H` |
| Cancel / quit | | `Esc` |

## 4. Rules in detail

- **Income:** each province produces gold from its country's economy. Provinces occupied by an
  enemy give you nothing and give the occupier half.
- **Upkeep:** every 1k troops costs 0.15 gold per turn. If your gold runs out, troops desert.
- **Recruiting:** 2 gold per 1k troops, limited by the province's manpower.
- **Battles:** when an army marches into a province with enemy armies, they fight. Strength is
  troop numbers with some randomness, and defenders get +20% on their own land. The loser is
  destroyed, and the winner loses part of its strength.
- **Occupation:** a province has an *owner* and a *controller*. Winning a battle or marching into
  an empty enemy province makes you its controller. Peace turns control into ownership.
- **Alliances:** up to 3 allies. When a war is declared, the defender's allies join, and the
  attacker's allies may join. Attacking an ally breaks the alliance.
- **AI countries:** they recruit, declare wars on weaker neighbours, form alliances, march to the
  front and make peace.

## 5. Troubleshooting

- **SSL / certificate error on macOS:** the game falls back to `curl` automatically. If it still
  fails, run `Install Certificates.command` inside `/Applications/Python 3.x/`, or download the two
  files below into the `data/` folder yourself, then start the game again:
  - `https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_1_states_provinces.geojson`
  - `https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_50m_admin_0_countries.geojson`
- **Map data looks broken after an update:** delete `data/world_cache.json` and start again.
- **Window too big/small:** the window can be resized by dragging its corner.
- **No right mouse button (trackpad):** use the **MARCH ARMIES** button or Shift+click.
- **Slow when fully zoomed out:** the world has thousands of provinces. Zoom in a little or close
  other heavy apps.

## 6. Project layout

```
main.py    entry point
data.py    downloads and caches the map data
world.py   game state and rules (no graphics, easy to test)
ai.py      computer-controlled countries
ui.py      pygame window, buttons, help screen, rendering
data/      downloaded map files, cache and save.json (created on first run)
```

Map data: [Natural Earth](https://www.naturalearthdata.com/) (public domain).