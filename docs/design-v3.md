# TD v3 design

TD v3 turns the game into a hand-painted medieval fantasy tower defense. This doc records what the best-loved games in the genre do well and how v3 applies it. `docs/DESIGN.md` describes v2, which still runs on the maps that have not been repainted.

## Rollout

| Milestone | Scope |
| --- | --- |
| 1 | Research, art direction, painted renderer, first art pass on Greenvale |
| 2 | Full tower and monster roster, art, and animation |
| 3 | Remaining maps, boundaries, balance rework, headless balance simulation, modular terrain kit and seeded map generator |
| 4 | Audio, UI polish, v3.0.0 release |

Until milestone 3, Greenvale runs on v2 stats with the v2 roster reskinned.

## What the best games do well

- **Kingdom Rush.** Fixed build spots make each map a designed puzzle that fits a phone. Four tower families each answer a different threat. Barracks soldiers hold enemies on the road. Calling a wave early trades safety for gold. Ironhide authors every wave by hand because generated waves lose surprise and feel mechanical. Its artists build each stage around one central idea and aim for visuals that are "distinctive and readable."
- **Thronefall.** Predefined build slots opened up level design, and complexity is layered on slowly. Fixed gold drops make the player's wealth predictable, which makes balancing tractable. One light direction and a controlled palette per level carry the look.
- **Bloons TD 6.** Enemy properties have their own visual language, bosses grow with threat and show damage, and tower models change with upgrades so the board can be read at a glance. Committing to one upgrade path locks out the others.
- **Defense Grid.** Hidden Path designs an emotional curve with spikes the player can recover from. A formula balances resources, arrival rate, health growth, and placement, and then each level is hand-tuned so several play styles can win.
- **Orcs Must Die and Dungeon Warfare.** Chokepoints and combinations matter more than raw damage. A slow that feeds an area attack is more fun than two towers firing side by side.
- **Rogue Tower.** Looping the road back through one kill zone is the core pleasure of placement.
- **Balance theory.** Ian Schreiber's GDC talk calls tower defense the purest case of situational balance: a tower's worth depends on the board and the next wave. Lars Doucet's wave tooling sets a baseline curve and gives each wave a stress multiplier on top of it.

## Principles

### Readability

- The road is the brightest, calmest band on the map, with crisp edges.
- Towers and monsters carry the strongest contrast and saturation. Meadows stay soft and low in detail.
- Every monster has a unique silhouette, size class, and dominant color. Armor looks like plate, magic resistance glows, healers carry a visible aura.
- Defenders wear royal blue and gold. The horde wears moss green, rust, bone, and crimson.
- Nothing hides an enemy. Scenery stays off the road, towers in front of enemies turn translucent, and the enemy shows through.
- The HUD hugs the corners. Only gold pickups and heavy hits print numbers, one per cluster.

### Tower identity and upgrade paths

Each tower answers one question. Three shared tiers raise its numbers and visibly rebuild it from timber to stone to a fortified, bannered keep. The fourth step forks into one of two specializations that change how it plays, and the choice is final.

| Tower | Role | Damage | Specializations |
| --- | --- | --- | --- |
| Archer | Cheap, fast, hits air | Physical | Longbow Rangers (range, volleys), Venom Hunters (poison) |
| Catapult | Splash against crowds, ground only | Siege | Trebuchet (huge range), Fire Bombard (burning ground) |
| Mage | Pierces armor | Magic | Frost Spire (deep slow), Storm Spire (chain lightning) |
| Ballista | Heavy single shots at long range | Physical, piercing | Dragonslayer (bonus vs bosses and flyers), Repeater (bursts) |
| Barracks | Knights block on the road at a movable rally point | Physical | Paladins (durable, heal), Berserkers (cleave) |
| Alchemist | Damage over time, weakens armor | Fire | Plague Works (lingering clouds), Greek Fire (armor melt) |
| War Banner | Buffs neighboring towers | None | Royal Standard (stronger aura), Treasury (income) |

### Enemies and counters

Every monster asks for a specific answer, and the compendium names it.

| Monster | Threat | Counter |
| --- | --- | --- |
| Goblin | Cheap swarms | Catapult, Alchemist |
| Warg | Very fast, slips past slow towers | Barracks, Frost |
| Orc Brute | Lots of health | Ballista, sustained fire |
| Armored Knight | Heavy armor | Mage |
| Shield-bearer | Blocks arrows from the front | Catapult, Alchemist, Barracks |
| Dire Bat, Wyvern | Flies its own route, ignores blockers | Archer, Ballista |
| Siege Ram | Massive health, disables a tower briefly | Ballista, Alchemist |
| Necromancer and skeletons | Raises the fallen, skeletons rise again | Burst damage, fire |
| Shaman | Heals allies | Ballista on Strong targeting |
| Troll | Regenerates, resists magic | Fire, physical focus |
| Red Dragon | Boss | Mixed defense, see below |

