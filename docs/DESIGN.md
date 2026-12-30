# TD design

## What the reference games get right

Kingdom Rush keeps the board readable by putting build choices on the spot you tapped, using chunky circular controls, and never asking the player to hunt through a crowded toolbar. Bloons TD 6 stays readable in chaos because every threat has a distinct silhouette, color, and size, and every tower tier changes the model you see on the map. Defense Grid makes the lane itself the interface: the path, the range ring, and the leak point are visible without opening a panel. Element TD rewards reading the board at a glance rather than reading numbers.

TD follows those rules. The lane is terrain, not a painted stripe. Towers change shape as they upgrade. Enemies are different creatures, not recolors. The HUD sits on the edges so the island can fill a phone screen.

## Art direction

Target: the incoming key art. A stylized low-poly meadow island floating in warm golden-hour light, with a dirt road, chunky wooden and stone towers, and readable creatures.

- Meadow: oak and round trees, warm grass tiles, dirt path.
- Desert: palms and cacti, sand-tinted Kenney tiles.
- Snow: pines and ice, Kenney snow tiles.

Models come from Kenney Tower Defense Kit and Nature Kit, plus Quaternius animated creatures. They are lit and placed as one island diorama, not shown as an unedited asset dump. No SVG.

Palette:

- Grass `#6faf45`, path `#c4a574`, water `#3d8fbf`
- Stone `#8d8680`, wood `#8a5a32`, gold `#d4ae55`
- UI ink `#f4ead2` on parchment `#e6d3a4`
- Danger `#c4453c`, heal `#3dcc8a`

Golden-hour light: warm key from the west, cool fill, soft shadows. Water is a moving translucent plane under the island rim.

## Camera

Perspective camera, default pitch about 52 degrees, yaw free. The island is framed to fill the view.

- One finger or left drag: pan with inertia
- Pinch or wheel: zoom, clamped
- Two-finger twist or right drag: yaw
- Two-finger vertical drag: tilt, clamped
- Double tap: zoom toward the tap
- Long press: info sheet
- Keyboard: WASD pan, Q/E rotate, +/- zoom

Occlusion: trees and tall props between the camera and any enemy, or the path, fade out. Enemies also draw a silhouette when something covers them.

## Roster

Towers, with silhouettes that read from the default camera:

| Tower | Silhouette | Role |
| --- | --- | --- |
| Bolt | Round stone keep, ballista on top | Fast single target |
| Mortar | Square tower, cannon | Splash |
| Frost | Crystal spire | Slow |
| Lance | Tall tower, long ballista | Sniper |
| Banner | Timber post and cloth | Buff |

Each tier adds a roof, crystal, or weapon so the upgrade is visible on the board.

Enemies:

| Enemy | Creature | Read |
| --- | --- | --- |
| Runner | Green demon | Small, fast walk |
| Brute | Yeti | Tall, slow |
| Wisp | Bat | Flying, ignores the road |
| Splitter | Mushroom | Splits on death |
| Mender | Ghost | Heals nearby |
| Boss | Dragon | Large, wave 5/10/15/20 |

## UI kit

Painted raster only. The incoming kit supplies wood and stone buttons, a parchment 9-slice panel, and icons for coin, heart, wave, pause, speed, sound, compendium, upgrade, and sell. The TD logo is chroma-keyed from the magenta sheet.

Phone layout: the WebGL board is the full screen. Gold, lives, and wave sit in a compact top overlay that can collapse. Build choices open as a bottom sheet. Desktop keeps the same painted controls along the bottom edge.

Compendium: towers and monsters unlock when first built or encountered. Each entry shows a rendered portrait, stats, and a short lore line.
