# UX guidelines

These rules apply to every screen and interaction in the game. Check new work against them.

## 1. The world is real 3D

- Towers, creatures, scenery, projectiles, debris and effects are 3D models with skeletal or physical animation.
- No flat sprites standing in for solid things, and no squash or stretch of a whole sprite to fake motion.
- Soft particles (glow, smoke, sparks) and marks laid on the ground are fine. Icons and health bars are interface and may stay flat.
- Menu scenes that show the world, such as the overworld, map previews and the compendium, are 3D too. Painted backdrops and illustrations may stay painted.
- Every shot has anticipation, release and follow-through, with sound cued to the animation. Presentation follows the simulation and never changes it.

## 2. Direct manipulation over confirmation

- Tap teaches, drag does. Drag a tower, Meteor or Rally out of its button onto the field. While dragging, show a live preview: range, radius, path, cost and the targets affected. Release to commit. Drag back to the button or off the field to cancel.
- A plain tap on such a button shows a short lesson and commits nothing.
- Mouse: click to pick up, hover to preview, click to commit. Dragging works too. Right click or Esc cancels.
- One tap commits an upgrade, a purchase or a choice. Show what it will change on hover, focus or press.
- No double-tap confirms. Prefer undo or a cheap cancel. A lossy action with no undo, such as selling or leaving a battle, takes a short press and hold.
- Confirmation dialogs are only for destructive, irreversible account actions.

## 3. Compact on mobile

- Popups, sheets and panels open small, with the essentials at a glance, and expand for detail.
- Keep touch targets near 40 px or larger. Check 390x844, 360x640 and 844x390.

## 4. Nothing covers important text

- Every popup, tooltip, toast and banner is placed by `web/float3.js` and `web/place3.js`, clear of reserved regions: resources, wave counter, controls, banners, dialogue and the tower a panel refers to.
- Register new controls as reserved and new popups as floats. Use `data-hint` in place of native `title` tooltips.
- When there is no room, a passing notice waits. It never overlaps.

## 5. Hide internals

- No seeds, debug ids, raw internal numbers or developer wording in the player interface, share text or accessible names.
- Developer tools live behind URL parameters (`?seed=`, `?test`) and show nothing on screen. Only `?debug` shows frame statistics.

## 6. Camera freedom with guardrails

- Every 3D view can be orbited and zoomed by touch, mouse and keyboard.
- The ground axis is locked: no roll, and pitch is clamped so the view never flips.
- A reset button returns to the default view. Picking must be exact from any angle.

## 7. Fewer, clearer modes

- Offer the fewest modes and buttons that do the job. Remove duplicates and controls nobody needs.
- Copy is short and plain. No em or en dashes.

## Always

- Respect reduced motion: tone down shake, flashes and camera moves.
- Stay within phone budgets. Lower detail for distant figures and effects, and cap particles by quality.
