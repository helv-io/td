# TD v3 design

TD v3 turns the game into a hand-painted medieval fantasy tower defense. This doc records what the best-loved games in the genre do well and how v3 applies it. `docs/DESIGN.md` describes v2, which still runs on the maps that have not been repainted.

## Rollout

| Milestone | Scope |
| --- | --- |
| 1 | Research, art direction, painted renderer, first art pass on Greenvale |
| 2 | Full tower and monster roster, art, animation, and the v3 battle rules |
| 3 | Remaining maps, boundaries, balance rework, headless balance simulation, modular terrain kit and seeded map generator |
| 4 | Audio, UI polish, v3.0.0 release |

Greenvale runs the v3 roster and battle rules in `battle.blood`. The other maps keep the v2 rules in `sim.blood` until they are repainted in milestone 3.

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
| Archer | Cheap, fast, hits air | Physical | Longbow Rangers (long range volleys of three), Venom Hunters (twin poisoned bolts) |
| Barracks | Three soldiers block on the road at a movable rally point | Physical | Paladins (durable, heal allies), Berserkers (cleave) |
| Catapult | Splash against crowds, ground only | Siege | Trebuchet (huge range, stuns), Fire Bombard (burning ground) |
| Mage | Ignores armor | Magic | Frost Spire (deep slow, freezes), Storm Spire (chain lightning) |
| Alchemist | Burns foes and cracks armor, ground only | Fire | Plague Works (lingering, slowing clouds), Greek Fire (melts all armor) |
| Ballista | Heavy single shots at long range | Physical, piercing | Dragonslayer (bonus vs bosses and flyers), Repeater (bursts of four) |
| War Banner | Buffs neighboring towers | None | Royal Standard (stronger aura, adds range), Treasury (income) |

Soldiers hold one foe each. A foe pinned too long shoves past for a few seconds, so blockers buy time and never stall a wave forever.

### Enemies and counters

Every monster asks for a specific answer, and the compendium names it.

| Monster | Threat | Counter |
| --- | --- | --- |
| Goblin | Cheap swarms | Catapult, Alchemist |
| Warg | Very fast, slips past slow towers | Barracks, Frost Spire |
| Orc Brute | Lots of health | Ballista, Mage |
| Armored Knight | Heavy armor | Mage, Alchemist |
| Shield-bearer | Blocks arrows from the front | Catapult, Alchemist, Barracks, or fire from behind |
| Dire Bat | Flies its own route, ignores blockers | Archer, Ballista |
| Wyvern | Tough flyer that resists magic | Ballista, Archer |
| Siege Ram | Massive health, knocks a tower out of action | Ballista, fire |
| Necromancer | Raises the fallen as skeletons | Ballista, burst damage |
| Skeleton | Rises again once | Fire, Catapult, heavy hits |
| Shaman | Heals allies | Ballista on Strong targeting |
| Troll | Regenerates, resists magic | Fire stops its healing |
| Red Dragon | Boss | Mixed defense, see below |

Damage comes in physical, siege, magic, fire, and poison. Armor reduces physical damage and half as much siege damage. Magic resistance reduces magic. Fire ignores most of both, and poison ignores armor but fails against skeletons and rams. Counters are strong preferences. A tower facing the wrong enemy still contributes.

The compendium is open from the start so players can look up a counter before they meet it, and the battle pauses while it is open. The first sighting of each monster announces its counter.

### Pacing and wave curves

- Waves are authored per map as groups with their own entrance, count, spacing, and delay.
- A baseline threat curve tracks expected player spending. Each wave has a stress value, so the campaign climbs in a sawtooth: build up, spike, breather.
- A new monster debuts alone or in a small group, then returns mixed with others two or three waves later.
- The next wave's makeup is shown as portraits before it arrives.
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

A future random infinite-run mode will play on maps generated from a seed. Milestone 3 builds the groundwork alongside the hand-painted hero maps, because both need the same things: several entrances, clear boundaries, and a balance simulation that can judge any layout.

