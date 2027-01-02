# TD v3 design

TD v3 turns the game into a medieval fantasy tower defense in a painterly style. Since v3.2 its world is fully 3D. This doc records what the best-loved games in the genre do well and how v3 applies it.

## Rollout

| Milestone | Scope |
| --- | --- |
| 1 | Research, art direction, painted renderer, first art pass on Greenvale |
| 2 | Full tower and monster roster, art, animation, and the v3 battle rules |
| 3 | Ironridge and Frostmere, boundaries, balance rework, headless balance simulation, modular map kit, seeded map generator, endless wave director, and a playable seeded run |
| 4 | Mode select, Run mode entry, the Campaign overworld with stages, stars, and challenges, permanent unlocks, and Legendary mode tuned with the simulation |
| 5 | Sign in with Google, the progress store in the container, and sync across devices |
| 6 | Audio, UI polish, removal of the v2 rules and renderer, v3.0.0 release |
| v3.1 | Rigged 3D creatures, wave banners, the Meteor sequence, and a 3D compendium viewer |
| v3.2 | Rigged 3D towers with crews, a rotatable 3D battlefield and overworld, drag to build and aim, a compact tower panel, popup placement, a heavier Meteor, 105 achievements, and [UX guidelines](UX-GUIDELINES.md) |

All six milestones are done. Milestone 6 also added `/privacy` and `/terms` and the option to delete an account's data.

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
- Nothing hides an enemy. Scenery stays off the road and thins out when it stands before the field, and an enemy behind a tower shows through it.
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
- The next wave's makeup is shown as portraits before it arrives, and a tap on one names its counter. Arrows mark each entrance it will use, and chevrons trace the flight path when flyers are coming.
- The first wave waits for the player. Later waves can be called early for bonus gold, which the horn shows beside a dial of the time left.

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
- Roads were traced from the original paintings, and tests assert that every plot is off the road and in reach of it.

| Map | Setting | Idea | Horde |
| --- | --- | --- | --- |
| Greenvale | Summer valley with a windmill and a river | One winding road over a bridge | The full roster in teaching order |
| Ironridge | Autumn highland pass with mines and forges | Two mine entrances merge at a gorge bridge, so the bridge is the chokepoint and the opening is split | Armor and siege arrive early |
| Frostmere | Winter crossroads beside a frozen lake | One long road crosses itself, and flyers come in over the lake | Fast packs, the restless dead, and flyers |

Each entrance is its own full route to the castle. Targeting compares how far each monster still has to go, and soldiers can rally to either road.

### Generated maps

Run mode plays on maps generated from a seed and built in 3D in the same style as the hero maps.

**Kit.** `tools/art/kit.py` builds the terrain textures in `web/assets/v3/kit/`: seamlessly tiling grass, meadow, dirt, stone, water, cliff, forest floor, and road, a winter set, and a road strip. `tools/kitdefs.py` lists the 37 kinds of prop the generator places, and each stands for a 3D model.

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

