# Credits and licenses

## Art

| Asset | Files | Source | License |
| --- | --- | --- | --- |
| Rigged 3D towers | `web/assets/v3/towers/` | Built procedurally in Blender with `tools/models/towers/` | Original to this project |
| 3D scenery | `web/assets/v3/props/` | Built procedurally in Blender with `tools/models/scenery/` | Original to this project |
| Map previews | `web/assets/v3/previews/` | Rendered from the 3D maps with `tools/models/mapstills.mjs` | Original to this project |
| Rigged 3D monsters, soldiers, and diorama scenery | `web/assets/v3/foes/` | Built procedurally in Blender with `tools/models/` | Original to this project |
| Tower and monster icons | `web/assets/v3/icons/`, tower and creature stills in `web/assets/v3/atlas.webp` | Rendered from the 3D models with `tools/models/stills.mjs` | Original to this project |
| Diorama ground | `web/assets/v3/dio/ground-*`, `side-*` | Composed from the map kit with `tools/art/diorama.py` | Original to this project |
| Diorama backdrops, wave banners, viewer icons | `web/assets/v3/dio/back-*`, `web/ui/v3/splash/`, `web/ui/v3/view/` | Generated for this project with AI image generation | Original to this project |
| Status marks and painted effect sprites | `p-*` and painted `fx-*` in `web/assets/v3/atlas.webp` | Generated for this project with AI image generation, cut out with `tools/art/cutout.py` | Original to this project |
| Terrain swatches | `web/assets/v3/kit/terrain.webp`, `winter.webp` | Generated for this project with AI image generation, made tileable with `tools/art/kit.py` | Original to this project |
| Road and river strips | `web/assets/v3/kit/strips.webp` | Procedural, `tools/art/kit.py` | Original to this project |
| Overworld, mode cards, Armory, reveal, Legendary, and account paintings | `web/assets/v3/realm/*.webp` | Generated for this project with AI image generation, prepared with `tools/art/menu.py` | Original to this project |
| 3D overworld ground and relief | `web/assets/v3/realm/land.webp`, `cliffs.webp`, `relief.bin` | Composed from the overworld painting and the terrain swatches with `tools/art/realm.py` | Original to this project |
| Stage previews | `web/assets/v3/realm/stages/` | Rendered from each stage's 3D battlefield with `tools/models/mapstills.mjs` | Original to this project |
| HUD frames, icons, boon cards, relic and weather icons, campaign nodes, buttons, and perk icons | `web/ui/v3/`, `web/ui/v3/camp/` | Generated for this project with AI image generation | Original to this project |
| Title paintings, crest, app icons, share image | `web/assets/v3/title*.webp`, `web/ui/v3/logo.webp`, `web/icons/`, `web/favicon.ico`, `web/assets/share.jpg` | Generated for this project with AI image generation, prepared with `tools/art/brand.py` | Original to this project |
| Install screenshots | `web/assets/shot-*.jpg` | Captures of the game | Original to this project |
| Achievement medals and seals | Drawn at run time | Procedural, `web/deedseal3.js` | Original to this project |
| Simple effect sprites | Remaining `fx-*` in `web/assets/v3/atlas.webp` | Procedural, `tools/art/pack.py` | Original to this project |

## Fonts

