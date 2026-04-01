# Farmgame

A Stardew Valley-inspired 2D farming game built with Python and Pygame.

## Project Structure

```
Farmgame/
├── assets/              # Game assets (sprites, sounds, maps)
│   ├── sprites/         # Player and object sprites
│   ├── sounds/          # Music and sound effects
│   └── maps/            # Tile map data
├── src/                 # Source code
│   ├── main.py          # Main game loop
│   ├── player.py        # Player class
│   ├── map.py           # Map and tile management
│   ├── game.py          # Game state management
│   └── config.py        # Game configuration
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

## Installation

1. Install Python 3.8 or higher
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Running the Game

```bash
python src/main.py
```

## Windows Build (Portfolio Release)

Create a distributable Windows build with:

```powershell
./build_windows.ps1
```

The packaged app will be at:

```text
dist/Farmgame/Farmgame.exe
```

Share the full `dist/Farmgame` folder (zip it before uploading).

## Controls (To Be Implemented)

- **Arrow Keys/WASD**: Move player
- **E**: Interact with objects
- **Space**: Confirm actions
- **ESC**: Open menu

## Features

### Current
- Basic game window and main loop
- Player character sprite
- Map/tile system
- Camera following player

### Planned
- Player movement and animation
- Farming mechanics (planting, watering, harvesting)
- NPC interactions
- Seasonal changes
- Quest system
- Save/load functionality

## Development Notes

- Game resolution: 1280x720
- Tile size: 32x32 pixels
- Target: 60 FPS