Damage comes in physical, siege, magic, and fire. Armor reduces physical damage, magic resistance reduces magic, and fire ignores part of both. Counters are strong preferences. A tower facing the wrong enemy still contributes.

### Pacing and wave curves

- Waves are authored per map as groups with their own entrance, count, spacing, and delay.
- A baseline threat curve tracks expected player spending. Each wave has a stress value, so the campaign climbs in a sawtooth: build up, spike, breather.
- A new monster debuts alone or in a small group, then returns mixed with others two or three waves later.
- The next wave's makeup is shown before it arrives.
- The first wave waits for the player. Later waves can be called early for bonus gold.

### Economy

- Income is fixed per kill and per cleared wave, so expected gold at any wave is known.
- Starting gold buys two or three towers. Total income on a map covers a strong defense on most plots and never every plot at full upgrade. v2 leaves thousands of gold unspent late in a run, and v3 removes that.
- Cost follows power: damage per second, range, and expected value of splash and support.
- Upgrades cost more per point of power than new towers, which pays off because plots are scarce.
- Selling refunds 70 percent.

### Maps and boundaries

- Towers go only on authored build plots. The best plots sit inside bends and cover two stretches of road.
- Each map has one central idea: a river bridge, a crossroads, two entrances that merge, a mountain pass, a haunted causeway.
- Flyers take their own shorter route, and at least a few plots cover it.
- Forests, cliffs, palisades, and stone walls frame the playfield. Land outside it is shaded and desaturated.
- Roads are traced from the painting, and tests assert that every plot is off the road and in reach of it.

### Generated maps

A future endless mode will play on maps generated from a seed. Milestone 3 builds the groundwork alongside the hand-painted hero maps.

- **Terrain kit.** Seamlessly tiling painted terrain in the same style as Greenvale: grass, dirt, stone, water, and cliffs, with transitions and autotiling between them.
- **Roads and rivers.** Modular straight, curved, T, and crossroads segments, river pieces, bridges where a road crosses a river, and build plots.
- **Props.** Trees, rocks, houses, a windmill, castle gates and walls, fences, banners, and torches. Each prop carries its own shadow and light so any arrangement composes cleanly under the shared upper-left key light.
- **Generator.** The same seed always produces the same map. Every map has one or more entrances joined to a castle, optional flyer routes, build plots along the roads, and clear boundaries. Props never cover the road or hide enemies. Difficulty scaling hooks let a later mode raise the challenge from map to map.
- **Validation.** A headless test generates many seeds and checks that paths are valid, that each map has enough plots, and that the balance simulation can win.
- **Access.** A debug entry such as `?seed=123` opens a generated map. The endless mode interface comes later.

### Juice and feedback

- Towers drop in with dust and overshoot, recoil when firing, and burst with gold sparks on upgrade.
- Projectiles arc and trail. Impacts throw sparks, embers, ice shards, smoke, and debris, and leave brief scorch or frost marks.
- Hits flash and nudge the target. Health bars show a trailing chip of recent damage. Deaths topple in a puff of dust.
- The world stays alive between waves: flowing water, waterfall mist, chimney smoke, turning sails, torches, drifting leaves, birds, and cloud shadows.
- Daylight sinks toward dusk as the campaign advances, and torches, windows, and towers light the ground.
- Screen shake is short and can be turned off. Reduced motion stills ambient animation and removes shake and overshoot.

### Boss waves

A boss arrives every fifth wave with an escort, its own music, and a larger health bar. From milestone 2 the dragon has phases tied to health thresholds, such as a roar that hastens its escort and a breath that silences a tower. Each phase is telegraphed so the player can answer with Meteor or Guard.

### Difficulty

- **Squire** (easy): more gold and lives, weaker enemies. Most sensible builds win.
- **Knight** (normal): a mixed defense wins with a few lives lost.
- **Warlord** (hard): demands counters and good plots. v2 hard mode is close to unwinnable, and v3 fixes that.
- **Endless** continues past the final wave.

A headless simulation plays every map on every difficulty in CI. A reasonable mixed build must win, and a careless build, such as one tower type or too few towers, must lose on normal and above.

