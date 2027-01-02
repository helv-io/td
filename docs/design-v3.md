# TD v3 design

TD v3 turns the game into a hand-painted medieval fantasy tower defense. This doc records what the best-loved games in the genre do well and how v3 applies it. `docs/DESIGN.md` describes v2, whose rules and renderer remain in the tree until the release milestone removes them.

## Rollout

| Milestone | Scope |
| --- | --- |
| 1 | Research, art direction, painted renderer, first art pass on Greenvale |
| 2 | Full tower and monster roster, art, animation, and the v3 battle rules |
| 3 | Ironridge and Frostmere, boundaries, balance rework, headless balance simulation, modular map kit, seeded map generator, endless wave director, and a playable seeded run |
| 4 | Mode select, Run mode entry, the Campaign overworld with stages, stars, and challenges, permanent unlocks, and Legendary mode tuned with the simulation |
| 5 | Sign in with Google, the progress store in the container, and sync across devices |
| 6 | Audio, UI polish, removal of the v2 rules and renderer, v3.0.0 release |

Each report closes with desktop and phone screenshots. Milestone 3 shows every map, generated maps, and a boon pick. Milestone 4 shows mode select, the overworld, a stage intro, an unlock reveal, and the upgrade screen. Milestone 5 shows the Google sign-in state.

All three maps run the v3 roster and battle rules in `battle.blood`.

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
- A baseline threat curve tracks expected player spending. Each wave has a stress value, so the campaign climbs in a sawtooth: build up, spike, breather. `tools/gen_roster.py` pulls each authored wave toward that curve and keeps small per-wave corrections found by the simulation.
- A new monster debuts alone or in a small group, then returns mixed with others two or three waves later.
- The next wave's makeup is shown as portraits before it arrives. Arrows mark each entrance it will use, and chevrons trace the flight path when flyers are coming.
- The first wave waits for the player. Later waves can be called early for bonus gold.

### Economy

- Income is fixed per wave, so expected gold at any wave is known. Bounties pay 80 gold on wave 1 and 17 more each wave, shared among that wave's monsters, and clearing a wave pays 40 plus 4 per wave. Every campaign pays about 6,400 gold.
- Starting gold buys two or three towers. Total gold on a map covers 70 to 80 percent of a fully upgraded board, about 14 towers with 12 of them specialized. Winning simulations end with around 100 gold unspent, where v2 left thousands.
- Cost follows power: damage per second, range, and expected value of splash and support.
- Upgrades cost more per point of power than new towers, which pays off because plots are scarce.
- Selling refunds 70 percent.

### Maps and boundaries

- Towers go only on authored build plots. The best plots sit inside bends and cover two stretches of road.
- Each map has one central idea.
- Flyers take their own shorter route, and at least a few plots cover it.
- Forests, cliffs, palisades, and stone walls frame the playfield. Land outside it is shaded and desaturated.
- Roads are traced from the painting, and tests assert that every plot is off the road and in reach of it.

| Map | Setting | Idea | Horde |
| --- | --- | --- | --- |
| Greenvale | Summer valley with a windmill and a river | One winding road over a bridge | The full roster in teaching order |
| Ironridge | Autumn highland pass with mines and forges | Two mine entrances merge at a gorge bridge, so the bridge is the chokepoint and the opening is split | Armor and siege arrive early |
| Frostmere | Winter crossroads beside a frozen lake | One long road crosses itself, and flyers come in over the lake | Fast packs, the restless dead, and flyers |

Each entrance is its own full route to the castle. Targeting compares how far each monster still has to go, and soldiers can rally to either road.

### Generated maps

Run mode plays on maps generated from a seed and composed from a painted kit in the same style as the hero maps.

**Kit.** `tools/art/kit.py` builds `web/assets/v3/kit/`.

- Terrain: seamlessly tiling grass, meadow, dirt, stone, water, cliff, and forest floor, plus 16 corner autotile transitions. Dirt, stone, and cliffs blend through those tiles. Forest edges and ponds take a rounder edge from the same corners.
- Roads and rivers: cross-section strips that tile along their length, a painted stone bridge, and cobbled junctions.
- Props: 37 pieces listed in `tools/kitdefs.py`, among them the castle, two lairs, trees, rocks, houses, a windmill, a farm, walls, a gate, palisades, fences, banners, and torches. Each casts its own shadow, and lit props carry torches, windows, and chimney smoke into the dusk lighting.

**Generator.** `genmap.blood` builds the same map from the same seed and depth.