- **Terrain kit.** A modular, seamlessly tiling painted kit in the same style as Greenvale: grass, dirt, stone, water, and cliffs, with transitions and autotiling between them.
- **Roads and rivers.** Modular straight, curved, T, and crossroads segments, river pieces, bridges where a road crosses a river, and build plots.
- **Props.** Trees, rocks, houses, a windmill, castle gates and walls, fences, banners, and torches. Each prop carries its own shadow and light so any arrangement composes cleanly under the shared upper-left key light and the dusk grade.
- **Generator.** The same seed always produces the same map. Every map has one or more entrances joined to a castle, optional flyer routes, build plots along the roads, and clear boundaries. Props never cover the road or hide enemies. Difficulty scaling hooks let a later mode raise the challenge from map to map.
- **Validation.** A headless validator and a test generate many seeds and check that paths are valid, that each map has the right number of plots, and that the balance simulation can win.
- **Access.** A debug entry such as `?seed=123` opens a generated map for play. The infinite-run interface comes later.
- **Review.** The milestone 3 report includes screenshots of two or three generated maps.

### Juice and feedback

- Towers drop in with dust and overshoot, recoil when firing, and burst with gold sparks on upgrade.
- Catapult and trebuchet arms swing and reload. Ballistas and bombards turn toward their target and recoil. Banners wave, crystals orbit, and vats bubble.
- Creatures blend painted key poses for windups and strikes with a deformable mesh that carries each gait: a goblin's hop, an orc's stomp, a warg's gallop, a necromancer's glide, and wingbeats for flyers.
- Projectiles arc and trail. Impacts throw sparks, embers, ice shards, smoke, and debris, and leave brief scorch or frost marks.
- Hits flash and nudge the target. Health bars show a trailing chip of recent damage, with small marks for burning, poison, and chill on sturdier foes and for cracked armor. Deaths topple in a puff of dust, flyers drop, skeletons scatter, and rams leave a wreck.
- The world stays alive between waves: flowing water, waterfall mist, chimney smoke, turning sails, torches, drifting leaves, birds, and cloud shadows.
- Daylight sinks toward dusk as the campaign advances, and torches, windows, and towers light the ground.
- Screen shake is short and can be turned off. Reduced motion stills ambient animation and removes shake and overshoot.

### Boss waves

The Red Dragon arrives every fifth wave with an escort, its own music, and a larger health bar marked at two thirds and one third.

- At two thirds it roars, which hastens its escort up behind it and calls bats. From then on it breathes fire that silences a tower for five seconds.
- At one third it enrages: it moves faster, breathes more often, and scorches nearby soldiers.
- No burst of damage skips a phase. The dragon always gets to roar and to try one breath.
- Every ability winds up for 1.6 seconds with a warning on the ground. Meteor breaks the windup. Guard shields every tower for ten seconds, restores disabled ones, heals soldiers, and mends up to three lives, never past the starting count.

### Difficulty

- **Squire** (easy): more gold and lives, weaker enemies. Most sensible builds win.
- **Knight** (normal): a mixed defense wins with a few lives lost.
- **Warlord** (hard): demands counters and good plots. v2 hard mode is close to unwinnable, and v3 fixes that.
- **Endless** continues past the final wave.

A headless simulation plays every map on every difficulty in CI. A reasonable mixed build must win, and a careless build, such as one tower type or too few towers, must lose on normal and above. `battle_tests.blood` already runs this for Greenvale. Milestone 3 extends it to every map and tunes the curves.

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
4. Sprites are generated on a flat chroma background and glowing effects on black. `tools/art/cutout.py` cuts them, and `tools/art/pack.py` registers each creature's poses to one another and packs everything with procedural effects into one atlas.
5. `tools/gen_roster.py` holds every stat, description, and wave. It writes `roster.blood` for the simulation and `web/roster.js` for the interface.
6. `battle.blood` simulates combat and reports hits, casts, and deaths as events. `wire3.blood` and `web/wire3.js` carry them to the browser.
7. `web/painted.js` draws everything in a few WebGL2 batches. `web/battle3.js` stages combat, `web/anim3.js` animates creatures, `web/rig3.js` assembles siege engines, and `web/art3.js` holds sizes, anchors, and light positions. `web/ui3.js` builds the dock, specialization choices, wave preview, and compendium.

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