## Art direction

Storybook gouache with chunky, slightly exaggerated proportions, seen from a steep three-quarter camera.

- **Light.** One warm key from the upper left. Shadows fall to the lower right and lean blue-violet. Sprites cast sheared silhouette shadows plus a soft contact shadow.
- **Shape.** Towers are squat and wide so they cover little of the road behind them. Monsters have oversized heads, hands, and weapons.
- **Edges.** Units get a dark warm outline. Terrain edges are painted without outlines.
- **Palette.**

| Use | Colors |
| --- | --- |
| Meadow | `#9b8a2c` `#7e7121` `#bc9845` |
| Forest shade | `#43411e` `#212a14` |
| Road | `#e7ad63` `#d79c54` |
| Water | `#468287` `#1a4b60` |
| Royal | `#2d549f` `#d29714` |
| Horde | `#5d6b1a` `#8e1717` `#ecd8b5` |
| UI | walnut `#2a170c`, brass `#c99a45`, cream text `#fbe9c0` |

- **UI.** Painted walnut plaques, brass and iron rims, parchment panels. Grenze, a sturdy roman with blackletter roots, sets all HUD text.
- **Camera.** The default view shows the painting exactly. Drag pans, pinch or wheel zooms, and two-finger or right drag tilts within a narrow range. Portrait phones open zoomed on the entrance half of the map, and painted forest above and below fills the screen.

## Pipeline

1. Sketch the layout and generate a 1280x720 master painting over it.
2. Repaint four overlapping quadrants at higher detail and outpaint 400 px above and below. `tools/art/stitch.py` registers, color-matches, and blends them into a 2560x3040 painting.
3. `tools/art/trace_road.py` snaps rough waypoints to the painted road. The result, the flight path, and the plots live in `tools/art/layouts/`, and `tools/art/gen_layout.py` compiles them to `layouts.blood`.
4. Sprites are generated on a flat chroma background, cut by `tools/art/cutout.py`, and packed with procedural effects by `tools/art/pack.py`.
5. `web/painted.js` draws everything in a few WebGL2 batches. `web/art3.js` holds sizes, anchors, and light positions.

## Sources

- [Kingdom Rush: the wonderful campaign level design](https://www.gamedeveloper.com/design/kingdom-rush---the-wonderful-campaign-level-design), Game Developer
- [Interview with Ironhide on Kingdom Rush design](https://www.enter.co/cultura-digital/videojuegos/la-ciencia-y-el-arte-detras-de-un-buen-tower-defense-entrevista/), ENTER.CO
- [Ironhide on Kingdom Rush Vengeance](https://videochums.com/article/lets-chat-with-ironhide-game-studio-about-kingdom-rush-vengeance), Video Chums
- [Mastering minimalism with Thronefall](https://www.gamedeveloper.com/design/mastering-minimalism-and-layering-complexity-with-strategy-game-thronefall), Game Developer
- [Building a best-selling game with a tiny team](https://newsletter.pragmaticengineer.com/p/thronefall), The Pragmatic Engineer
- [Thronefall behind the curtain](https://www.youtube.com/watch?v=vmFiIiJHOIg), Thomas Brush (video)
- Bloons TD 6 systems: [towers and upgrades](https://teemo.dev/game-design/bloons-td-6/systems/towers-and-upgrade-paths/), [presentation](https://teemo.dev/game-design/bloons-td-6/systems/presentation-and-live-service/)
- [A decade of Defense Grid](https://smashpad.com/a-decade-of-defense-grid/), SmashPad, and [Jeff Pobst interview](https://tap-repeatedly.com/2012/08/exclusive-interview-hidden-path-entertainments-jeff-pobst/), Tap Repeatedly
- [Adapting tower defense into 3D: Orcs Must Die](https://avant.edu.pl/wp-content/uploads/12.-Tokar-Adapting-Tower-Defense.pdf)
- [Dungeon Warfare](https://www.predygames.com/en/media/games/dungeon-warfare/) and [Rogue Tower review](https://indiehellzone.com/2022/02/21/rogue-tower/)
- [A Course About Game Balance](https://www.youtube.com/watch?v=tR-9oXiytsk), GDC (video)
- [Game Design Principles: Tower Defense](https://www.youtube.com/watch?v=dHIrZBTkajc), LtRandolph Games (video)
- [Building a better wave](https://www.fortressofdoors.com/leveling-up-levels-dq2-progress-report-for-march-2022/), Fortress of Doors