1. A castle, an entrance, and usually a river are placed on a 7 by 4 lattice. A search tries many routes and keeps the one that sweeps across the field in a few broad bends. A route may cross itself at a crossroads.
2. Up to two more entrances join the main road at T junctions.
3. Every occupied cell is one modular piece: straight, curve, T, crossroads, end, or bridge. Junctions, bridges, and ends pin the road. Between them the pieces flow into one smooth stretch, so the lattice does not show.
4. The river runs in its own pieces and passes square under each bridge.
5. Flyers get their own route on most maps.
6. Terrain is laid on a finer lattice: woods and cliffs around the rim, a paved forecourt, bare earth at lairs, ponds in open ground.
7. Plots are spread along every road, favoring bends, and kept off water and out from under the controls.
8. Props dress what is left: a hamlet, banks, copses, then palisades, walls, and dense woods on the rim. Any prop whose body would cover a road is refused.

**Depth.** `gen_opts(depth)` fills `GenOpts`, the scaling hooks: the chance of a second and third entrance, crossroads, rivers, and flyers, the plot count, and road length. Deeper maps have more entrances, more crossroads, fewer plots, and shorter roads. A mode may set any hook directly.

**Validation.** `validate` checks that every route is connected and reaches the castle, that lengths are in range, that road and water share a cell only at a bridge, that the plot count is exact and every plot is well placed, that most of each road is covered, that the flight path is guarded, and that no prop hides a road. The generator retries until a map passes. `run_tests.blood` generates many seeds across depths, and `balance_tests.blood` plays generated maps with the simulation.

**Composition.** `web/kit3.js` paints the result into one image that runs through the same ground shader as the hero maps. Three color grades vary the shared kit.

**Access.** `?seed=123` opens an endless run on that map. `&depth=0..20` and `&diff=0..2` are optional. Words work as seeds, and an empty `?seed=` picks one.

### Endless director

`director.blood` writes every wave of a run from the seed and the wave number.

- **Budget.** Each wave spends a threat budget. A monster's cost comes from its health, armor, resistance, speed, and abilities, the same measure used to tune the campaigns. The budget grows quickly to wave 22 and slowly after, and whatever the roster cannot fill evens out in health.
- **Rhythm.** Waves come in acts of five: breather, build, build, spike, boss.
- **Scaling.** Health follows the campaign curve to wave 16 and then compounds 13 percent per wave without limit. Monsters gain armor from wave 9, up to 20 points, and speed from wave 7, up to 25 percent.
- **Roster.** Each monster has an earliest wave, shuffled per seed. Waves draw from eight themed warbands, and a debuting monster arrives in a smaller group without elites. Maps without a flight path send no flyers.
- **Entrances.** The second entrance opens after wave 5, or after wave 2 from depth 2, and the third after wave 10.
- **Bosses.** The dragon leads every fifth wave, growing to full strength by wave 25. From wave 15 each dragon carries a trait of its own.
- **Fit.** Shorter roads and extra entrances get a gentler curve. Each level of depth adds 4 percent health, up to depth 10.
- **Economy.** Bounty per wave follows a fixed curve, so income stays predictable whatever the mix.

From wave 6 some monsters are elites. They have 30 percent more health, pay double, and wear a colored ring and mark.

| Elite | Effect | Counter |
| --- | --- | --- |
| Ironclad | Heavy plating turns aside arrows. | Mage, Alchemist |
| Swift | Moves much faster. | Barracks, Frost Spire |
| Hulking | Far more health. | Ballista |
| Warded | Shrugs off magic. | Archer, Ballista, Catapult |
| Mending | Regenerates health. | Fire stops its healing |
| Stalwart | Resists slows and ignores stuns. | Raw damage |

**Luck.** Every roll has its own stream of the run seed, so the same seed and the same choices replay the same run.

- A treasure caravan crosses about one wave in six from wave 4. Breaking it pays 120 gold plus 12 per wave. Letting it pass costs nothing.
- A gold chest appears beside the road about one wave in five and waits 20 seconds for a tap.
- 4 percent of shots strike twice as hard, and 2.5 percent of kills drop extra gold.
- Weather holds for one act. The first act is fair unless the run starts at depth 2 or more.

| Weather | Effect | Counterplay |
| --- | --- | --- |
| Fog | Towers see 15% less far. | Mages and towers beside a War Banner see through it. |
| Blood Moon | Foes move 15% faster and carry 10% more health. | Kills pay 30% more and soldiers hold twice as long. |
| Rain | Mud slows foes by 15%. Fire is 30% weaker. | Magic hits 20% harder. |
| Gale | Flyers move 20% faster. | Archers and Ballistas gain 15% range. |

