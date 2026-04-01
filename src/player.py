import pygame
import os
import importlib
from config import *

MAX_SOURCE_SPRITE_SIZE = 128
LPC_FRAME_SIZE = 64
LPC_DIRECTION_ROWS = {
    "down": PLAYER_ROW_DOWN,
    "left": PLAYER_ROW_LEFT,
    "right": PLAYER_ROW_RIGHT,
    "up": PLAYER_ROW_UP,
}
LPC_ACTION_COLUMNS = {
    "idle": [0],
    "walk": [0, 1, 2, 3, 4, 5, 6, 7],
    "run": [0, 1, 2, 3, 4, 5, 6, 7],
    "slash": [0, 1, 2, 3, 4, 5],
}

class Player:
    """Represents the player character"""
    def __init__(self, tile_x, tile_y, game_map):
        self.game_map = game_map
        self.grid_x = tile_x
        self.grid_y = tile_y
        self.pixel_x = tile_x * TILE_SIZE
        self.pixel_y = tile_y * TILE_SIZE
        
        # Stats
        # Identity (filled in by CharacterSelectScreen before gameplay starts)
        self.name             = "Farmer"
        self.appearance_index = 0
        self.character_set    = "Character1"

        self.max_health = PLAYER_MAX_HEALTH
        self.health     = PLAYER_MAX_HEALTH
        self.max_energy = PLAYER_MAX_ENERGY
        self.energy     = PLAYER_MAX_ENERGY
        self.coins      = PLAYER_START_COINS

        # Inventory (imported lazily to avoid circular imports)
        from inventory import Inventory
        self.inventory = Inventory()
        self._add_starter_items()

        # Size of player sprite on screen
        self.width = PLAYER_SPRITE_DRAW_SIZE
        self.height = PLAYER_SPRITE_DRAW_SIZE

        # Keep gameplay collision on a single tile (the character's feet area).
        self.collision_width = TILE_SIZE
        self.collision_height = TILE_SIZE
        self.rect = pygame.Rect(self.pixel_x, self.pixel_y, self.collision_width, self.collision_height)
        
        # Sprite
        self.sprite_image = None
        self.sprite_frames = []
        self.action_frames = {}
        self.current_action = "idle"
        self.facing = "down"
        self.current_frame_index = 0
        self.animation_timer_ms = 0
        self.animation_frame_duration_ms = 100
        self.last_animation_tick = pygame.time.get_ticks()
        self.load_sprite()
        
        # Movement
        self.is_moving = False
        self.target_x = self.pixel_x
        self.target_y = self.pixel_y
        self.tool_action_active = False
    
    def _add_starter_items(self):
        """Give the player a small selection of starter items."""
        # Keep the hoe pinned to slot 1 so the starting tool layout is stable.
        self.inventory.slots[0] = {"id": "hoe", "qty": 1}
        self.inventory.slots[1] = {"id": "axe", "qty": 1}

        starters = [
            ("watering_can",   1),
            ("scythe",         1),
            ("parsnip_seeds", 15),
            ("potato_seeds",  10),
            ("wood",          50),
            ("stone",         30),
            ("fiber",         20),
            ("fried_egg",      5),
        ]
        for item_id, qty in starters:
            self.inventory.add_item(item_id, qty)

    def get_facing_tile(self):
        """Return the map tile directly in front of the player."""
        offsets = {
            "up": (0, -1),
            "down": (0, 1),
            "left": (-1, 0),
            "right": (1, 0),
        }
        dx, dy = offsets.get(self.facing, (0, 1))
        return self.grid_x + dx, self.grid_y + dy

    def load_sprite(self):
        """Load player sprite image"""
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

        # Prefer selected CharacterX layered action sheets when present.
        if self._try_load_character_actions(project_root, self.character_set):
            print(f"Loaded {self.character_set} layered action sheets.")
            return

        # Fallback to Character1 if a selected set is missing/incomplete.
        if self.character_set != "Character1" and self._try_load_character_actions(project_root, "Character1"):
            self.character_set = "Character1"
            print("Loaded Character1 layered action sheets (fallback).")
            return

        sprite_png = os.path.join(project_root, "assets", "sprites", "player.png")
        sprite_gif = os.path.join(project_root, "assets", "sprites", "player.gif")

        sprite_path = sprite_png if os.path.exists(sprite_png) else sprite_gif

        if not os.path.exists(sprite_path):
            return

        try:
            if sprite_path.lower().endswith(".gif"):
                if self._try_load_animated_gif(sprite_path):
                    print(f"Loaded animated GIF player sprite from {sprite_path}")
                    return
                print("GIF animation support requires Pillow; falling back to static GIF frame.")

            source_image = pygame.image.load(sprite_path).convert_alpha()

            if PLAYER_SPRITE_IS_SHEET:
                frame_size = PLAYER_SPRITE_FRAME_SIZE
                if source_image.get_width() >= frame_size and source_image.get_height() >= frame_size:
                    # Use top-left frame as idle sprite.
                    frame = source_image.subsurface((0, 0, frame_size, frame_size)).copy()
                else:
                    frame = source_image.copy()
            else:
                # Use the full image (for example, a single 128x128 PNG).
                frame = source_image.copy()

            # Clamp oversized source sprites to 128x128.
            if frame.get_width() > MAX_SOURCE_SPRITE_SIZE or frame.get_height() > MAX_SOURCE_SPRITE_SIZE:
                frame = pygame.transform.smoothscale(frame, (MAX_SOURCE_SPRITE_SIZE, MAX_SOURCE_SPRITE_SIZE))

            self._remove_white_background(frame)

            if frame.get_size() != (self.width, self.height):
                frame = pygame.transform.scale(frame, (self.width, self.height))

            # If the sprite has an opaque background, treat the top-left pixel as transparent.
            if frame.get_alpha() is None:
                frame.set_colorkey(frame.get_at((0, 0)))

            self.sprite_image = frame
            print(
                f"Loaded player sprite {source_image.get_width()}x{source_image.get_height()} "
                f"from {sprite_path}"
            )
        except Exception as e:
            print(f"Error loading player sprite: {e}")

    def _try_load_character_actions(self, project_root, character_set):
        """Load LPC layered action sheets from assets/sprites/<CharacterX>/standard."""
        base_dir = os.path.join(project_root, "assets", "sprites", character_set, "standard")
        actions_to_load = ["idle", "walk", "run", "slash"]

        if not os.path.isdir(base_dir):
            return False

        loaded_actions = {}

        for action in actions_to_load:
            action_dir = os.path.join(base_dir, action)
            layers = []
            if os.path.isdir(action_dir):
                # Character1 format: layered PNG sheets inside action folders.
                layer_names = sorted(
                    name for name in os.listdir(action_dir)
                    if name.lower().endswith(".png")
                )
                if not layer_names:
                    continue
                for layer_name in layer_names:
                    layer_path = os.path.join(action_dir, layer_name)
                    layers.append(pygame.image.load(layer_path).convert_alpha())
            else:
                # Character2/3 format: single action sheet PNG files in /standard.
                action_sheet_path = os.path.join(base_dir, f"{action}.png")
                if not os.path.isfile(action_sheet_path):
                    continue
                layers.append(pygame.image.load(action_sheet_path).convert_alpha())

            sheet_width = layers[0].get_width()
            sheet_height = layers[0].get_height()
            if sheet_width < LPC_FRAME_SIZE or sheet_height < LPC_FRAME_SIZE:
                continue

            columns = sheet_width // LPC_FRAME_SIZE
            rows = sheet_height // LPC_FRAME_SIZE
            if rows < 4:
                continue

            frames_by_direction = {}
            for direction, row_index in LPC_DIRECTION_ROWS.items():
                frames = []
                for col_index in LPC_ACTION_COLUMNS.get(action, [0]):
                    if col_index >= columns:
                        continue

                    frame = pygame.Surface((LPC_FRAME_SIZE, LPC_FRAME_SIZE), pygame.SRCALPHA)
                    src_rect = pygame.Rect(
                        col_index * LPC_FRAME_SIZE,
                        row_index * LPC_FRAME_SIZE,
                        LPC_FRAME_SIZE,
                        LPC_FRAME_SIZE,
                    )

                    for layer in layers:
                        frame.blit(layer, (0, 0), src_rect)

                    self._remove_white_background(frame)

                    if frame.get_width() > MAX_SOURCE_SPRITE_SIZE or frame.get_height() > MAX_SOURCE_SPRITE_SIZE:
                        frame = pygame.transform.smoothscale(frame, (MAX_SOURCE_SPRITE_SIZE, MAX_SOURCE_SPRITE_SIZE))

                    if frame.get_size() != (self.width, self.height):
                        frame = pygame.transform.scale(frame, (self.width, self.height))

                    frames.append(frame)

                if frames:
                    frames_by_direction[direction] = frames

            if frames_by_direction:
                # Ensure left/right are always available for directional movement rendering.
                if "left" in frames_by_direction and ("right" not in frames_by_direction or PLAYER_FLIP_RIGHT_FROM_LEFT):
                    frames_by_direction["right"] = [
                        pygame.transform.flip(frame, True, False) for frame in frames_by_direction["left"]
                    ]
                elif "right" in frames_by_direction and "left" not in frames_by_direction:
                    frames_by_direction["left"] = [
                        pygame.transform.flip(frame, True, False) for frame in frames_by_direction["right"]
                    ]

                loaded_actions[action] = frames_by_direction

        if not loaded_actions:
            return False

        self.action_frames = loaded_actions
        self.current_action = "idle" if "idle" in self.action_frames else next(iter(self.action_frames.keys()))
        self.facing = "down"
        self.current_frame_index = 0
        self.animation_timer_ms = 0
        self.last_animation_tick = pygame.time.get_ticks()
        self._apply_action_frame()
        return True

    def set_character_set(self, character_set):
        """Switch to a different CharacterX sprite pack and reload animations."""
        if not character_set or character_set == self.character_set:
            return
        self.character_set = character_set
        self.load_sprite()

    def _apply_action_frame(self):
        """Apply current action frame into sprite_image."""
        if not self.action_frames:
            return

        if self.current_action not in self.action_frames:
            self.current_action = "idle" if "idle" in self.action_frames else next(iter(self.action_frames.keys()))

        directions = self.action_frames[self.current_action]
        if self.facing not in directions:
            if self.facing == "right" and "left" in directions:
                directions["right"] = [pygame.transform.flip(frame, True, False) for frame in directions["left"]]
            elif self.facing == "left" and "right" in directions:
                directions["left"] = [pygame.transform.flip(frame, True, False) for frame in directions["right"]]
            else:
                self.facing = next(iter(directions.keys()))

        frames = directions[self.facing]
        if not frames:
            return

        self.current_frame_index %= len(frames)
        self.sprite_image = frames[self.current_frame_index]

    def _set_action(self, action):
        """Switch action animation while preserving frame timing."""
        if self.current_action == action:
            return
        self.current_action = action
        self.current_frame_index = 0
        self.animation_timer_ms = 0
        self._apply_action_frame()

    def _try_load_animated_gif(self, sprite_path):
        """Load GIF frames with Pillow for animation. Returns True on success."""
        try:
            pil_image_module = importlib.import_module("PIL.Image")
            pil_sequence_module = importlib.import_module("PIL.ImageSequence")
        except Exception:
            return False

        try:
            gif = pil_image_module.open(sprite_path)
            frames = []
            for pil_frame in pil_sequence_module.Iterator(gif):
                rgba = pil_frame.convert("RGBA")
                mode = rgba.mode
                size = rgba.size
                data = rgba.tobytes()
                surface = pygame.image.fromstring(data, size, mode).convert_alpha()

                if PLAYER_SPRITE_IS_SHEET:
                    frame_size = PLAYER_SPRITE_FRAME_SIZE
                    if surface.get_width() >= frame_size and surface.get_height() >= frame_size:
                        surface = surface.subsurface((0, 0, frame_size, frame_size)).copy()

                if surface.get_width() > MAX_SOURCE_SPRITE_SIZE or surface.get_height() > MAX_SOURCE_SPRITE_SIZE:
                    surface = pygame.transform.smoothscale(surface, (MAX_SOURCE_SPRITE_SIZE, MAX_SOURCE_SPRITE_SIZE))

                self._remove_white_background(surface)

                if surface.get_size() != (self.width, self.height):
                    surface = pygame.transform.scale(surface, (self.width, self.height))

                frames.append(surface)

            if not frames:
                return False

            self.sprite_frames = frames
            self.sprite_image = frames[0]
            self.current_frame_index = 0
            self.animation_timer_ms = 0
            self.last_animation_tick = pygame.time.get_ticks()
            return True
        except Exception:
            return False

    def _remove_white_background(self, image):
        """Convert near-white pixels to transparent alpha."""
        image.lock()
        width, height = image.get_size()
        threshold = 245

        for y in range(height):
            for x in range(width):
                r, g, b, a = image.get_at((x, y))
                if r >= threshold and g >= threshold and b >= threshold:
                    image.set_at((x, y), (r, g, b, 0))

        image.unlock()

    def begin_tool_action(self, tool_id):
        """Start the most fitting animation for the current tool action."""
        if not self.action_frames:
            self.tool_action_active = False
            return

        # Character1 includes a dedicated slash action that fits chopping/cutting.
        if tool_id in ("axe", "scythe", "hoe") and "slash" in self.action_frames:
            self.tool_action_active = True
            self._set_action("slash")
            return

        self.tool_action_active = False

    def end_tool_action(self):
        """Stop tool animation and return to idle if not moving."""
        self.tool_action_active = False
        if self.action_frames and not self.is_moving:
            self._set_action("idle")
    
    def handle_input(self, keys):
        """Handle player input for movement"""
        if self.tool_action_active:
            return

        if not self.is_moving:
            next_x = self.grid_x
            next_y = self.grid_y
            moved = False
            
            if keys[pygame.K_UP] or keys[pygame.K_w]:
                next_y -= 1
                self.facing = "up"
                moved = True
            elif keys[pygame.K_DOWN] or keys[pygame.K_s]:
                next_y += 1
                self.facing = "down"
                moved = True
            elif keys[pygame.K_LEFT] or keys[pygame.K_a]:
                next_x -= 1
                self.facing = "left"
                moved = True
            elif keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                next_x += 1
                self.facing = "right"
                moved = True
            
            if moved and self.game_map.is_walkable(next_x, next_y):
                self.grid_x = next_x
                self.grid_y = next_y
                self.target_x = next_x * TILE_SIZE
                self.target_y = next_y * TILE_SIZE
                self.is_moving = True
                if self.action_frames:
                    self._set_action("walk")
            elif moved and self.action_frames:
                self._set_action("idle")
    
    def update(self):
        """Update player position"""
        self._update_sprite_animation()

        if self.is_moving:
            # Smooth movement towards target
            speed = PLAYER_SPEED
            
            # Move towards target X
            if self.pixel_x < self.target_x:
                self.pixel_x = min(self.pixel_x + speed, self.target_x)
            elif self.pixel_x > self.target_x:
                self.pixel_x = max(self.pixel_x - speed, self.target_x)
            
            # Move towards target Y
            if self.pixel_y < self.target_y:
                self.pixel_y = min(self.pixel_y + speed, self.target_y)
            elif self.pixel_y > self.target_y:
                self.pixel_y = max(self.pixel_y - speed, self.target_y)
            
            # Stop moving when target is reached
            if self.pixel_x == self.target_x and self.pixel_y == self.target_y:
                self.is_moving = False
                if self.action_frames:
                    self._set_action("idle")
            
            self.rect.x = self.pixel_x
            self.rect.y = self.pixel_y

    def _update_sprite_animation(self):
        """Advance GIF animation frames when available."""
        if self.action_frames:
            directions = self.action_frames.get(self.current_action, {})
            frames = directions.get(self.facing, [])
            if not frames:
                return

            now = pygame.time.get_ticks()
            elapsed = now - self.last_animation_tick
            self.last_animation_tick = now
            self.animation_timer_ms += elapsed

            if len(frames) > 1 and self.animation_timer_ms >= self.animation_frame_duration_ms:
                self.animation_timer_ms = 0
                self.current_frame_index = (self.current_frame_index + 1) % len(frames)

            self._apply_action_frame()
            return

        if len(self.sprite_frames) <= 1:
            return

        now = pygame.time.get_ticks()
        elapsed = now - self.last_animation_tick
        self.last_animation_tick = now
        self.animation_timer_ms += elapsed
        if self.animation_timer_ms >= self.animation_frame_duration_ms:
            self.animation_timer_ms = 0
            self.current_frame_index = (self.current_frame_index + 1) % len(self.sprite_frames)
            self.sprite_image = self.sprite_frames[self.current_frame_index]
    
    def draw(self, surface, camera_offset):
        """Draw the player on the given surface"""
        # Anchor big sprites to the tile's feet position so collisions match visuals.
        draw_x = self.pixel_x - camera_offset[0] - ((self.width - TILE_SIZE) // 2)
        draw_y = self.pixel_y - camera_offset[1] - (self.height - TILE_SIZE)
        
        if self.sprite_image:
            # Draw sprite image
            surface.blit(self.sprite_image, (draw_x, draw_y))
        else:
            # Draw player as a simple colored square (fallback)
            pygame.draw.rect(surface, (255, 100, 0), (draw_x, draw_y, self.width, self.height))
            # Draw border
            pygame.draw.rect(surface, COLOR_WHITE, (draw_x, draw_y, self.width, self.height), 2)
    
    def get_camera_target(self):
        """Return the pixel coordinates for camera to focus on"""
        return (self.pixel_x, self.pixel_y)
