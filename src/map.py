import pygame
import os
from config import *
import random

class SpriteManager:
    """Manages loading and caching of sprite images"""
    def __init__(self):
        self.sprites = {}
        self.placeholder_mode = True
    
    def load_tileset(self, path, tile_size=TILE_SIZE):
        """Load a tileset image and split it into tiles"""
        if not os.path.exists(path):
            print(f"Warning: Tileset not found at {path}. Using placeholder mode.")
            return None
        
        try:
            image = pygame.image.load(path)
            self.placeholder_mode = False
            return image
        except Exception as e:
            print(f"Error loading tileset: {e}")
            return None
    
    def get_tile_color(self, tile_type):
        """Return fallback color for placeholder mode"""
        colors = {
            TILE_GRASS: COLOR_GREEN,
            TILE_DIRT: COLOR_BROWN,
            TILE_WATER: (0, 150, 255),
            TILE_STONE: (169, 169, 169),
            TILE_WOOD: (139, 69, 19),
        }
        return colors.get(tile_type, COLOR_GREEN)


class Tile:
    """Represents a single tile on the map"""
    def __init__(self, x, y, tile_type, sprite_manager=None):
        self.x = x
        self.y = y
        self.tile_type = tile_type
        self.rect = pygame.Rect(x * TILE_SIZE, y * TILE_SIZE, TILE_SIZE, TILE_SIZE)
        self.sprite_manager = sprite_manager
    
    def draw(self, surface, camera_offset):
        """Draw the tile on the given surface"""
        surface_w = surface.get_width()
        surface_h = surface.get_height()
        draw_x = self.rect.x - camera_offset[0]
        draw_y = self.rect.y - camera_offset[1]
        
        # Only draw if tile is on screen
        if -TILE_SIZE < draw_x < surface_w and -TILE_SIZE < draw_y < surface_h:
            if self.sprite_manager and not self.sprite_manager.placeholder_mode:
                color = self.sprite_manager.get_tile_color(self.tile_type)
                pygame.draw.rect(surface, color, (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
            else:
                color = self.get_color()
                pygame.draw.rect(surface, color, (draw_x, draw_y, TILE_SIZE, TILE_SIZE))
    
    def get_color(self):
        """Return the color based on tile type"""
        colors = {
            TILE_GRASS: COLOR_GREEN,
            TILE_DIRT: COLOR_BROWN,
            TILE_WATER: (0, 150, 255),
            TILE_STONE: (169, 169, 169),
            TILE_WOOD: (139, 69, 19),
        }
        return colors.get(self.tile_type, COLOR_GREEN)


class GameMap:
    """Manages the game map and tiles"""
    def __init__(self, width=MAP_WIDTH, height=MAP_HEIGHT, sprite_manager=None):
        self.width = width
        self.height = height
        self.tiles = []
        self.rng = random.Random(WORLD_SEED)
        self.terrain_version = 0
        self.sprite_manager = sprite_manager or SpriteManager()
        self.tree_sprite = None
        self.tree_size = PLAYER_SPRITE_DRAW_SIZE
        self.tree_positions = []
        self.tree_blocked_tiles = set()
        self.generate_map()
        self._load_tree_sprite()
        self._place_tree_clusters()

    def _is_in_start_safe_area(self, x, y):
        """Keep the player spawn area open so movement always has space."""
        return abs(x - PLAYER_START_X) <= START_SAFE_RADIUS and abs(y - PLAYER_START_Y) <= START_SAFE_RADIUS

    def _set_tile_type(self, x, y, tile_type):
        """Change an existing tile's type if it is inside the map."""
        if 0 <= x < self.width and 0 <= y < self.height:
            tile = self.tiles[y][x]
            if tile.tile_type != tile_type:
                tile.tile_type = tile_type
                self.terrain_version += 1

    def _blob_fill(self, center_x, center_y, radius, tile_type, variance_low, variance_high, respect_safe_area=True):
        """Fill an irregular blob of a given tile type."""
        for y in range(center_y - radius - 1, center_y + radius + 2):
            for x in range(center_x - radius - 1, center_x + radius + 2):
                if not (0 <= x < self.width and 0 <= y < self.height):
                    continue
                if respect_safe_area and self._is_in_start_safe_area(x, y):
                    continue

                dist = ((x - center_x) ** 2 + (y - center_y) ** 2) ** 0.5
                threshold = radius + self.rng.uniform(variance_low, variance_high)
                if dist <= threshold:
                    self._set_tile_type(x, y, tile_type)

    def _carve_starting_clearing(self):
        """Create a guaranteed open farm clearing and starter dirt plot near spawn."""
        left = max(1, PLAYER_START_X - START_CLEARING_WIDTH // 2)
        top = max(1, PLAYER_START_Y - START_CLEARING_HEIGHT // 2)
        right = min(self.width - 2, left + START_CLEARING_WIDTH)
        bottom = min(self.height - 2, top + START_CLEARING_HEIGHT)

        for y in range(top, bottom):
            for x in range(left, right):
                self._set_tile_type(x, y, TILE_GRASS)

        # Starter farm plot slightly below/right of spawn.
        farm_left = min(self.width - 2 - START_FARM_PLOT_WIDTH, PLAYER_START_X + 2)
        farm_top = min(self.height - 2 - START_FARM_PLOT_HEIGHT, PLAYER_START_Y + 2)
        for y in range(farm_top, farm_top + START_FARM_PLOT_HEIGHT):
            for x in range(farm_left, farm_left + START_FARM_PLOT_WIDTH):
                self._set_tile_type(x, y, TILE_DIRT)

        # Simple grass path axis through the clearing for easy movement.
        for x in range(left, right):
            self._set_tile_type(x, PLAYER_START_Y, TILE_GRASS)
        for y in range(top, bottom):
            self._set_tile_type(PLAYER_START_X, y, TILE_GRASS)

    def _tree_draw_position(self, tx, ty, camera_offset):
        """Return on-screen draw position for a tree anchored at a tile."""
        x_offset = (self.tree_size - TILE_SIZE) // 2
        y_offset = self.tree_size - TILE_SIZE
        draw_x = tx * TILE_SIZE - camera_offset[0] - x_offset
        draw_y = ty * TILE_SIZE - camera_offset[1] - y_offset
        return draw_x, draw_y

    def _remove_background_color(self, image, tolerance=36):
        """Remove a flat tree background by keying out colors close to the corners."""
        width, height = image.get_size()
        corner_samples = [
            image.get_at((0, 0)),
            image.get_at((width - 1, 0)),
            image.get_at((0, height - 1)),
            image.get_at((width - 1, height - 1)),
        ]

        image.lock()
        threshold_sq = tolerance * tolerance
        for y in range(height):
            for x in range(width):
                pixel = image.get_at((x, y))
                if pixel.a == 0:
                    continue

                for sample in corner_samples:
                    dr = pixel.r - sample.r
                    dg = pixel.g - sample.g
                    db = pixel.b - sample.b
                    if (dr * dr) + (dg * dg) + (db * db) <= threshold_sq:
                        image.set_at((x, y), (pixel.r, pixel.g, pixel.b, 0))
                        break
        image.unlock()

    def _load_tree_sprite(self):
        """Load and resize the sample tree sprite used for in-world preview."""
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        tree_path = os.path.join(project_root, "assets", "sprites", "trees", "tree1.webp")
        if not os.path.exists(tree_path):
            print(f"Warning: tree sprite not found at {tree_path}")
            return

        try:
            sprite = pygame.image.load(tree_path)
            if pygame.display.get_surface() is not None:
                sprite = sprite.convert_alpha()
            self._remove_background_color(sprite)
            self.tree_sprite = pygame.transform.smoothscale(
                sprite,
                (self.tree_size, self.tree_size),
            )
        except Exception as e:
            print(f"Warning: failed to load tree sprite: {e}")
            self.tree_sprite = None

    def _tree_collision_tiles(self, tx, ty):
        """Return a tight blocked footprint around the visible trunk/root area."""
        footprint = set()
        for offset in (-1, 0, 1):
            px = tx + offset
            py = ty
            if 0 <= px < self.width and 0 <= py < self.height:
                footprint.add((px, py))
        return footprint

    def _can_place_tree(self, tx, ty, blocked_tiles):
        """Check whether a tree can be placed here without clipping into map features."""
        if not (1 <= tx < self.width - 1 and 1 <= ty < self.height):
            return False
        if abs(tx - PLAYER_START_X) <= 2 and abs(ty - PLAYER_START_Y) <= 2:
            return False

        footprint = self._tree_collision_tiles(tx, ty)
        if any(tile in blocked_tiles for tile in footprint):
            return False

        for px, py in footprint:
            tile = self.get_tile(px, py)
            if tile is None or tile.tile_type != TILE_GRASS or self._is_in_start_safe_area(px, py):
                return False
        return True

    def _generate_dirt_patches(self):
        """Create natural-looking dirt clearings with soft blob edges."""
        for _ in range(DIRT_PATCH_COUNT):
            center_x = self.rng.randint(6, self.width - 7)
            center_y = self.rng.randint(6, self.height - 7)
            radius = self.rng.randint(DIRT_PATCH_MIN_RADIUS, DIRT_PATCH_MAX_RADIUS)
            self._blob_fill(center_x, center_y, radius, TILE_DIRT, -1.4, 1.2)

    def _generate_ponds(self):
        """Create ponds that break up the terrain and block movement."""
        for _ in range(POND_COUNT):
            center_x = self.rng.randint(8, self.width - 9)
            center_y = self.rng.randint(8, self.height - 9)
            radius = self.rng.randint(POND_MIN_RADIUS, POND_MAX_RADIUS)
            self._blob_fill(center_x, center_y, radius, TILE_WATER, -1.0, 0.8)

    def _generate_stone_patches(self):
        """Scatter rocky patches across the world."""
        for _ in range(STONE_PATCH_COUNT):
            center_x = self.rng.randint(5, self.width - 6)
            center_y = self.rng.randint(5, self.height - 6)
            radius = self.rng.randint(STONE_PATCH_MIN_RADIUS, STONE_PATCH_MAX_RADIUS)
            self._blob_fill(center_x, center_y, radius, TILE_STONE, -1.2, 0.7)

    def _place_tree_clusters(self):
        """Place clustered groves around the generated map."""
        self.tree_positions = []
        self.tree_blocked_tiles = set()

        placed_positions = set()
        for _ in range(TREE_GROVE_COUNT):
            center_x = self.rng.randint(4, self.width - 5)
            center_y = self.rng.randint(4, self.height - 5)
            if self._is_in_start_safe_area(center_x, center_y):
                continue

            grove_size = self.rng.randint(TREE_GROVE_MIN_SIZE, TREE_GROVE_MAX_SIZE)
            attempts = grove_size * 8
            placed_in_grove = 0

            while attempts > 0 and placed_in_grove < grove_size:
                attempts -= 1
                tx = center_x + self.rng.randint(-TREE_GROVE_SPREAD, TREE_GROVE_SPREAD)
                ty = center_y + self.rng.randint(-TREE_GROVE_SPREAD, TREE_GROVE_SPREAD)

                if (tx, ty) in placed_positions:
                    continue
                if not self._can_place_tree(tx, ty, self.tree_blocked_tiles):
                    continue

                placed_positions.add((tx, ty))
                self.tree_positions.append((tx, ty))
                self.tree_blocked_tiles.update(self._tree_collision_tiles(tx, ty))
                placed_in_grove += 1
    
    def generate_map(self):
        """Generate a larger procedural map with open grass and dirt clearings."""
        self.tiles = []
        for y in range(self.height):
            row = []
            for x in range(self.width):
                tile = Tile(x, y, TILE_GRASS, self.sprite_manager)
                row.append(tile)
            self.tiles.append(row)

        self._generate_dirt_patches()
        self._generate_ponds()
        self._generate_stone_patches()
        self._carve_starting_clearing()
    
    def get_tile(self, x, y):
        """Get a tile at the specified grid coordinates"""
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.tiles[y][x]
        return None

    def can_till_tile(self, x, y):
        """Return True if the given tile can currently be converted from grass to dirt."""
        tile = self.get_tile(x, y)
        if tile is None:
            return False
        if (x, y) in self.tree_blocked_tiles:
            return False
        return tile.tile_type == TILE_GRASS

    def get_tree_anchor_for_tile(self, x, y):
        """Return the tree anchor whose trunk footprint contains the given tile."""
        for tx, ty in self.tree_positions:
            if (x, y) in self._tree_collision_tiles(tx, ty):
                return (tx, ty)
        return None

    def get_tree_tiles_for_tile(self, x, y):
        """Return trunk footprint tiles for a tree targeted by this tile."""
        anchor = self.get_tree_anchor_for_tile(x, y)
        if anchor is None:
            return []
        tx, ty = anchor
        return sorted(self._tree_collision_tiles(tx, ty))

    def can_chop_tree(self, x, y):
        """Return True if the tile belongs to a chop-targetable tree trunk."""
        return self.get_tree_anchor_for_tile(x, y) is not None

    def chop_tree(self, x, y):
        """Remove a tree whose trunk footprint contains the given tile."""
        anchor = self.get_tree_anchor_for_tile(x, y)
        if anchor is None:
            return False

        self.tree_positions = [pos for pos in self.tree_positions if pos != anchor]
        self.tree_blocked_tiles = set()
        for tx, ty in self.tree_positions:
            self.tree_blocked_tiles.update(self._tree_collision_tiles(tx, ty))
        self.terrain_version += 1
        return True

    def till_tile(self, x, y):
        """Turn a grass tile into dirt. Returns True on success."""
        if not self.can_till_tile(x, y):
            return False
        self._set_tile_type(x, y, TILE_DIRT)
        return True
    
    def draw(self, surface, camera_offset):
        """Draw all tiles on the given surface"""
        surface_w = surface.get_width()
        surface_h = surface.get_height()
        start_x = max(0, camera_offset[0] // TILE_SIZE - 2)
        end_x = min(self.width, (camera_offset[0] + surface_w) // TILE_SIZE + 3)
        start_y = max(0, camera_offset[1] // TILE_SIZE - 2)
        end_y = min(self.height, (camera_offset[1] + surface_h) // TILE_SIZE + 3)

        for y in range(start_y, end_y):
            for x in range(start_x, end_x):
                self.tiles[y][x].draw(surface, camera_offset)

        self.draw_trees_back(surface, camera_offset)

    def draw_trees_back(self, surface, camera_offset):
        """Draw the lower tree body behind actors and props."""
        if not self.tree_sprite:
            return

        surface_w = surface.get_width()
        surface_h = surface.get_height()
        split_y = int(self.tree_size * 0.72)
        back_height = self.tree_size - split_y
        for tx, ty in self.tree_positions:
            draw_x, draw_y = self._tree_draw_position(tx, ty, camera_offset)
            if -self.tree_size < draw_x < surface_w and -self.tree_size < draw_y < surface_h:
                source_rect = pygame.Rect(0, split_y, self.tree_size, back_height)
                surface.blit(self.tree_sprite, (draw_x, draw_y + split_y), source_rect)

    def draw_trees_front(self, surface, camera_offset):
        """Draw the canopy/top of trees over actors for depth sorting."""
        if not self.tree_sprite:
            return

        surface_w = surface.get_width()
        surface_h = surface.get_height()
        split_y = int(self.tree_size * 0.72)
        for tx, ty in self.tree_positions:
            draw_x, draw_y = self._tree_draw_position(tx, ty, camera_offset)
            if -self.tree_size < draw_x < surface_w and -self.tree_size < draw_y < surface_h:
                source_rect = pygame.Rect(0, 0, self.tree_size, split_y)
                surface.blit(self.tree_sprite, (draw_x, draw_y), source_rect)
    
    def is_walkable(self, x, y):
        """Check if a tile is walkable"""
        tile = self.get_tile(x, y)
        if tile is None:
            return False
        if (x, y) in self.tree_blocked_tiles:
            return False
        # Water and stone are not walkable
        return tile.tile_type not in [TILE_WATER, TILE_STONE]