### Juice and feedback

- Towers drop in with dust and overshoot, recoil when firing, and burst with gold sparks on upgrade.
- Catapult and trebuchet arms swing and reload. Ballistas and bombards turn toward their target and recoil. Banners wave, crystals orbit, and vats bubble.
- Creatures blend painted key poses for windups and strikes with a deformable mesh that carries each gait: a goblin's hop, an orc's stomp, a warg's gallop, a necromancer's glide, and wingbeats for flyers.
- Projectiles arc and trail. Impacts throw sparks, embers, ice shards, smoke, and debris, and leave brief scorch or frost marks.
- Hits flash and nudge the target. Health bars show a trailing chip of recent damage, with small marks for burning, poison, and chill on sturdier foes and for cracked armor. Deaths topple in a puff of dust, flyers drop, skeletons scatter, and rams leave a wreck.
- The world stays alive between waves: flowing water, waterfall mist, chimney smoke, turning sails, torches, drifting leaves, birds, and cloud shadows.
- Daylight sinks toward dusk as the campaign advances, and torches, windows, forges, and towers light the ground. Ironridge sheds autumn leaves and Frostmere snows. Endless runs pass through dusk and back to dawn every thirty waves.
- Screen shake is short and can be turned off. Reduced motion stills ambient animation and removes shake and overshoot.

### Boss waves

The Red Dragon arrives every fifth wave with an escort, its own music, and a larger health bar marked at two thirds and one third.

- At two thirds it roars, which hastens its escort up behind it and calls bats. From then on it breathes fire that silences a tower for five seconds.
- At one third it enrages: it moves faster, breathes more often, and scorches nearby soldiers.
- No burst of damage skips a phase. The dragon always gets to roar and to try one breath.
- Every ability winds up for 1.6 seconds with a warning on the ground. Meteor breaks the windup. Guard shields every tower for ten seconds, restores disabled ones, and heals soldiers. Once every five waves it also mends up to three lives, never past the starting count. A dragon that reaches the castle costs six lives.

### Difficulty

| Difficulty | Gold | Lives | Monster health | Monster speed |
| --- | --- | --- | --- | --- |
| Easy | 320 | 25 | 85% | 96% |
| Normal | 270 | 20 | 100% | 100% |
| Hard | 250 | 18 | 110% | 102% |

Ironridge adds 40 starting gold to cover its split opening. Endless continues past wave 20 by replaying the second half of the campaign with growing health.

The commander in `balance.blood` plays like a capable player. It balances building against upgrading, picks specializations for the waves ahead, guards the flight path, rallies soldiers inside its kill zone, and takes about a third of each early call bonus. It never casts Meteor or Guard. `sweep.blood` has it play 36 varied mixed builds on every map and difficulty:

| Map | Easy | Normal | Hard |
| --- | --- | --- | --- |
| Greenvale | 100%, 24.1 lives | 94%, 16.0 lives | 50%, 9.6 lives |
| Ironridge | 100%, 24.2 lives | 89%, 14.5 lives | 44%, 9.1 lives |
| Frostmere | 100%, 24.1 lives | 94%, 14.2 lives | 47%, 8.2 lives |

Each cell is the win rate and the average lives left in wins. On normal, a defense of any single tower type and a defense of only five towers lose on every map. Across 96 endless runs every run ended between waves 20 and 31, with medians of 27, 24, 23, and 22 at depths 0, 2, 4, and 6.

`balance_tests.blood` guards this in CI. A mixed build wins each map on each difficulty, single tower and five tower builds lose on normal, and seven generated runs get through wave 10 without a spike, three of which play on to a defeat between waves 16 and 34.

## Game modes

v3 has two modes, chosen on a mode select screen. Run mode is a pure roguelike. Campaign is a roguelite that builds toward Legendary. Nothing earned in one affects the other.

### Run mode

The rules below are playable now through `?seed=`. Milestone 4 adds the entry on the mode select screen.

- Every run starts on a fresh generated map with Archer, Barracks, and Mage, which together cover air, blocking, and armor.
- After waves 2, 5, 8, and every third wave after, the player picks one of three boons. The next wave waits for the choice.
- The first two picks each offer two new towers and the next three offer one. The Royal Charter, which unlocks specializations, is offered by wave 8 at the latest.
- Specialized towers can train as veterans for 12 percent more power per rank at a rising price, so late gold still matters.
- Guard mends two lives once per act.
- A run ends in defeat. The best wave, best score, and number of runs are kept as statistics and grant nothing.

