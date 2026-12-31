# Building guide

You are the architect. This guide teaches the method and the steps; the user's description always
wins over it. Do not copy the examples: they show how steps work, not what to build.

## 1. Plan before writing
1. **Who uses it?** A player is 0.6 wide and 1.8 tall. A corridor: 2 to 3 wide. A room: from 5x5
   inside, 3 or 4 of air in height. A door: 1x2; a gate: 3x4. A big creature needs its own size
   plus 2 of free space.
2. **Silhouette first.** Two or three volumes of different heights read better than one box. Make
   the footprint irregular: an L, a tower on a corner, a porch.
3. **Floors.** Write down the y of each floor. Wall height 4 = floor, 3 of air, and the next
   floor above. Stairs need a hole in the floor above with 3 free blocks of headroom.
4. **Size** is the footprint plus what sticks out: roof overhang, steps, rubble, plants.

## 2. Coordinates
- x grows **east**, y **up**, z **south**. Both corners of a box are included: 0 to 10 is 11 wide.
- An odd width has a middle block, good for doors, ridges and round towers.
- `ground` is the layer that replaces the grass (usually 0): put the floor there, and the rooms
  from y 1. With a cellar, `ground` is higher and the rooms below are buried.
- What you do not paint keeps the world's terrain. `air` digs: use it for the rooms, and for
  cellars it is essential. `keep` cancels what was painted.

## 3. Palette
- Give one-character names to what you use in drawings, long names to the rest.
- Use 3 to 5 families: walls, frame, roof, details, plants. A mix gives life to a large wall:
  `{"stone_bricks": 6, "cracked_stone_bricks": 1, "andesite": 1}`. Keep strange blocks under a
  quarter, and near the same brightness, or it looks like noise.
- Write only the properties that matter: `oak_stairs[facing=east]` climbs toward the east,
  `ladder[facing=south]` hangs on the block north of it and looks south. The tool completes
  fences, panes, walls, corners of stairs, the upper half of doors and beds.

## 4. Steps
Painted in order, the last one wins. Give each an `id`, so that you can correct it later.

| type | for |
|---|---|
| `grid` | Anything: a drawing in text. `plane` floor (first row north, left west) or a side seen from OUTSIDE (first row at the top) |
| `box` | Rooms (`part: walls`, `inside: air`), floors, beams (`part: edges`) |
| `cylinder` | Round towers (`wall: 1`, `inside: air`), columns, cones with `top_radius` |
| `ellipsoid` | Domes (`half: top`), boulders, tree tops |
| `path` | Beams, roots, arches, branches, cracks (`block: air`, `on` the wall): a line through points. `flat` for roads |
| `spiral` | Stairs around a center. A slab is walked without jumping. `inner` leaves room for a pillar. `rise` is blocks per turn: at least 5 for headroom |
| `roof` | `gable` or `hip`, of stairs; `gable` material closes the ends |
| `replace` | Cracks and moss: `on` a material, `chance`, `patch` size |
| `scatter` | Grass, vines, carpets, rubble over free faces (`face` top, side, bottom) |
| `erode` | Ruin: eats the top, more `toward` one side |
| `paste` | Another saved structure: a lamp post, a window, a wing |

Any shape also takes `on` (paint only over these materials: windows only where there is wall),
`chance`, `repeat` (rows), `spin` (2 or 4 sides) and `mirror`.

## 5. What makes it look good
- **Depth.** A flat wall is the most common mistake. Put pillars one block out every 4 to 6
  blocks, windows one block in, a wider base, a cornice of stairs or slabs on top.
- **Frame and fill:** a darker or lighter material on corners, base and top.
- **Openings** with a border: sill of a slab, lintel, arch of stairs upside down.
- **Roofs** stick out one block and use another material.
- **Inside** too: every room needs a purpose, furniture, light, and a way in.
- **Ground:** steps, a path, plants, some loose blocks. Nothing ends in a perfect rectangle.

## 6. Ruins
Build it whole, and then ruin it, in this order: `erode` (the top falls `toward` one side),
holes with `box` or `ellipsoid` of `air`, `replace` cracks (loose or `patch` 3) and moss (large
`patch`, near the ground: limit with `start` and `end`), fallen blocks on the side that fell, and
at the end `scatter` for vines, grass and cobwebs. Cracks and moss over 30% stop looking real.

## 7. Contents
- `contents`: `loot` puts a loot table in a chest that you painted; `nbt` is data as in commands.
- `entities`: creatures, at the block of their feet. `{PersistenceRequired:1b}` keeps them there.
- `worldgen`: biomes (`minecraft:forest`, `#minecraft:is_forest`) and distances in chunks. A
  village is about 34 / 8.