| Font | Files | Author | License |
| --- | --- | --- | --- |
| [Grenze](https://github.com/Omnibus-Type/Grenze) | `web/fonts/grenze.woff2` | Omnibus-Type | SIL OFL 1.1, `web/fonts/OFL-grenze.txt` |

## Audio

| Asset | Files | Source | License |
| --- | --- | --- | --- |
| Music: nine loops and three stingers | `web/assets/audio/music/` | Generated for this project with ACE Music V1 Flash | Original to this project |
| Sound effects and ambience | `web/assets/audio/fx/` | Layered from the CC0 recordings below with `tools/audio/build_sfx.py` | CC0 1.0 and original synthesis |

### Sound effect sources

Every recording used is dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The exact files are listed in `tools/audio/sfx_sources.json`.

| Used for | Source | Author | License |
| --- | --- | --- | --- |
| Horns, brass, harp, strings, timpani, war drums, gong, chimes | [VSCO 2 Community Edition](https://github.com/sgossner/VSCO-2-CE) | Versilian Studios | CC0 1.0 |
| Chimes, bells, glockenspiel, plucked strings, drums, ratchets, wood clicks | [Versilian Community Sample Library (VCSL)](https://github.com/sgossner/VCSL) | Versilian Studios | CC0 1.0 |
| Impacts and body falls | [Impact Sounds](https://github.com/lavenderdotpet/CC0-Public-Domain-Sounds/tree/master/kenney_impactsounds) | Kenney | CC0 1.0 |
| Swings and whooshes | [Micro Pack - Organic Wooshes](https://github.com/lavenderdotpet/CC0-Public-Domain-Sounds/tree/master/Micro%20Pack%20-%20Organic%20Wooshes) | Ben Burnes (Abstraction) | CC0 1.0 |
| Page turns | [Books, Paper, Writing](https://github.com/lavenderdotpet/CC0-Public-Domain-Sounds/tree/master/bb%20-%20Books%2C%20Paper%2C%20Writing%20%28Jan%202021%29) | Ben Burnes (Abstraction) | CC0 1.0 |
| Coins, dice and a cork pop | [Fantasy Accessory SFX Library](https://opengameart.org/content/fantasy-accessory-sfx-library) | Vehicle | CC0 1.0 |
| Chainmail, cloth, metal ring, giant groan | [RPG Sound Pack](https://opengameart.org/content/rpg-sound-pack) | artisticdude | CC0 1.0 |
| Cannon and explosion cracks | [25 CC0 bang / firework SFX](https://opengameart.org/content/25-cc0-bang-firework-sfx) | rubberduck | CC0 1.0 |
| Falling armor, rubble, impacts | [75 CC0 breaking / falling / hit sfx](https://opengameart.org/content/75-cc0-breaking-falling-hit-sfx) | rubberduck | CC0 1.0 |
| Cards and dice | [54 Casino sound effects (cards, dice, chips)](https://opengameart.org/content/54-casino-sound-effects-cards-dice-chips) | Kenney | CC0 1.0 |
| Monster groans and cries | [80 CC0 creture SFX #2](https://opengameart.org/content/80-cc0-creture-sfx-2) | rubberduck | CC0 1.0 |
| Goblin and orc cries, spitting | [80 CC0 creature SFX](https://opengameart.org/content/80-cc0-creature-sfx) | rubberduck | CC0 1.0 |
| Frost spell texture | [Freeze Spell](https://opengameart.org/content/freeze-spell-0) | artisticdude | CC0 1.0 |
| Fire bursts and dragon breath | [Fire Staff Sound Effects](https://opengameart.org/content/fire-staff-sound-effects) | LEGIT Audio | CC0 1.0 |
| Ghostly breath | [Ghost breath](https://opengameart.org/content/ghost-breath) | qubodup | CC0 1.0 |
| Goblin yelp | [Goblins Sound Pack](https://opengameart.org/content/goblins-sound-pack) | artisticdude | CC0 1.0 |
| Ice shattering | [Ice breaking/shattering](https://opengameart.org/content/ice-breakingshattering) | IgnasD | CC0 1.0 |
| Books, leather, latch | [50 RPG sound effects](https://opengameart.org/content/50-rpg-sound-effects) | Kenney | CC0 1.0 |
| Wood knocks, slams and metal hits | [100 CC0 metal and wood SFX](https://opengameart.org/content/100-cc0-metal-and-wood-sfx) | rubberduck | CC0 1.0 |
| Rain ambience | [Rain (loopable)](https://opengameart.org/content/rain-loopable) | Ylmir | CC0 1.0 |
| Page turn, chains, coins, stones | [80 CC0 RPG SFX](https://opengameart.org/content/80-cc0-rpg-sfx) | rubberduck | CC0 1.0 |
| Small stones | [100 CC0 SFX #2](https://opengameart.org/content/100-cc0-sfx-2) | rubberduck | CC0 1.0 |
| Sword clashes | [20 Sword Sound Effects (Attacks and Clashes)](https://opengameart.org/content/20-sword-sound-effects-attacks-and-clashes) | StarNinjas | CC0 1.0 |
| Hammer on metal, blade chop, electric discharge | [Fantasy Sound Effects (Tinysized SFX)](https://opengameart.org/content/fantasy-sound-effects-tinysized-sfx) | Vehicle | CC0 1.0 |
| Sloshing, bubbling and slime | [40 CC0 water / splash / slime SFX](https://opengameart.org/content/40-cc0-water-splash-slime-sfx) | rubberduck | CC0 1.0 |
| Sword clashes, boots and leather | [Fantasy Weapons and Apparel SFX Library](https://opengameart.org/content/fantasy-weapons-and-apparel-sfx-library) | Vehicle | CC0 1.0 |
| meteor_debris | Freesound: [Rock Tumble 2](https://freesound.org/people/_stubb/sounds/389618/) | _stubb | CC0 1.0 |
| amb_ridge, forge, slayer, specialize, upgrade | Freesound: [Anvil Strikes_5](https://freesound.org/people/alan3809/sounds/103071/) | alan3809 | CC0 1.0 |
| ballista, ballista_heavy, bow, bow_heavy, crossbow, muster and 4 more | Freesound: [Bow Release (Bow and Arrow)](https://freesound.org/people/Ali_6868/sounds/384915/), [Bow Release (Bow and Arrow) 2](https://freesound.org/people/Ali_6868/sounds/384916/), [Bow Release (Bow and Arrow) 3](https://freesound.org/people/Ali_6868/sounds/384918/), [Bow Release (Bow and Arrow) 4](https://freesound.org/people/Ali_6868/sounds/384917/), [Crossbow Fire 1](https://freesound.org/people/Ali_6868/sounds/384906/), [Crossbow Fire 2](https://freesound.org/people/Ali_6868/sounds/384905/), [Knight Left Footstep on Gravel 1 (With Chainmail)](https://freesound.org/people/Ali_6868/sounds/384883/), [Knight Left Footstep on Gravel 2 (With Chainmail)](https://freesound.org/people/Ali_6868/sounds/384881/), [Knight Right Footstep on Gravel 1 (With Chainmail)](https://freesound.org/people/Ali_6868/sounds/384887/), [Knight Right Footstep on Gravel 2 (With Chainmail)](https://freesound.org/people/Ali_6868/sounds/384886/) | Ali_6868 | CC0 1.0 |
| door | Freesound: [door open + creak - outside to inside](https://freesound.org/people/Anthousai/sounds/398749/) | Anthousai | CC0 1.0 |
| die_warg | Freesound: [Dog Whimper 2](https://freesound.org/people/aunrea/sounds/495661/) | aunrea | CC0 1.0 |
| frost_hit | Freesound: [Break something (ice/glass/...)](https://freesound.org/people/Aurelon/sounds/422633/) | Aurelon | CC0 1.0 |
| amb_vale | Freesound: [sfx_amb_forest_spring_afternoon-02](https://freesound.org/people/bajko/sounds/385279/) | bajko | CC0 1.0 |
| boss, die_bat, die_dragon, rage, roar | Freesound: [Cartoon - Bat / Mouse Squeak](https://freesound.org/people/Breviceps/sounds/445958/), [Dragon: Several roars, growls and snarls](https://freesound.org/people/Breviceps/sounds/479380/) | Breviceps | CC0 1.0 |
| chest_open, loot | Freesound: [Coin Spill](https://freesound.org/people/clairinski/sounds/184372/) | clairinski | CC0 1.0 |
| die_dragon, rage, roar | Freesound: [Monster roar](https://freesound.org/people/colorsCrimsonTears/sounds/537883/) | colorsCrimsonTears | CC0 1.0 |
| aim, amb_ridge, ballista, ballista_heavy, boulder, bow and 34 more | Freesound: [G12-35a-Eagle Cries](https://freesound.org/people/craigsmith/sounds/437968/), [R01-04-Catapult Launch](https://freesound.org/people/craigsmith/sounds/479922/), [R09-52-Huge Explosion with Long Decay](https://freesound.org/people/craigsmith/sounds/483280/), [R09-61-Steady Flames](https://freesound.org/people/craigsmith/sounds/483307/), [R09-67-Small Crackling Fire](https://freesound.org/people/craigsmith/sounds/483311/), [R16-01-Structure Falling](https://freesound.org/people/craigsmith/sounds/487128/), [R18-39-Wood Chair or Cart Rattles](https://freesound.org/people/craigsmith/sounds/482766/), [R26-31-Large Sword Whooshes](https://freesound.org/people/craigsmith/sounds/481954/), [R27-15-String Twang - Wood Crash](https://freesound.org/people/craigsmith/sounds/487132/), [R27-34-Fuse Burning](https://freesound.org/people/craigsmith/sounds/483320/), [R28-02-Large Fire Burning](https://freesound.org/people/craigsmith/sounds/483321/), [R28-07-Big Blasts of Air](https://freesound.org/people/craigsmith/sounds/479298/), [R29-04-Crashing Collapse of Wood Building](https://freesound.org/people/craigsmith/sounds/487142/), [S10-20 Heavy stone falling onto stone](https://freesound.org/people/craigsmith/sounds/675741/), [S16-23 Violent explosion and debris; 2 takes](https://freesound.org/people/craigsmith/sounds/674910/), [S17-07 Single heavy explosions 1](https://freesound.org/people/craigsmith/sounds/674907/), [S17-08 Single heavy explosions 2](https://freesound.org/people/craigsmith/sounds/674908/), [S20-06 Big cannon with reverb](https://freesound.org/people/craigsmith/sounds/675608/), [S21-02 Cannon shot](https://freesound.org/people/craigsmith/sounds/675612/), [S24-18 Landslide](https://freesound.org/people/craigsmith/sounds/675736/), [S27-05 Five arrows whoosh by](https://freesound.org/people/craigsmith/sounds/675821/), [S27-16 Large alligator growls; dinosaur or monster](https://freesound.org/people/craigsmith/sounds/675512/), [S29-24 Creak and roll of old sailing boat; closer; wood stressing](https://freesound.org/people/craigsmith/sounds/675785/), [S31-02 Dragon spits flame](https://freesound.org/people/craigsmith/sounds/675520/), [S32-20 Half-grown monster screaming](https://freesound.org/people/craigsmith/sounds/675500/), [S34-15 Two dragons scream](https://freesound.org/people/craigsmith/sounds/675521/), [S35-06 Battering ram bangs against heavy door](https://freesound.org/people/craigsmith/sounds/675969/) | craigsmith | CC0 1.0 |
| die_bones, rise | Freesound: [Skeleton bones (game)](https://freesound.org/people/cribbler/sounds/381859/) | cribbler | CC0 1.0 |
| plague | Freesound: [Breaking a glass bottle](https://freesound.org/people/dasebr/sounds/212698/) | dasebr | CC0 1.0 |
| boulder, smash | Freesound: [Stone crash](https://freesound.org/people/discofield/sounds/711657/) | discofield | CC0 1.0 |
| die_ram | Freesound: [A Tree Falling Down](https://freesound.org/people/ecfike/sounds/139952/) | ecfike | CC0 1.0 |
| inhale, meteor_cancel | Freesound: [Deep Inhale & Exhale 1](https://freesound.org/people/EverydayEldritch/sounds/615047/) | EverydayEldritch | CC0 1.0 |
| meteor_debris | Freesound: [Tumbling Rocks](https://freesound.org/people/Fission9/sounds/488660/) | Fission9 | CC0 1.0 |
| coins, cue_coins, loot | Freesound: [Multiple Coins Dropping](https://freesound.org/people/Flem0527/sounds/629985/) | Flem0527 | CC0 1.0 |
| caravan | Freesound: [old horse drawn carriage drives past](https://freesound.org/people/Garuda1982/sounds/631829/) | Garuda1982 | CC0 1.0 |
| die_ram, loot, ram, smash | Freesound: [snd_box_smash](https://freesound.org/people/gristi/sounds/562189/) | gristi | CC0 1.0 |
| inhale | Freesound: [Inhale](https://freesound.org/people/guitargeorge-2/sounds/608216/) | guitargeorge-2 | CC0 1.0 |
| amb_ridge, amb_vale | Freesound: [Wind during snow storm #2](https://freesound.org/people/guyburns/sounds/473816/) | guyburns | CC0 1.0 |
| die_goblin | Freesound: [hit_goblin](https://freesound.org/people/HydraSound/sounds/736274/) | HydraSound | CC0 1.0 |
| amb_rain, freeze | Freesound: [Freezing HZA](https://freesound.org/people/hz37/sounds/396447/), [Steady rain in Zeist](https://freesound.org/people/hz37/sounds/393728/) | hz37 | CC0 1.0 |
| banner | Freesound: [Fabric Flapping](https://freesound.org/people/IENBA/sounds/701647/) | IENBA | CC0 1.0 |
| frost_hit, interrupt | Freesound: [ICEBrk_Break04_InMotionAudio_FREESampleSunday](https://freesound.org/people/InMotionAudio/sounds/719973/) | InMotionAudio | CC0 1.0 |
| amb_vale | Freesound: [Stream River Water Up Close](https://freesound.org/people/jackthemurray/sounds/433589/) | jackthemurray | CC0 1.0 |
| arrow_hit, ballista, ballista_heavy, block, bow, bow_heavy and 5 more | Freesound: [ARROW_TARGET_IMPACT_SINGLE_ARCHERY_07](https://freesound.org/people/JoeDinesSound/sounds/534950/), [ARROW_WOOD_IMPACT_SINGLE_ARCHERY_01](https://freesound.org/people/JoeDinesSound/sounds/534956/), [SHOOTING_ARROW_SINGLE_ARCHERY_FOLEY_01](https://freesound.org/people/JoeDinesSound/sounds/534955/), [SHOOTING_ARROW_SINGLE_ARCHERY_FOLEY_02](https://freesound.org/people/JoeDinesSound/sounds/534951/), [SHOOTING_ARROW_SINGLE_ARCHERY_FOLEY_03](https://freesound.org/people/JoeDinesSound/sounds/534953/) | JoeDinesSound | CC0 1.0 |
| cue_cheer | Freesound: [Middle Ages War Cry 2](https://freesound.org/people/joelcarrsound/sounds/521832/) | joelcarrsound | CC0 1.0 |
| amb_mere, bolt_hit, cleave, execute, freeze | Freesound: [air tone cold constant light wind +distant winter village sounds Quaqtaq, Nunavik1](https://freesound.org/people/kyles/sounds/450141/), [axe chop into wood little debris](https://freesound.org/people/kyles/sounds/452554/), [ice grinding cracking freezing designed](https://freesound.org/people/kyles/sounds/452645/), [wind medium gusty cold winter wind swirly blustery](https://freesound.org/people/kyles/sounds/454365/) | kyles | CC0 1.0 |
| block, bolt_hit, catapult, cleave | Freesound: [Wood - Chopping 1](https://freesound.org/people/ldezem/sounds/386223/), [Wood - Chopping 1 snappy](https://freesound.org/people/ldezem/sounds/386224/), [Wood - Wood on wood 1 stereo](https://freesound.org/people/ldezem/sounds/386228/) | ldezem | CC0 1.0 |
| coin, coins | Freesound: [Money Pickup 2](https://freesound.org/people/LeMudCrab/sounds/163452/) | LeMudCrab | CC0 1.0 |
| die_dragon, die_goblin, die_knight, die_orc, die_troll, fallen | Freesound: [BODY FALL - V HVY - DIRT](https://freesound.org/people/leonelmail/sounds/504626/) | leonelmail | CC0 1.0 |
| cue_charge_storm, thunder | Freesound: [Closeup Thunder Strike 01](https://freesound.org/people/loganzsound/sounds/840628/) | loganzsound | CC0 1.0 |
| clank, sword | Freesound: [01ARMOR01](https://freesound.org/people/lostchocolatelab/sounds/1416/), [01ARMOR02](https://freesound.org/people/lostchocolatelab/sounds/1417/), [01ARMOR05](https://freesound.org/people/lostchocolatelab/sounds/1420/), [02ARMOR01](https://freesound.org/people/lostchocolatelab/sounds/1422/), [02ARMOR02](https://freesound.org/people/lostchocolatelab/sounds/1423/), [02ARMOR04](https://freesound.org/people/lostchocolatelab/sounds/1425/), [03ARMOR01](https://freesound.org/people/lostchocolatelab/sounds/1426/) | lostchocolatelab | CC0 1.0 |
| boulder, die_troll, smash | Freesound: [Concrete SMASH](https://freesound.org/people/magnuswaker/sounds/522098/), [Concrete SMASH 2](https://freesound.org/people/magnuswaker/sounds/522099/) | magnuswaker | CC0 1.0 |
| shatter | Freesound: [glass break 2](https://freesound.org/people/mccormick_iain/sounds/371093/) | mccormick_iain | CC0 1.0 |
| clank | Freesound: [Anvil Hit 1](https://freesound.org/people/michorvath/sounds/270589/), [Anvil Hit 2](https://freesound.org/people/michorvath/sounds/270588/) | michorvath | CC0 1.0 |
| die_dragon, meteor, meteor_burst | Freesound: [BOOMING PUNCHY EXPLOSION - close, big SCHOEPS MK41](https://freesound.org/people/misosound/sounds/251759/) | misosound | CC0 1.0 |
| amb_mere | Freesound: [Ice organic crack creak - Frozen vegetable](https://freesound.org/people/Nakhas/sounds/522884/) | Nakhas | CC0 1.0 |
| cue_draw | Freesound: [Stretch - Medium](https://freesound.org/people/NearTheAtmoshphere/sounds/676987/), [Stretch - Short](https://freesound.org/people/NearTheAtmoshphere/sounds/676988/) | NearTheAtmoshphere | CC0 1.0 |
| cue_crank | Freesound: [ratchet](https://freesound.org/people/Nomadyag/sounds/193058/) | Nomadyag | CC0 1.0 |
| die_bat, die_wyvern | Freesound: [Screech](https://freesound.org/people/Phorgador/sounds/788212/) | Phorgador | CC0 1.0 |
| amb_vale | Freesound: [Meadow](https://freesound.org/people/PuzzleAudio/sounds/440807/) | PuzzleAudio | CC0 1.0 |
| die_warg | Freesound: [Malinois Dog Whining](https://freesound.org/people/qubodup/sounds/752093/) | qubodup | CC0 1.0 |
| cue_vent | Freesound: [release_air_pffft](https://freesound.org/people/reg7783/sounds/131302/) | reg7783 | CC0 1.0 |
| chest_open, cleared, coins, cue_coins, loot, sell | Freesound: [Coin Drop](https://freesound.org/people/Rickmk2/sounds/162195/) | Rickmk2 | CC0 1.0 |
| rage, roar | Freesound: [Lion lament](https://freesound.org/people/roman_cgr/sounds/223978/) | roman_cgr | CC0 1.0 |
| amb_gale, die_knight, fallen, march, muster | Freesound: [Dropping sheet metal](https://freesound.org/people/SamsterBirdies/sounds/587442/), [Heavy gusts of wind](https://freesound.org/people/SamsterBirdies/sounds/565140/), [Sword draw unsheathe](https://freesound.org/people/SamsterBirdies/sounds/581594/) | SamsterBirdies | CC0 1.0 |
| ballista_heavy, bow, bow_heavy, repeater, volley | Freesound: [Longbow Release 1](https://freesound.org/people/saturdaysoundguy/sounds/394178/), [Longbow Release 2](https://freesound.org/people/saturdaysoundguy/sounds/394179/) | saturdaysoundguy | CC0 1.0 |
| cue_cheer, meteor_aim, ward | Freesound: [CRWDCheer Short Affirmative Cheer](https://freesound.org/people/ShangusBurger/sounds/764274/), [CRWDSing Ahh Vowel Sung Near F 02](https://freesound.org/people/ShangusBurger/sounds/764330/) | ShangusBurger | CC0 1.0 |
| catapult, chest_open, cue_draw | Freesound: [door creak 1](https://freesound.org/people/soundofsong/sounds/647646/) | soundofsong | CC0 1.0 |
| chest_open, die_bones, interrupt, map, plague, rise and 1 more | Freesound: [Acid Bubbling](https://freesound.org/people/spookymodem/sounds/202094/), [Bottle Shattering](https://freesound.org/people/spookymodem/sounds/202093/), [Chest Opening](https://freesound.org/people/spookymodem/sounds/202092/), [Falling Bones](https://freesound.org/people/spookymodem/sounds/202091/), [Rattling Bones](https://freesound.org/people/spookymodem/sounds/202102/), [Unrolling Scroll](https://freesound.org/people/spookymodem/sounds/202107/) | spookymodem | CC0 1.0 |
| cue_fuse, forge, venom_hit | Freesound: [Match Sizzle 01](https://freesound.org/people/squareal/sounds/237402/), [Match Sizzle 02](https://freesound.org/people/squareal/sounds/237407/) | squareal | CC0 1.0 |
| amb_gale, amb_mere | Freesound: [wind_howl2_stereo](https://freesound.org/people/swiftoid/sounds/117611/) | swiftoid | CC0 1.0 |
| amb_gale, amb_ridge, meteor_aim | Freesound: [Nor_Easter_2022](https://freesound.org/people/sysdub/sounds/628850/) | sysdub | CC0 1.0 |
| freeze | Freesound: [Ice cracking](https://freesound.org/people/timbreknight/sounds/342546/) | timbreknight | CC0 1.0 |
| raise | Freesound: [eerie whispers](https://freesound.org/people/tony2metal/sounds/339827/) | tony2metal | CC0 1.0 |
| die_warg | Freesound: [Dog's Yelping 6](https://freesound.org/people/unfa/sounds/160477/) | unfa | CC0 1.0 |
| cue_charge_storm, thunder | Freesound: [Thunder (Krakow, Poland, 20.05.2013)](https://freesound.org/people/vonz/sounds/188767/) | vonz | CC0 1.0 |
| cleave | Freesound: [Wood Chop 9](https://freesound.org/people/wavecal22/sounds/537434/) | wavecal22 | CC0 1.0 |
| cue_vent | Freesound: [Steam/hiss](https://freesound.org/people/wubitog/sounds/234782/) | wubitog | CC0 1.0 |
| quake | Freesound: [Fall debris (crash)](https://freesound.org/people/xkeril/sounds/703248/) | xkeril | CC0 1.0 |
| Sub thumps, whooshes, shimmer and other sweetening | Synthesized by `tools/audio/build_sfx.py` | This project | Original to this project |