**Composition.** `web/land3.js` raises the result into the same kind of 3D land as the hero maps. Three looks vary the shared scenery, and the campaign adds a high autumn and a winter look. See [The 3D world](#the-3d-world).

**Access.** Run on the mode select screen opens an endless run on a new map. The game never shows the seed. For development `?seed=123` opens the map of that seed. `&depth=0..20` and `&diff=0..2` are optional. Words work as seeds, and an empty `?seed=` picks one.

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

- Towers rise piece by piece when built, transform in a burst of gold sparks when upgraded, and collapse when sold.
- Every tower level has its own attack, with anticipation, release, and follow-through. Archers draw and loose, crews crank, load, and light fuses, crystals charge with arcing energy, and alchemists hurl flasks. See [3D towers](#3d-towers).
- Every monster and soldier is a rigged 3D model with its own gait: a goblin's scamper, an orc's stomp, a warg's gallop, a necromancer's glide, and wingbeats for flyers. See [3D creatures](#3d-creatures).
- Projectiles are solid, arc, and trail, and each tier has its own. Impacts throw sparks, embers, ice shards, smoke, and debris, and leave brief scorch or frost marks.
- Hits flash and make the target flinch. Health bars show a trailing chip of recent damage, with small marks for burning, poison, and chill on sturdier foes and for cracked armor. The dead collapse and then burn away: knights crash onto their backs, flyers drop, skeletons scatter into bones, and rams cave in.
- Each wave opens with a gilded crest carrying its number and a short sting. Dragon waves get a black iron crest with dragon heads, fire, and a red vignette. The last wave of a battle, and the champion who leads it in the campaign, get a crowned crimson crest. The crest never blocks input, and under reduced motion it only fades.
- Meteor darkens the sky and drops a burning rock that slows just before it lands, then bursts in layers of fire that fling bodies and burning debris and leave a smouldering crater. See [Meteor](#meteor).
- The world stays alive between waves: flowing water, waterfall mist, chimney smoke, turning sails, torches, drifting leaves, birds, and cloud shadows.
- Daylight sinks toward dusk as the campaign advances, and torches, windows, forges, and towers light the ground. Ironridge sheds autumn leaves and Frostmere snows. Endless runs pass through dusk and back to dawn every thirty waves.
- Screen shake is short and can be turned off. Reduced motion calms ambient animation and removes shake.

### Boss waves

The Red Dragon arrives every fifth wave with an escort, its own banner and music, and a larger health bar marked at two thirds and one third. When its fall ends a battle, the tally waits for it to hit the ground.

- At two thirds it roars, which hastens its escort up behind it and calls bats. From then on it breathes fire that silences a tower for five seconds.
- At one third it enrages: it moves faster, breathes more often, and scorches nearby soldiers.
- No burst of damage skips a phase. The dragon always gets to roar and to try one breath.
- Every ability winds up for 1.6 seconds with a warning on the ground. Meteor breaks the windup. Guard shields every tower for ten seconds, restores disabled ones, and heals soldiers. Once every five waves it also mends up to three lives, never past the starting count. A dragon that reaches the castle costs six lives.

### Meteor

Meteor is dragged from its button onto the field, or clicked and then aimed. A ring on the ground shows the blast, the foes inside it light up, and a tag counts them. While it is aimed the battle eases over 0.15 seconds to a fifth of normal speed, whatever speed is set, and returns to that speed afterward.

The sequence lasts about two and a half seconds. The sky darkens and a sigil marks the target. The rock rushes in over 0.6 seconds, crawls for half a second just above the ground, and lands 1.3 seconds after the cast. Everything freezes for 0.09 seconds, the blast plays out slowly, and the battle is back at full speed a second later.

- The blast layers a white core, a rolling fireball, a rising column, and secondary bursts around it, with a shockwave, a wall of dust, sparks, and embers.
- Burning chunks fly out on arcs, bounce, and smoulder. Fires and columns of smoke linger over a scorched crater.
- Those killed are thrown clear of the blast as they die.
- The camera is shoved and shaken, colors split for a moment, a deep boom rumbles on under clattering debris, and phones vibrate.
- Lower graphics settings, distant views, and crowds thin the debris and smoke.

- The simulation resolves the strike on the frame it is cast, exactly as before. A windup broken by Meteor is broken at once, and the rules and balance tests are untouched.
- While the rock falls, the renderer, the HUD, and the sound hold back the outcome. Survivors keep walking with the simulation and the doomed keep walking at the pace they had.
- Slow motion only spaces out the fixed simulation steps. Under half a second of battle passes during the fall at any game speed. Opening a menu lands the rock at once.
- Reduced motion shortens the fall and drops the slow motion, shake, and push of the camera, halves the debris, and softens the flash.

### Difficulty

| Difficulty | Gold | Lives | Monster health | Monster speed |
| --- | --- | --- | --- | --- |
| Easy | 320 | 25 | 85% | 96% |
| Normal | 270 | 20 | 100% | 100% |
| Hard | 250 | 18 | 110% | 102% |

Ironridge adds 40 starting gold to cover its split opening. Endless continues past wave 20 by replaying the second half of the campaign with growing health.

The commander in `balance.blood` plays like a capable player. It balances building against upgrading, picks specializations for the waves ahead, guards the flight path, rallies soldiers inside its kill zone, and takes about a third of each early call bonus. Outside the campaign it never casts Meteor or Guard. `sweep.blood` has it play 36 varied mixed builds on every map and difficulty:

| Map | Easy | Normal | Hard |
| --- | --- | --- | --- |
| Greenvale | 100%, 24.1 lives | 94%, 16.0 lives | 50%, 9.6 lives |
| Ironridge | 100%, 24.2 lives | 89%, 14.5 lives | 44%, 9.1 lives |
| Frostmere | 100%, 24.1 lives | 94%, 14.2 lives | 47%, 8.2 lives |

Each cell is the win rate and the average lives left in wins. On normal, a defense of any single tower type and a defense of only five towers lose on every map. Across 96 endless runs every run ended between waves 20 and 31, with medians of 27, 24, 23, and 22 at depths 0, 2, 4, and 6.

`balance_tests.blood` guards this in CI. A mixed build wins each map on each difficulty, single tower and five tower builds lose on normal, and seven generated runs get through wave 10 without a spike, three of which play on to a defeat between waves 16 and 34.

## Game modes

v3 has two modes, chosen on a mode select screen that shows progress in each. Run mode is a pure roguelike. Campaign is a roguelite that builds toward Legendary. Nothing earned in one affects the other.

### Run mode

The Run entry offers three difficulties and three depths (0, 3, and 6). `?seed=` still opens a run directly for development.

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

The campaign is a march across one realm. Every battle pays renown, and renown buys permanent upgrades in the Armory. The goal at the end is Legendary. `tools/campdefs.py` defines the stages, upgrades, and economy, `campaign.blood` runs the battles, and `web/camp3.js` draws the menus.

#### Overworld and stages

The overworld is a 3D diorama raised from a hand-painted map, with twelve stages along one road. Each of its three regions holds three stages and ends at a hero map, where the Red Dragon waits. The nine stages in between use fixed generator seeds, so every player walks the same road and meets the same waves. A high autumn look dresses the Iron Ridge, and snow, ice, and snowbound scenery dress the Frost Mere.

Stages open in order. The next one glows, a hero walks the road toward it, and lands not yet reached lie under a veil. Stages that unlock a tower show it. Drag pans the map, a two-finger twist or right drag turns it a little, and pinch or wheel zooms. On a phone it opens on the next stage.

| # | Stage | Layout | Waves | New here | Finale | Iron towers | Unlocks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Wheatfield Road | Bridge | 6 | Goblin, Warg | Champion Goblin | Archer and Catapult | Mage |
| 2 | Wolfden Wood | One road | 8 | Orc Brute, Dire Bat | Champion Warg | Archer and Mage | Alchemist |
| 3 | The Millrace | Bridge | 10 | Armored Knight, Shield-bearer | Champion Armored Knight | Mage and Catapult | |
| 4 | Greenvale | Hero map | 12 | Shaman | Red Dragon | Archer and Alchemist | Ballista |
| 5 | Ember Loop | Crossroads, bridge | 10 | Skeleton, Troll | Champion Troll | Ballista and Alchemist | War Banner |
| 6 | The Twin Cuts | Two entrances, bridge | 12 | Siege Ram | Champion Siege Ram | Mage and Barracks | |
| 7 | Mistfall Gorge | Two entrances, bridge | 12 | Wyvern, Fog | Champion Orc Brute | Ballista and Catapult | |
| 8 | Ironridge | Hero map, two entrances | 15 | | Red Dragon | Archer and Mage | |
| 9 | Rimewood | Bridge | 12 | Necromancer | Champion Armored Knight | Ballista and Alchemist | |
| 10 | Barrow Crossing | Crossroads | 14 | Blood Moon | Champion Troll | Mage and Catapult | |
| 11 | Howling Pass | Three entrances | 14 | Gale | Champion Siege Ram | Archer and Ballista | |
| 12 | Frostmere | Hero map, crossroads | 20 | | Red Dragon | Ballista and Mage | Legendary |

- **Intro.** Tapping a stage shows its battlefield, one line on its twist, the wave and life counts, the horde with newcomers marked, and the reward. Tapping a monster names its counter.
- **Waves.** Each stage covers a stretch of the twenty wave curve. A stage that starts partway along it hands over most of the skipped gold at the start. Newcomers debut one at a time in a smaller group. Elites appear from stage 5.
- **Finales.** An ordinary stage ends with a champion, an oversized monster of one kind that costs five lives if it gets through. Boss stages bring the dragon halfway and at the end, and Frostmere brings it every fifth wave. Ironridge's last dragon is Ironclad and Frostmere's is Warded.
- **Stars.** Keeping 18 of 20 lives earns three stars, 10 earns two, and any win earns one. Daylight sinks toward dusk over the length of each stage.
- **Challenges.** Clearing a stage opens two optional challenges worth one star each, for 60 stars in all. Heroic is six hard waves thick with elites. Iron is four long waves with only two tower types, and it sends no flyers those towers cannot answer. Both give 10 lives.
- **Spells.** Meteor is free in the campaign and recharges in 45 seconds. Guard costs 35 gold and mends three lives once every five waves, or two in challenges and Legendary.

#### Unlocks and the Armory

The campaign starts with Archer, Barracks, and Catapult. Mage, Alchemist, Ballista, and War Banner are earned by clearing stages 1, 2, 4, and 5.

The Armory sells 32 permanent upgrades: each of the 14 specializations on its own, and 18 perks. Stars open its tiers and are never spent. Renown pays for upgrades. A tower's upgrades can be bought once the tower is earned. Without a specialization a tower stops at tier three. Upgrades apply only in the campaign and Legendary.

| Tier | Stars to open | Renown each | Specializations | Perks |
| --- | --- | --- | --- | --- |
| Squire | 0 | 110 | Longbow Rangers, Fire Bombard, Storm Spire, Paladins | Hunter's Mark, War Chest |
| Knight | 10 | 260 | Venom Hunters, Frost Spire, Repeater, Treasury, Berserkers, Greek Fire | Fourth Recruit, Earthshaker, Rune Snare, Aegis of Dawn |
| Champion | 24 | 600 | Trebuchet, Dragonslayer, Royal Standard, Plague Works | Shield Wall, Skyburst, War Drums, Scorched Earth |
| Legend | 40 | 950 | None | Twin Nock, Scattershot, Arcane Echo, Wildfire, Skewer, Headsman, Twin Comets, Dragonbane |

Each perk changes what happens on the field and has its own visible effect.

| Perk | Tier | For | Effect |
| --- | --- | --- | --- |
| Hunter's Mark | Squire | Archer | Every fourth shot marks its target. Marked foes take 20% more damage. |
| War Chest | Squire | Command | Begin every battle with 100 more gold. |
| Fourth Recruit | Knight | Barracks | Every barracks fields a fourth soldier. |
| Earthshaker | Knight | Catapult | Impacts slow foes and crack 30% of their armor. |
| Rune Snare | Knight | Mage | Magic slows every foe it hits by 25%. |
| Aegis of Dawn | Knight | Command | Guard is free, lasts longer and raises fallen soldiers. |
| Shield Wall | Champion | Barracks | Soldiers gain 50% health and damage and return in half the time. |
| Skyburst | Champion | Alchemist | Alchemists can hit flyers. Flasks burst wider and hit 40% harder. |
| War Drums | Champion | War Banner | Banners reach 20% further and guard nearby towers from stuns. |
| Scorched Earth | Champion | Command | Meteor stuns foes and leaves the ground burning. |
| Twin Nock | Legend | Archer | Archers loose one extra arrow with every shot. |
| Scattershot | Legend | Catapult | Each impact scatters three smaller stones into the crowd. |
| Arcane Echo | Legend | Mage | Every third cast strikes twice. |
| Wildfire | Legend | Alchemist | Foes that die burning, poisoned or inside a plague cloud explode. |
| Skewer | Legend | Ballista | Bolts punch through into a second foe for 40% damage. |
| Headsman | Legend | Ballista | Ballistas finish off any foe left under 15% health. |
| Twin Comets | Legend | Command | Meteor holds a second charge and recharges 25% faster. |
| Dragonbane | Legend | Command | Deal 20% more damage to bosses and elites. |

- **Reveals.** Every new tower, purchase, Armory tier, and the opening of Legendary gets a full screen reveal. A new tower rises on a painted dais as its live 3D model, and other prizes drop onto it, under turning rays of light with their stats beneath.
- **Compendium.** Inside the campaign, locked towers and specializations are greyed and say how to earn them. Newly earned towers, specializations, and newly met monsters carry a New mark until viewed. Owned perks are listed on their tower's page and on the tower's panel in battle.

#### Renown

| Source | Renown |
| --- | --- |
| Each wave cleared, win or lose | 4, plus 0.5 per stage along the road. Challenge waves pay double |
| Victory | 20, plus 3 per stage |
| First clear of a stage | 40, plus 10 per stage |
| Each new star | 15 |
| First clear of a challenge | 60, plus 10 per stage |
| Legendary | 12 per wave cleared and 400 for victory |

Retreating keeps the renown of the waves cleared. The first victory pays enough for the first upgrade. The whole Armory costs 15,660 renown.

#### Legendary

Clearing Frostmere opens Legendary: fifteen waves and 15 lives. Every attempt draws a new seed, which picks one of the three hero maps and writes the waves.

- The whole roster is on the march by wave 8. Roughly one monster in six is an elite.
- A dragon with a trait of its own leads waves 5, 10, and 15.
- The first five waves are clear. The next two acts bring one harsh sky, fog or blood moon, and one kinder one, rain or gale.
- The opening is gentle so that a half filled Armory still gets a real fight. On top of the usual curve, monster health climbs about 10 percent per wave until wave 12 and 3 percent per wave after. Each map has its own health scale.
- The battle is fought at dusk under a red rim, and wins, attempts, and the best wave are recorded.

#### Quick Play and progress

Quick Play offers the original twenty wave battles with every tower and specialization, on any difficulty. Greenvale is always open. Ironridge and Frostmere open when the march reaches them, or at once for players who already hold stars there.

Progress lives in `localStorage` (`web/progress3.js`) and works offline. Settings has a reset that asks twice. Records use stable names and only grow, so copies from several devices merge cleanly.

#### Measured pacing

`career.blood` plays whole careers. The simulated player attacks the next stage, sometimes detours to a challenge or a replay, does so more often after a defeat, and spends renown as soon as it can afford something, favoring cheaper upgrades. After the campaign it tries Legendary once, mops up missing stars, replays late stages, and returns to Legendary more often as its Armory fills. Hours assume normal speed with eight seconds of planning per wave.

Sixteen careers, `blood run --release main -- career 16 250`. All figures are medians.

| Tier | Upgrades | Renown each | Plays per upgrade | First bought on play | Half bought on play | All bought on play |
| --- | --- | --- | --- | --- | --- | --- |
| Squire | 6 | 110 | 0.7 | 1 | 3 | 4 |
| Knight | 10 | 260 | 1.1 | 6 | 10 | 15 |
| Champion | 8 | 600 | 3.4 | 19 | 28 | 42 |
| Legend | 8 | 950 | 5.6 | 47 | 64 | 87 |

The campaign is finished on play 16, after about 2.6 hours, owning 15.5 upgrades on average. The Armory is full on play 87, after about 12.4 hours. A play earns 182 renown on average, and 69 percent of plays are won.

#### Measured stage difficulty

`blood run --release main -- stages 36` plays each battle with 36 mixed builds. In the campaign the commander also casts Meteor and Guard. Story battles use the number of upgrades a typical career owns on arrival, and challenges use five more. Stars are averaged over wins. The last two columns are story battles with no upgrades (`stages 24 0 100 bare`) and the median play on which careers cleared the stage.

| Stage | Upgrades | Story wins | Stars | Heroic wins | Iron wins | Wins with no upgrades | Cleared on play |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1. Wheatfield Road | 0 | 100% | 3.0 | 86% | 89% | 100% | 1 |
| 2. Wolfden Wood | 1 | 100% | 2.8 | 89% | 89% | 100% | 2 |
| 3. The Millrace | 2 | 94% | 2.7 | 89% | 81% | 71% | 3 |
| 4. Greenvale | 4 | 100% | 2.7 | 89% | 89% | 50% | 4 |
| 5. Ember Loop | 6 | 97% | 2.2 | 69% | 78% | 0% | 5 |
| 6. The Twin Cuts | 6 | 97% | 2.5 | 72% | 72% | 0% | 6 |
| 7. Mistfall Gorge | 8 | 97% | 2.2 | 86% | 78% | 0% | 7 |
| 8. Ironridge | 9 | 92% | 1.9 | 78% | 78% | 0% | 9 |
| 9. Rimewood | 10 | 92% | 2.0 | 72% | 69% | 0% | 10 |
| 10. Barrow Crossing | 12 | 89% | 2.3 | 72% | 78% | 0% | 12 |
| 11. Howling Pass | 14 | 86% | 2.0 | 72% | 72% | 0% | 14 |
| 12. Frostmere | 16 | 78% | 2.2 | 69% | 67% | 0% | 16 |

#### Measured Legendary win rates

`blood run --release main -- legend 600 100 99 50000` plays 600 attempts at each upgrade level on seeds that were not used for tuning. Partial rosters fill the lower tiers first in a random order. The commander plays its best, choosing specializations for the waves ahead.

| Upgrades | Win rate | Greenvale | Ironridge | Frostmere | Average wave of defeat | Renown per attempt |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | 0% | 0% | 0% | 0% | 6.4 | 64 |
| 8 | 0% | 0% | 0% | 0% | 8.0 | 84 |
| 16 | 0% | 0% | 0% | 0% | 9.0 | 96 |
| 20 | 0% | 0% | 0% | 0% | 9.6 | 102 |
| 24 | 0.2% | 0.5% | 0% | 0% | 10.3 | 112 |
| 26 | 0.8% | 1.0% | 0.5% | 1.0% | 11.3 | 126 |
| 28 | 3.2% | 3.6% | 2.1% | 3.8% | 12.1 | 147 |
| 30 | 10.8% | 10.2% | 9.2% | 13.0% | 12.8 | 189 |
| 32 (maxed) | 26.2% | 28.9% | 25.1% | 24.5% | 13.4 | 261 |

A second sample of 3,000 maxed attempts on other seeds won 28.6 percent: 29.4 on Greenvale, 27.5 on Ironridge, and 28.9 on Frostmere. Winners kept about 6 of 15 lives, and 99 percent of losses came in the last five waves.

The climb is steep because each top tier perk is large and outcomes swing sharply with strength. In a leave-one-out test at reduced monster health (`perks 500 91`, 47 percent wins with everything), removing any single perk cost between 4 and 14 points, and each Legend tier perk cost 9 to 14.

`camp_tests.blood` guards this in CI. It checks every stage's map and waves, each perk, and the rewards. Typical rosters clear five stages and two challenges, an empty Armory loses Ironridge and Legendary, and a maxed roster wins one Legendary seed and loses another in the last act.

### Accounts and sync

Sign in with Google is optional. It opens from a portrait plaque on mode select, a button on the overworld, and Settings. The dialog shows what an account keeps, and once signed in, the state of sync and a ledger of the player's deeds. The spoils screen confirms that a battle was synced.

- **Sign-in.** Google Identity Services runs in popup mode and loads only when the dialog opens. The browser posts the ID token to `/api/auth/google`. The server checks its RS256 signature against Google's published keys, its issuer, its audience, and its expiry, then sets an HttpOnly session cookie that renews with use.
- **Storage.** One SQLite file on a Docker volume holds a record per Google `sub`. The record carries campaign progress and unlocks, Run records, Quick Play stars and wins, achievements, seen hints and compendium entries, and the settings for sound, volume, screen shake, and Endless. Graphics quality and the "new" marks in the compendium stay on each device.
- **Offline first.** The game always writes to `localStorage`. Changes go out a moment later, and again on reconnect, on return to the tab, and when moving between menus.
- **Merge.** Each device remembers the copy it last shared with the server, and the server lays that device's changes over the current record (`web/merge3.js`). Stars and bests keep the higher value. Unlocks are unioned. Renown and tallies add up, so battles fought offline on two devices both count, while a first clear or a purchase made on both counts once. Settings take the newer change. A reset raises a generation counter, so an old device cannot bring erased progress back. Each request carries a sequence number and is applied once even if it is resent.
- **Joining.** On first sign-in, guest progress on the device merges into the account. Settings the account already has win.
- **Signing out** sends what is left and clears the account's progress from the device, so it cannot leak into another account. It returns on the next sign-in. If changes cannot be sent, the game asks first.
- **Deleting.** Delete my data erases the account, its sessions, and its device records from the server at once. The device keeps its progress as guest progress. `/privacy` and `/terms` explain this in plain words.
- **Signed-out play** is unchanged and stays on the device.
- **Service.** `server/` is a small Node service with no dependencies, behind nginx in the same image under `/api/`. The service worker never touches `/api/`. Without `GOOGLE_CLIENT_ID` the service does not start and sign-in stays hidden. `README.md` lists the deployment settings.

## Interface

Every screen shares one kit of walnut plaques, parchment panels, and brass-rimmed buttons. The title sets the crest in the open sky of a painted valley, with a separate painting for upright screens. Settings gathers sound, music and effects volume, screen shake, and graphics. Quick Play lays the three hero maps side by side. Each battle opens with a title card and has a menu to resume, change settings, restart, or leave, and every mode ends on the same kind of spoils panel.

[UX guidelines](UX-GUIDELINES.md) govern every screen.

- **Direct control.** Towers, Meteor, and Rally are dragged out of their buttons with a live preview of range, cost, and targets. A tap on a touch screen teaches the drag. With a mouse, a click picks up, hovering previews, a second click commits, and a right click or Esc cancels. Tapping a plot first and then a tower also builds. `web/hands3.js` reads these gestures.
- **Tower panel.** `web/panel3.js` is a slim sheet above the controls on upright phones and a small card beside the tower elsewhere. It shows three stats and the actions, and unfolds for details. One tap upgrades, trains, or specializes, and hovering or pressing previews the change. Selling takes a half second hold (`web/hold3.js`), as do leaving a battle and signing out.
- **Placement.** `web/place3.js` finds room for a popup clear of reserved regions, and `web/float3.js` applies it to every panel, tooltip, toast, hint, and banner. Notices wait when there is no room.
- **Menus.** Dialogs are tighter on phones and fold secondary details away (`web/fold3.js`).

### Achievements

Achievements have their own screen, opened from mode select. It holds 105 achievements in ten categories: Campaign, Run/Endless, Legendary, Towers, Monsters, Abilities, Economy, Skill/Challenge, Collection, and Secret. The overview shows overall completion, completion by category and rarity, recent unlocks, and the nearest goals. Each page filters by all, unlocked, or locked. Counters with several tiers share one card with a tiered bar, and each tier counts as its own achievement. Secret achievements stay hidden until earned.

- Each achievement has an authored rarity (Common, Rare, Epic, Legendary), shown by a medal drawn in code (`web/deedseal3.js`).
- `web/deeds3.js` defines them and `web/deedtrack3.js` follows a battle through the snapshots, events, and player actions the client already has. A kill is credited to a tower only when the order of events proves the source. Speed and restriction challenges were checked against the simulation. A challenge that names a stage means its Story battle.
- Unlocks carry their date. The seven earlier achievements keep their ids and show no date. Progress already in a save is credited on load with one summary toast. Sandbox battles award nothing.
- The synced record gains a `deeds` block without a schema change. Unlocks are unioned under the earliest date, tallies add up, and bests keep the higher value. The first seven ids stay in `flags` for older clients.

### Compendium

The compendium gives the whole screen to one entry. Entries sit in a rail on the left and details in a panel that folds away on the right. On upright phones both sit below the stage. Fullscreen hides everything but the stage and its controls.

- Each monster and each tower level is shown as the same 3D model the battle uses. Monsters stand on a diorama of the region where it belongs: a tile of that region's ground with a road, a gate, an archer tower, and a defender.
- The camera turns freely around the vertical and tilts between 10 degrees below and 60 above the horizon. It never rolls, and zoom is clamped. Scenery between the camera and the monster fades.
- There are two modes. Still holds the model in a fixed heroic pose. Showcase loops a short fight: the monster walks on, attacks, takes fire from the tower, falls, and returns. Fighters duel the defender, the troll crushes it, the ram batters the gate, flyers swoop, casters hurl spells, and the dragon burns the gate and its guard. The camera stays free throughout.
- A tower's showcase raises it, sends a wave chosen for that level, and fights it off with the tower's own shots, effects, and sounds. Barracks muster soldiers and banners hearten an ally. Stepping up a tier plays the upgrade. `web/keepshow3.js` directs it and `web/host3.js` runs the battlefield's effects on the diorama.
- Phones render the viewer at a lower resolution with a smaller shadow map and fewer particles, and the resolution drops further if frames run slow. Closing the compendium frees its graphics memory.

## Audio

### Music

`CUES` in `web/sound3.js` gives each cue below a slot, and `tools/audio/import_music.py` installs the files. The score was generated with ACE Music V1 Flash from the prompts in the table. Loops are cut to whole bars near -16 LUFS. Stingers are 10.5 second one-shots near -14 LUFS. Browsers get Opus, and Safari gets AAC.

Each loop plays gaplessly from a Web Audio buffer, ending at the exact sample recorded in `music.json`. Loops crossfade when the scene changes. A loop that is left picks up where it stopped, except `boss`, which starts over. Campaign battles play their region's cue, and Legendary keeps its own theme through its dragons.

Stingers play over the lowered loop, which comes back as they end. After a battle the land's theme returns softly behind the spoils. A run that sets a new best ends on `victory`. `unlock` starts 1.15 seconds in, so its swell meets the reveal, and `defeat` ends at 8.7 seconds, where its phrase dies away. The loop also steps back under menus and the biggest sounds. The service worker keeps the music for offline play.

Every prompt began with "instrumental, no vocals", and those for loops ended by asking for a steady tempo, even energy, and no fade out.

| File | Plays | Length | Tempo and key | Prompt |
| --- | --- | --- | --- | --- |
| `menu` | Title and mode select | 89 s loop | 92 BPM, D major | noble medieval fantasy main theme, heroic french horn melody over lute and harp, warm strings, stately frame drums, storybook kingdom at golden hour, hopeful and grand |
| `realm` | Campaign overworld | 92 s loop | 76 BPM, G major | calm medieval exploration music, gentle lute arpeggios, wooden flute melody, soft cello and harp, light tambourine, wandering across a painted kingdom map, peaceful and curious |
| `armory` | Armory | 63 s loop | 84 BPM, A dorian | cozy medieval blacksmith workshop music, plucked lute and hurdy gurdy, low bassoon, soft rhythmic anvil taps and hand drum, warm and industrious, understated |
| `greenvale` | Battles in the Green Vale | 118 s loop | 112 BPM, G mixolydian | lively medieval folk battle music, fiddle and tin whistle melody, strummed lute, bodhran and marching snare, orchestral strings, sunny summer valley defense, brave and playful |
| `ironridge` | Battles on the Iron Ridge | 122 s loop | 100 BPM, D minor | heavy medieval highland battle music, driving low strings and hurdy gurdy drone, deep war drums, anvil percussion, bagpipe and horn melody, mountain forges in autumn, determined and rugged |
| `frostmere` | Battles in the Frost Mere | 120 s loop | 104 BPM, E minor | wintry medieval fantasy battle music, nyckelharpa melody, icy harp and celesta, urgent staccato strings, frame drums and low horns, haunted frozen lake, tense and resolute |
| `run` | Run mode battles | 118 s loop | 120 BPM, A minor | restless medieval roguelike adventure music, galloping fiddle and mandolin ostinato, shawm melody, hand percussion and war drums, mysterious journey into unknown wilds, sly and driving |
| `boss` | Dragon waves | 90 s loop | 138 BPM, C minor | ferocious medieval orchestral dragon battle, pounding war drums and timpani, blaring low brass, frantic strings, wordless choir stabs, fire and fury |
| `legendary` | Legendary gauntlet | 120 s loop | 128 BPM, B minor | epic dark medieval orchestral last stand, relentless string ostinato, massive war drums, heroic yet desperate brass theme, tolling bells, wordless choir, blood red dusk over the final siege |
| `victory` | Battle won, or a new best run | 10.5 s stinger | 110 BPM, D major | short triumphant medieval victory fanfare, herald trumpets and horns, snare roll, lute strum, joyful final chord |
| `defeat` | Battle lost | 10.5 s stinger | 60 BPM, D minor | short somber medieval defeat lament, solo cello and mournful horn, slow descending phrase, single low drum |
| `unlock` | Unlock reveal | 10.5 s stinger | 100 BPM, G major | short magical medieval reward reveal, rising harp glissando, shimmering bells, bright brass swell into a glorious chord |

### Sound effects

130 effects in 230 takes are layered from CC0 recordings: real bows, swords, anvils, fire, and creatures, with horns, harp, and war drums from orchestral sample libraries. Synthesis only adds low thumps, air, and shimmer. Tonal cues share one key family. `tools/audio/build_sfx.py` masters each take to one loudness and packs them into a single sprite per format, under 2 MB. Every tower family and specialization has its own firing and impact sound, arrows clank off plate, and each monster falls in its own way. Horns and war drums call waves, layered with a trumpet flourish or a gong as the banner lands. A dragon's inhale warns of its attack, and Meteor roars down before it bursts. Tower animations cue their own quiet sounds, such as a bowstring creaking, a windlass cranking, or a fuse hissing (`animSound` in `web/sound3.js`), and higher tiers fire with a heavier voice. Quiet ambience for each land, rain, and gale sits under the music.

Combat sounds come from the same events the renderer draws, panned across the view. The engine limits how often and how many times one sound plays, thins crowds, and keeps room for important sounds.

## Art direction

Storybook gouache with chunky, slightly exaggerated proportions, seen from a steep three-quarter camera.

- **Light.** One warm key from the upper left. Shadows fall to the lower right and lean blue-violet. Land, scenery, and figures cast real shadows.
- **Shape.** Towers are squat and wide so they cover little of the road behind them. Monsters have oversized heads, hands, and weapons.
- **Edges.** Icons keep a dark warm rim. Terrain edges are painted without outlines.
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

- **UI.** Painted walnut plaques, brass and iron rims, parchment panels. Grenze, a sturdy roman with blackletter roots, sets all text.
- **Camera.** The default view looks down at 50 degrees over the whole field. Drag pans, pinch or wheel zooms, a two-finger twist or right drag turns, and two fingers sliding together tilt. Portrait phones open on the stretch where the fighting starts.

## 3D creatures

The thirteen monsters, the treasure caravan, and four kinds of soldier are skinned meshes of 2,000 to 5,000 triangles with 20 to 40 bones. The Red Dragon has about 12,000 triangles and over 50 bones. Each has clips for walking, idling, attacking, flinching, and dying, and some add a spell, a roar, fire breath, or rising from bones.

**Why real time.** Pre-rendering every clip from eight headings would take thousands of frames per creature set, far more texture memory than a phone should spend, and would still snap between headings. Drawing the models live costs about 7 MB of downloads for all eighteen, turns smoothly to any heading, blends between clips, stays sharp at any zoom, and lets the compendium show the very same models.

- `web/foes3.js` reads the glTF files and bakes every clip into a texture of bone matrices. The GPU skins the meshes, with one instanced draw per kind.
- Creatures and towers are drawn straight into the 3D world and share its depth, light, and shadows.
- `tools/models/lod.mjs` gives each model two lighter meshes. Size on screen picks one, and past a budget of triangles (260,000 on high, 130,000 on medium, 70,000 on low) everything steps down a level.
- `web/anim3.js` picks the clip. Steps follow the ground covered, attacks are timed so the blow meets the simulation's hit, and spells split at their release to fill the simulation's windup. A monster that reaches the gate strikes it once.
- Shading imitates gouache: a warm key with a soft edge, coloured shadows, a cool rim, and painted metal.

The models are generated by Blender scripts in `tools/models/`. Bodies are sculpted from blended signed distance shapes, decimated, and bound to bones by the shapes that formed them. Armor and weapons are built as rigid pieces. Textures with ambient occlusion and edge wear are baked per model.

## 3D towers

All 35 looks, five for each of seven families, are rigged models of up to about 5,500 triangles and 55 bones, built by `tools/models/towers/` on the shared rig in `tools/models/kit/tower.py`. Each has clips for idling, firing, building, upgrading, and selling. For the last three the body is cut into chunks that rise, settle, or fall on their own.

- Most levels carry a crew with its own idle and its own part in the shot. Higher tiers add crew, shots, and spectacle.
- Bones under `aim` turn toward the target, one per archer where there are several, and `tilt` raises a weapon at flyers. The turn is applied on the GPU over the playing clip.
- `web/tower3.js` reads each tower's cooldown from the simulation and starts the windup so that the release meets the shot. Recovery is hurried to fit before the next windup. The simulation is unchanged.
- Clips carry timed cues that play a sound and a small effect.
- `web/volley3.js` gives every level its own projectile, wake, and impact. Extra arrows in a volley are for show. Banners flourish now and then, and barracks when soldiers muster or are rallied.
- `web/fx3.js` moves effects and `web/solids3.js` draws arrows, bolts, stones, flasks, debris, and shells of fire and light in a few instanced calls.
- Distant towers use lighter meshes, move idle crews less often, and shed fewer effects. Only the first tier of each family loads up front. The next level is fetched while the one below stands.

## The 3D world

- `web/land3.js` shapes every battlefield the same way. Roads and plots lie level, hills and cliffs rise around the rim, rivers cut through and drop at falls, and bridges span them. `web/heroes3.js` lays out the country of the three hero maps. Generated maps take theirs from the generator's terrain and props.
- `web/kit3.js` paints the ground from the terrain textures, and `web/scene3.js` draws sky, land, water, and scenery under one sun, with drifting cloud shade, lamps, dusk, and weather. Shadows of the land are drawn once.
- About eighty pieces of scenery are built by `tools/models/props.py` into three packs in `web/assets/v3/props/`. Foliage is made of cut-out leaf cards and sways in the wind. Snow settles on upward faces in winter. Distant woods use coarse trees.
- `web/cam3.js` orbits freely about the vertical, tilts between 28 and 72 degrees, and never rolls. A reset button appears once the view has moved. Picking casts a ray against the ground and the bodies of towers, so it holds from any angle.
- Scenery between the camera and the field, a selected tower, or an aim point thins out.
- The graphics setting scales resolution, scenery, shadows, lamps, and particles, and steps down by itself when frames run long.

**Menu views.** `web/scout3.js` draws the Quick Play cards and the scout view with the same renderer in one shared context, and builds their land in a worker (`web/landwork3.js`). Cards show a still rendered ahead of time by `tools/models/mapstills.mjs`, then come alive at a low rate. In the scout view drag turns the land, and test towers are dragged onto plots to show their reach. `web/realm3.js` draws the overworld as a lit diorama over relief raised by `tools/art/realm.py`, with the stage buttons carried over their places. `web/mapview3.js` holds the cameras and picking of both.

## Pipeline

1. Roads, flight paths, and plots live in `tools/art/layouts/`, and `tools/art/gen_layout.py` compiles them to `layouts.blood`. They were first traced from paintings with `tools/art/trace_road.py`.
2. `web/heroes3.js` describes the country around each hero layout.
3. `tools/models/build.py` builds towers and creatures, and `tools/models/props.py` builds scenery.
4. `tools/models/stills.mjs` renders tower and creature icons from the 3D models, and `tools/art/pack.py` packs them with procedural effects into one atlas.
5. `tools/gen_roster.py` holds every stat, description, and wave. It writes `roster.blood` for the simulation and `web/roster.js` for the interface.
6. `battle.blood` simulates combat and reports hits, casts, and deaths as events. `wire3.blood` and `web/wire3.js` carry them to the browser.
7. `web/painted.js` draws the frame in WebGL2. `web/scene3.js` draws the land, `web/battle3.js` stages combat, `web/tower3.js` and `web/volley3.js` animate towers and their fire, `web/field3.js` draws route markers, weather, and treasure, `web/foes3.js` and `web/anim3.js` draw and animate creatures, `web/meteor3.js` stages Meteor, and `web/art3.js` holds sizes and colors. `web/ui3.js` builds the dock, specialization choices, wave preview, and compendium. `web/run3.js` builds the boon picks and the run interface.
8. `balance.blood` holds the commander that plays maps headlessly. `sweep.blood` measures win rates with `blood run --release main`.
9. `tools/campdefs.py` and the measured tuning in `tools/camptune.json` compile to `camp_defs.blood` and `web/campdefs.js`. `campaign.blood` runs campaign battles, `career.blood` simulates careers, `web/camp3.js` draws the menus, and `web/progress3.js` stores progress. `tools/art/menu.py` prepares the menu art.
10. `server/` verifies Google sign-ins and stores progress. `web/merge3.js` holds the merge rules for both sides, `web/sync3.js` syncs in the background, and `web/account3.js` draws the account dialog.
11. `web/game.js` runs the frame loop and input, `web/menu3.js` builds the remaining menus, `web/sound3.js` chooses sounds, and `web/audio3.js` plays them. `tools/audio/build_sfx.py` builds the sound effects and `tools/audio/import_music.py` installs music. `tools/art/brand.py` prepares the title art, logo, icons, and share image.
12. `tools/models/build.py` builds the 3D models. `web/splash3.js` shows the wave banner from art prepared by `tools/art/splash.py`. `web/book3.js` runs the compendium viewer, `web/show3.js` and `web/keepshow3.js` direct its showcases, and `web/diorama3.js` draws it on ground painted by `tools/art/diorama.py`.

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