## 8. Look and correct
After each build, look at the sheet and answer:
1. Outside: is the silhouette what was asked? Are the walls flat? Is anything floating?
2. Cut: do the floors match, is there headroom, can the player climb?
3. Plans: is each room used? Are the doors and the chests where you wanted?
4. Report: is each warning intended?

Correct with `patch_structure`, one problem at a time. To see inside, use `view_structure` with
`start` and `end`, or `floor` with `level`.

## 9. Examples

A round tower with a door, slab stairs around a pillar and a cone roof:

```json
{"name": "round_tower", "size": [13, 20, 13],
 "palette": {"wall": {"stone_bricks": 6, "andesite": 1}, "base": "cobblestone",
  "d": "spruce_door[facing=south]", "floor": "spruce_planks", "step": "spruce_slab",
  "pillar": "stripped_spruce_log", "roof": "deepslate_tiles", "pane": "glass_pane",
  "lamp": "lantern"},
 "steps": [
  {"id": "base", "type": "cylinder", "center": [6, 0, 6], "radius": 5, "height": 1, "block": "base"},
  {"id": "walls", "type": "cylinder", "center": [6, 1, 6], "radius": 5, "height": 12,
   "block": "wall", "wall": 1, "inside": "air"},
  {"id": "floors", "type": "cylinder", "center": [6, 6, 6], "radius": 4, "height": 1,
   "block": "floor", "repeat": {"count": 2, "offset": [0, 6, 0]}},
  {"id": "well", "type": "cylinder", "center": [6, 1, 6], "radius": 2, "height": 13, "block": "air"},
  {"id": "pillar", "type": "box", "start": [6, 1, 6], "end": [6, 12, 6], "block": "pillar"},
  {"id": "stairs", "type": "spiral", "center": [6, 6], "bottom": 1, "top": 12, "radius": 2,
   "inner": 0, "rise": 6, "block": "step"},
  {"id": "windows", "type": "box", "start": [6, 8, 1], "end": [6, 9, 1], "block": "pane",
   "on": ["wall"], "spin": {"count": 4}},
  {"id": "door", "type": "grid", "at": [6, 1, 11], "rows": ["d"]},
  {"id": "roof", "type": "cylinder", "center": [6, 13, 6], "radius": 6, "top_radius": 0,
   "height": 7, "block": "roof", "wall": 1, "inside": "air"},
  {"id": "lamp", "type": "grid", "at": [9, 7, 6], "rows": ["l"], "legend": {"l": "lamp"}}]}
```

A ruined wall with an arch, wild plants and a buried chest room:

```json
{"name": "ruined_wall", "size": [17, 12, 9], "ground": 4,
 "palette": {"s": {"stone_bricks": 5, "cracked_stone_bricks": 1}, "m": "mossy_stone_bricks",
  "i": "stone_brick_stairs[facing=west,half=top]", "j": "stone_brick_stairs[facing=east,half=top]",
  "grass": "grass", "vine": "vine", "c": "chest[facing=south]", "h": "ladder[facing=south]"},
 "steps": [
  {"id": "cellar", "type": "box", "start": [5, 0, 2], "end": [11, 4, 6], "block": "s",
   "part": "shell", "inside": "air"},
  {"id": "wall", "type": "grid", "plane": "south", "at": [1, 5, 4], "rows": [
   "s.s.s.s.s.s.s.s", "sssssssssssssss", "sssssssssssssss", "ssssssi.jssssss",
   "ssssss...ssssss", "ssssss...ssssss"]},
  {"id": "pillars", "type": "box", "start": [1, 5, 3], "end": [1, 8, 5], "block": "s",
   "repeat": {"count": 4, "offset": [4, 0, 0]}, "on": ["keep"]},
  {"id": "ruin", "type": "erode", "depth": 4, "rough": 4, "toward": "east", "start": [0, 5, 0]},
  {"id": "way_down", "type": "grid", "at": [10, 1, 3], "depth": 4, "rows": ["h"]},
  {"id": "chest", "type": "grid", "at": [6, 1, 3], "rows": ["c"]},
  {"id": "moss", "type": "replace", "on": ["s"], "block": "m", "chance": 0.25, "patch": 4},
  {"id": "vines", "type": "scatter", "block": "vine", "on": ["s", "m"], "face": "side",
   "chance": 0.12, "length": [1, 3], "start": [0, 5, 0]}],
 "contents": [{"at": [6, 1, 3], "loot": "minecraft:chests/simple_dungeon"}],
 "worldgen": {"biomes": ["#minecraft:is_forest"], "spacing": 28, "separation": 9}}
```
