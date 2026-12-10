# Claude Code City (Minecraft Java datapack)

A complete city that builds itself with one command:

- **Claude Tower**: a 155-block skyscraper with a glowing orange crown, the Claude sparkle on all four sides, an orange beacon beam, and a glass-floored skywalk at the top
- **CLAUDE CODE sign**: giant white Hollywood-style letters on a hill behind the city, lit at night
- **Claude Plaza**: four fountains, trees, benches and a sparkle mosaic
- **Whole city grid**: 5 office towers (one with a helipad), 3 apartment blocks, a shopping street with parking, 2 parks (pond and fountain), a mini football stadium, roads with lane markings and crosswalks, street lamps, and parked cars
- **Skyline deck**: a floating viewing deck where you land when the build finishes

File: `dist/ClaudeCodeCity.zip`

## Which version to pick in TLauncher

Tested on real servers with **1.20.1**, **1.21.1** and **26.3** (the latest release). Pick one of those.
**1.21.1** is a safe choice: stable, and it runs well on most PCs.

## Install (new world, easiest)

1. In TLauncher choose the version (for example `Release 1.21.1`) and press **Play**.
2. **Singleplayer → Create New World**
   - Game tab → Game Mode: **Creative**
   - Game tab → Allow Commands (older versions: Allow Cheats): **ON**
   - World tab → World Type: **Superflat** (best: a perfectly flat city)
3. More tab → **Data Packs → Open Pack Folder**: copy `ClaudeCodeCity.zip` into the folder that opens, then go back to the game window.
   Click the arrow on **ClaudeCodeCity** to move it to the *Selected* side, then **Done**.
4. **Create New World**.
5. Stand on the ground and type:

   ```
   /function claudecity:build
   ```

   Wait about 30 seconds (a progress bar shows above the hotbar). When it's done you're teleported to the skyline deck.

## Install (existing world)

1. Close the world. Copy `ClaudeCodeCity.zip` into
   `%appdata%\.minecraft\saves\<your world>\datapacks\`
2. Open the world and type `/reload`, then `/function claudecity:build`.

**Warning:** the build flattens an area about 200 × 210 blocks around you (100 blocks west and east, 140 north, 67 south) and up to 90 blocks high (170 at the tower). Anything already there is replaced. Use a new world, or go somewhere empty.

## Commands

| Command | What it does |
|---|---|
| `/function claudecity:build` | Builds the city around you |
| `/function claudecity:view` | Skyline viewing deck |
| `/function claudecity:top` | Glass skywalk at the top of the Claude Tower |
| `/function claudecity:sign` | Tower terrace looking at the CLAUDE CODE sign |
| `/function claudecity:plaza` | Street level at Claude Plaza |
| `/function claudecity:night` | Midnight (see the city lights) |
| `/function claudecity:day` | Noon |
| `/function claudecity:forget` | Stop tracking this city (run before building a second one) |

## Tips

- Set **Options → Video Settings → Render Distance** to **12 or more** so you can see the whole sign from the deck.
- Build height: if you stand above Y = 140, the top of the tower goes past the world height limit. Stand near normal ground level (Y 60–80) or in a superflat world.
- Sign letters glow at night because of invisible light blocks in front of them.

## Rebuilding the pack

`python3 generate.py` writes `dist/ClaudeCodeCity.zip`. `python3 preview/simulate.py` then exports the blocks for the 3D preview in `preview/index.html` (open it in a browser). Screenshots are in `preview/shots/`.
