# Adding Sprites to Your Farmgame

The code is now set up to load and display sprite graphics. Follow these steps to add your own graphics:

## 1. Download Free Sprites

**Recommended Resources:**
- **itch.io** - https://itch.io/game-assets/sprite-sheet (search "farming" or "stardew valley")
- **OpenGameArt.org** - https://opengameart.org/ (look for farming tilesets)
- **LPC Assets** - https://lpc.spritesheet.xyz/ (customizable character sprites)
- **Craftpix** - https://craftpix.net/ (lots of free farming packs)

**What to Download:**
1. **Tileset spritesheet** - Contains all ground tiles (grass, dirt, water, stone, etc.)
   - Look for 32x32 pixel tiles
   - Should be in PNG format with transparency

2. **Player character sprite** - 32x32 pixel character image
   - Can be a single frame or animated spritesheet

## 2. File Placement

Place your downloaded sprite files in these directories:

```
Farmgame/
├── assets/
│   └── sprites/
│       ├── player.png              # Player character (32x32)
│       ├── tileset.png             # All ground tiles spritesheet
│       └── [other sprite files]
```

## 3. Using Player Sprites

The code already looks for a player sprite at `assets/sprites/player.png`:

1. Download a 32x32 player character PNG
2. Save it as `assets/sprites/player.png`
3. Run the game - it will automatically load and display it

**If you have an animated spritesheet:**
- You can modify `player.py` to add animation support
- Extract individual frames from the spritesheet

## 4. Using Tileset Sprites (Advanced)

For displaying tile graphics instead of solid colors:

1. Download a tileset spritesheet (32x32 tiles)
2. Save it as `assets/sprites/tileset.png`
3. Add tileset support to `map.py` (requires parsing tileset grid)

**Quick Tileset Integration:**
```python
# In map.py SpriteManager class, add:
self.tileset = pygame.image.load("assets/sprites/tileset.png")

# For each tile type, define which tile index from the spritesheet:
TILE_INDICES = {
    TILE_GRASS: (0, 0),   # Row 0, Col 0 in spritesheet
    TILE_DIRT: (0, 1),    # Row 0, Col 1
    TILE_WATER: (1, 0),   # Row 1, Col 0
    etc...
}
```

## 5. Example Sprite Packs (Free)

**Good Starting Points:**
- "Farming Tilesets" by LimeZu (itch.io)
- "LPC Farming Tilesets" by Zabin (OpenGameArt)
- "Top-down Character" (any 32x32 character works)

**Quick Search:**
- itch.io: Search "32x32 farming" or "stardew valley"
- Filter: Free, PNG format, Tilesets category

## 6. Current Code Status

✅ Game automatically loads player sprite from `assets/sprites/player.png`
✅ Fallback to colored squares if sprite not found
✅ Sprite manager class ready for tileset expansion
⏳ Animated sprite support (optional future enhancement)

## Next Steps

1. Download a 32x32 player character sprite
2. Save it as `assets/sprites/player.png`
3. Run the game to see it in action!

## Troubleshooting

**"Loaded player sprite" doesn't appear in console?**
- Check file path: `assets/sprites/player.png` (case-sensitive on Linux)
- Ensure it's a valid PNG image
- Verify dimensions (32x32 works best)

**Sprite looks stretched or wrong size?**
- Player sprites are scaled to 32x32 pixels
- Ensure your image is square
- Transparent PNG background recommended

**Want to use different sized sprites?**
- Modify `TILE_SIZE` in `config.py`
- Default is 32x32 pixels