| Boon | Effect | Stacks |
| --- | --- | --- |
| Whetstone | All towers deal 15% more damage. | 5 |
| Fletcher's Quiver | Archers fire 25% faster. | 3 |
| Arcane Prism | Mages deal 30% more damage. | 3 |
| Siege Anvil | Catapults and Ballistas deal 25% more damage. | 3 |
| Merchant's Purse | Gain a purse of gold at once. | Any |
| Grail of Dawn | Gain 5 lives and raise your limit by 5. | 3 |
| Spyglass | Towers gain 10% range. | 3 |
| Hourglass | Foes move 8% slower. | 3 |
| Lucky Clover | +8% chance for a shot to strike twice as hard. | 4 |
| Mason's Hammer | Towers and upgrades cost 10% less. | 3 |
| Royal Charter | Unlocks specializations for every tower. | 1 |
| Ember Vial | Alchemists deal 35% more damage. | 3 |
| Dragon Scale | Deal 30% more damage to bosses and elites. | 3 |
| Wayfarer's Lantern | Weather no longer hinders you. Its gifts remain. | 1 |
| War Horn | Kills pay 20% more gold. | 3 |
| Oath Shield | Soldiers gain 40% health and damage. | 3 |

### Campaign and Legendary mode

Planned for milestone 4.

- **Overworld.** A hand-painted realm map with a path of stages that unlock in order. The three hero maps anchor three regions, and fixed seeds from the generator fill the stages between them, so every player walks the same road. Each region ends in a boss stage.
- **Stages.** A short intro names the stage and its twist. Clearing a stage earns one to three stars by lives kept. Each cleared stage opens two optional challenges: Heroic, with fewer and harder waves, and Iron, with a restricted set of towers.
- **Unlocks.** The campaign starts with two or three towers. Clearing key stages unlocks the rest, each with a painted reveal. The compendium marks locked and new entries.
- **Permanent upgrades.** Stars and renown earned on every play, wins and losses alike, buy upgrades in an armory: each specialization on its own, and perks that change how a tower or spell plays. Examples are a fourth soldier, a second meteor charge, or archers whose volleys mark a target. Every purchase is large enough to see on the field, and none is a one percent stat.
- **Pacing.** Early unlocks come every play or two. Later tiers take several plays each, and a maxed roster takes many hours.
- **Legendary.** Opens after the campaign. It is a fixed-length gauntlet of seeded waves with elites and weather, tuned so that a fully upgraded roster played well wins about 25 to 30 percent of attempts and partial rosters win far less often.
- **Quick Play.** Any hero map reached in the campaign stays available for free play.
- **Progress.** Stored locally and usable offline, with a reset option. Milestone 5 syncs it.

**Tuning.** The headless simulation will play whole careers to measure plays needed per unlock tier, and will measure Legendary win rates at several upgrade levels, from the starting roster through partial unlocks to a maxed roster. The measured numbers go here in milestone 4.

### Accounts and sync

Planned for milestone 5.

- Sign in with Google uses Google Identity Services in popup mode. The browser posts the ID token to the server, which checks its signature against Google's published keys, its issuer, its audience, and its expiry, then issues its own session cookie.
- Progress is stored in SQLite on a Docker volume, keyed by the token's `sub`. It holds campaign progress, unlocks, statistics, and settings.
- The game always writes locally first and works offline. On sign-in and on reconnect the two copies merge: stars and bests keep the higher value, unlocks are unioned, and settings take the newer change. A reset raises a generation counter so an old device cannot bring erased progress back.
- Signed-out play is unchanged and stays on the device.
- The backend is a small service behind nginx in the same image, under `/api/`. The service worker never caches `/api/`. Without `GOOGLE_CLIENT_ID` the sign-in button stays hidden.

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
7. `web/painted.js` draws everything in a few WebGL2 batches. `web/battle3.js` stages combat, `web/field3.js` draws route markers, weather, and treasure, `web/anim3.js` animates creatures, `web/rig3.js` assembles siege engines, and `web/art3.js` holds sizes, anchors, and light positions. `web/ui3.js` builds the dock, specialization choices, wave preview, and compendium. `web/run3.js` builds the boon picks and the run interface.
8. `balance.blood` holds the commander that plays maps headlessly. `sweep.blood` measures win rates with `blood run --release main`.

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
