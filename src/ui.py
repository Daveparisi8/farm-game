import os
import pygame
from config import *
from inventory import get_registry


class UI:
    """Manages all HUD elements: stats panel, hotbar, and clock panel."""

    HOTBAR_SLOTS = 8
    HOTBAR_SLOT_SIZE = 52
    HOTBAR_PAD = 6

    def __init__(self, screen):
        self.screen = screen
        self.font_small  = pygame.font.Font(None, 22)
        self.font_medium = pygame.font.Font(None, 28)
        self.font_large  = pygame.font.Font(None, 40)
        self.active_slot = 0
        self._minimap_cache = None
        self._minimap_cache_key = None
        self._minimap_rect = self._compute_minimap_rect()
        self.item_icons = self._load_item_icons()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def handle_event(self, event):
        """Handle keyboard events for hotbar slot selection (keys 1-8)."""
        if event.type == pygame.KEYDOWN:
            hotkeys = [
                pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4,
                pygame.K_5, pygame.K_6, pygame.K_7, pygame.K_8,
            ]
            for i, key in enumerate(hotkeys):
                if event.key == key:
                    self.active_slot = i

    def draw(self, player, game_state, game_map, use_state=None, viewport_tiles=None):
        """Draw all HUD elements on top of the game world."""
        self._draw_stats_panel(player)
        self._draw_hotbar(player.inventory)
        self._draw_clock_panel(game_state)
        self._draw_minimap(player, game_map, viewport_tiles)
        if use_state and use_state.get("active"):
            self._draw_use_progress(use_state)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _panel(self, x, y, w, h):
        """Blit a semi-transparent dark rounded panel."""
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(surf, UI_PANEL_COLOR, (0, 0, w, h), border_radius=10)
        self.screen.blit(surf, (x, y))

    def _bar(self, x, y, w, h, ratio, fill_color, bg_color):
        """Draw a rounded progress bar."""
        ratio = max(0.0, min(1.0, ratio))
        pygame.draw.rect(self.screen, bg_color,   (x, y, w, h), border_radius=4)
        if ratio > 0:
            pygame.draw.rect(self.screen, fill_color, (x, y, int(w * ratio), h), border_radius=4)
        pygame.draw.rect(self.screen, (180, 180, 180), (x, y, w, h), 1, border_radius=4)

    def _load_item_icons(self):
        """Load item icons used by the hotbar; fall back to generated art when needed."""
        icons = {}
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        shovel_path = os.path.join(project_root, "assets", "sprites", "equipment", "shovel.avif")
        axe_path = os.path.join(project_root, "assets", "sprites", "equipment", "ax.jpg")

        if os.path.exists(shovel_path):
            try:
                icon = pygame.image.load(shovel_path).convert_alpha()
                icons["hoe"] = pygame.transform.smoothscale(icon, (28, 28))
            except Exception:
                pass

        if os.path.exists(axe_path):
            try:
                icon = pygame.image.load(axe_path).convert_alpha()
                icons["axe"] = pygame.transform.smoothscale(icon, (28, 28))
            except Exception:
                try:
                    icon = pygame.image.load(axe_path)
                    icons["axe"] = pygame.transform.smoothscale(icon, (28, 28))
                except Exception:
                    pass

        if "hoe" not in icons:
            icons["hoe"] = self._build_fallback_shovel_icon()
        if "axe" not in icons:
            icons["axe"] = self._build_fallback_axe_icon()

        return icons

    def _build_fallback_shovel_icon(self):
        """Create a simple shovel icon when the source image format is unsupported."""
        surf = pygame.Surface((28, 28), pygame.SRCALPHA)
        blade = (170, 180, 190)
        outline = (70, 55, 35)
        handle = (126, 86, 40)
        grip = (155, 116, 62)

        pygame.draw.rect(surf, handle, (12, 6, 4, 13), border_radius=2)
        pygame.draw.rect(surf, grip, (10, 2, 8, 6), border_radius=3)
        pygame.draw.rect(surf, outline, (10, 2, 8, 6), 1, border_radius=3)
        pygame.draw.polygon(surf, blade, [(8, 18), (20, 18), (17, 26), (11, 26)])
        pygame.draw.polygon(surf, outline, [(8, 18), (20, 18), (17, 26), (11, 26)], 1)
        pygame.draw.line(surf, outline, (12, 6), (12, 18), 1)
        pygame.draw.line(surf, outline, (15, 6), (15, 18), 1)
        return surf

    def _build_fallback_axe_icon(self):
        """Create a simple axe icon when no readable source image is available."""
        surf = pygame.Surface((28, 28), pygame.SRCALPHA)
        blade = (180, 185, 195)
        blade_dark = (120, 126, 138)
        outline = (68, 50, 30)
        handle = (132, 92, 48)

        pygame.draw.rect(surf, handle, (13, 6, 3, 18), border_radius=2)
        pygame.draw.polygon(surf, blade, [(14, 8), (7, 8), (4, 11), (7, 15), (14, 13)])
        pygame.draw.polygon(surf, blade_dark, [(14, 8), (18, 9), (20, 12), (18, 15), (14, 13)])
        pygame.draw.polygon(surf, outline, [(14, 8), (7, 8), (4, 11), (7, 15), (14, 13)], 1)
        pygame.draw.polygon(surf, outline, [(14, 8), (18, 9), (20, 12), (18, 15), (14, 13)], 1)
        pygame.draw.rect(surf, outline, (13, 6, 3, 18), 1, border_radius=2)
        return surf

    # ------------------------------------------------------------------
    # Stats panel (top-left)
    # ------------------------------------------------------------------

    def _draw_stats_panel(self, player):
        px, py = 14, 14
        pw, ph = 220, 96
        self._panel(px, py, pw, ph)

        label_x = px + 12
        bar_x   = px + 52
        bar_w   = pw - 80
        bar_h   = 16

        # Health bar
        bar_y = py + 14
        self._bar(bar_x, bar_y, bar_w, bar_h,
                  player.health / player.max_health,
                  UI_HEALTH_COLOR, UI_HEALTH_BG_COLOR)
        self.screen.blit(self.font_small.render("HP", True, (255, 130, 130)),
                         (label_x, bar_y))
        hp_str = f"{int(player.health)}/{player.max_health}"
        self.screen.blit(self.font_small.render(hp_str, True, COLOR_WHITE),
                         (bar_x + bar_w + 6, bar_y))

        # Energy bar
        bar_y2 = py + 42
        self._bar(bar_x, bar_y2, bar_w, bar_h,
                  player.energy / player.max_energy,
                  UI_ENERGY_COLOR, UI_ENERGY_BG_COLOR)
        self.screen.blit(self.font_small.render("EP", True, (255, 220, 80)),
                         (label_x, bar_y2))
        ep_str = f"{int(player.energy)}/{player.max_energy}"
        self.screen.blit(self.font_small.render(ep_str, True, COLOR_WHITE),
                         (bar_x + bar_w + 10, bar_y2))

        # Coin counter
        coin_surf = self.font_small.render(f"$ {player.coins:,}", True, UI_COIN_COLOR)
        self.screen.blit(coin_surf, (label_x, py + 70))

    # ------------------------------------------------------------------
    # Hotbar (bottom-centre)
    # ------------------------------------------------------------------

    def _draw_hotbar(self, inventory):
        slot = self.HOTBAR_SLOT_SIZE
        pad  = self.HOTBAR_PAD
        total_w = self.HOTBAR_SLOTS * (slot + pad) + pad
        total_h = slot + pad * 2

        start_x = (WINDOW_WIDTH  - total_w) // 2
        start_y =  WINDOW_HEIGHT - total_h  - 14

        self._panel(start_x, start_y, total_w, total_h)

        registry = get_registry()
        selected_name = None
        for i in range(self.HOTBAR_SLOTS):
            sx = start_x + pad + i * (slot + pad)
            sy = start_y + pad
            active = i == self.active_slot

            slot_surf = pygame.Surface((slot, slot), pygame.SRCALPHA)
            pygame.draw.rect(slot_surf,
                             UI_HOTBAR_ACTIVE if active else UI_HOTBAR_INACTIVE,
                             slot_surf.get_rect(), border_radius=6)
            self.screen.blit(slot_surf, (sx, sy))

            border_col = UI_HOTBAR_BORDER_ON if active else UI_HOTBAR_BORDER_OFF
            pygame.draw.rect(self.screen, border_col,
                             (sx, sy, slot, slot), 2 if active else 1, border_radius=6)

            num_col = UI_HOTBAR_BORDER_ON if active else (130, 100, 50)
            num_surf = self.font_small.render(str(i + 1), True, num_col)
            self.screen.blit(num_surf, (sx + 4, sy + 4))

            entry = inventory.slots[i] if i < len(inventory.slots) else None
            if entry:
                item_id = entry["id"]
                if active:
                    selected_name = registry.get(item_id, {}).get("name", item_id.replace("_", " ").title())
                    if item_id == "hoe":
                        selected_name = "Shovel"
                icon = self.item_icons.get(item_id)
                if icon is not None:
                    self.screen.blit(icon, (sx + slot // 2 - icon.get_width() // 2, sy + 15))
                else:
                    item_def = registry.get(item_id, {})
                    icon_col = tuple(item_def.get("icon_color", [140, 100, 50]))
                    icon_rect = pygame.Rect(sx + 11, sy + 16, slot - 22, slot - 28)
                    pygame.draw.rect(self.screen, icon_col, icon_rect, border_radius=4)
                    letter = self.font_medium.render(item_def.get("name", "?")[0].upper(), True, COLOR_WHITE)
                    self.screen.blit(letter, (sx + slot // 2 - letter.get_width() // 2, sy + 14))

                if entry["qty"] > 1:
                    qty_surf = self.font_small.render(str(entry["qty"]), True, UI_COIN_COLOR)
                    self.screen.blit(qty_surf, (sx + slot - qty_surf.get_width() - 4, sy + slot - 18))

        if selected_name:
            label_surf = self.font_medium.render(selected_name, True, UI_COIN_COLOR)
            label_pad_x = 16
            label_pad_y = 8
            label_w = label_surf.get_width() + label_pad_x * 2
            label_h = label_surf.get_height() + label_pad_y * 2
            label_x = WINDOW_WIDTH // 2 - label_w // 2
            label_y = start_y - label_h - 8
            self._panel(label_x, label_y, label_w, label_h)
            self.screen.blit(
                label_surf,
                (label_x + label_pad_x, label_y + label_pad_y),
            )

    # ------------------------------------------------------------------
    # Clock panel (top-right)
    # ------------------------------------------------------------------

    def _draw_clock_panel(self, game_state):
        pw, ph = 184, 84
        px = WINDOW_WIDTH - pw - 14
        py = 14
        self._panel(px, py, pw, ph)

        season = game_state.get("season", "Spring")
        day    = game_state.get("day",    1)
        hour   = game_state.get("hour",   GAME_START_HOUR)
        minute = game_state.get("minute", 0)

        season_colors = {
            "Spring": (120, 210, 120),
            "Summer": (255, 200,  50),
            "Autumn": (220, 130,  50),
            "Winter": (160, 210, 255),
        }
        s_color = season_colors.get(season, COLOR_WHITE)
        s_surf  = self.font_medium.render(f"{season}  Day {day}", True, s_color)
        self.screen.blit(s_surf, (px + 12, py + 12))

        ampm         = "AM" if hour < 12 else "PM"
        display_hour = hour % 12 or 12
        time_str     = f"{display_hour}:{minute:02d} {ampm}"
        t_surf       = self.font_large.render(time_str, True, COLOR_WHITE)
        self.screen.blit(t_surf, (px + 12, py + 40))

    # ------------------------------------------------------------------
    # Minimap (bottom-right)
    # ------------------------------------------------------------------

    def _build_minimap_surface(self, game_map):
        """Render a cached terrain overview surface for the minimap."""
        surf = pygame.Surface((MINIMAP_WIDTH, MINIMAP_HEIGHT), pygame.SRCALPHA)
        tile_w = MINIMAP_WIDTH / game_map.width
        tile_h = MINIMAP_HEIGHT / game_map.height

        terrain_colors = {
            TILE_GRASS: (68, 132, 64),
            TILE_DIRT: (143, 98, 58),
            TILE_WATER: (72, 135, 210),
            TILE_STONE: (118, 122, 126),
        }

        for y, row in enumerate(game_map.tiles):
            for x, tile in enumerate(row):
                color = terrain_colors.get(tile.tile_type, (80, 140, 80))
                rect = pygame.Rect(
                    int(x * tile_w),
                    int(y * tile_h),
                    max(1, int((x + 1) * tile_w) - int(x * tile_w)),
                    max(1, int((y + 1) * tile_h) - int(y * tile_h)),
                )
                pygame.draw.rect(surf, color, rect)

        for tx, ty in getattr(game_map, "tree_positions", []):
            rect = pygame.Rect(
                int(tx * tile_w),
                int(ty * tile_h),
                max(1, int((tx + 1) * tile_w) - int(tx * tile_w)),
                max(1, int((ty + 1) * tile_h) - int(ty * tile_h)),
            )
            pygame.draw.rect(surf, (26, 72, 26), rect)

        return surf

    def _draw_minimap(self, player, game_map, viewport_tiles=None):
        self._minimap_rect = self._compute_minimap_rect()
        px = self._minimap_rect.x
        py = self._minimap_rect.y
        self._panel(px, py, MINIMAP_WIDTH, MINIMAP_HEIGHT)

        cache_key = (
            game_map.width,
            game_map.height,
            len(getattr(game_map, "tree_positions", [])),
            getattr(game_map, "terrain_version", 0),
        )
        if self._minimap_cache is None or self._minimap_cache_key != cache_key:
            self._minimap_cache = self._build_minimap_surface(game_map)
            self._minimap_cache_key = cache_key

        self.screen.blit(self._minimap_cache, (px, py))
        pygame.draw.rect(self.screen, MINIMAP_BORDER_COLOR, (px, py, MINIMAP_WIDTH, MINIMAP_HEIGHT), 2, border_radius=6)

        scale_x = MINIMAP_WIDTH / game_map.width
        scale_y = MINIMAP_HEIGHT / game_map.height

        # Camera viewport rectangle on minimap.
        if viewport_tiles is None:
            viewport_tiles_w = WINDOW_WIDTH / TILE_SIZE
            viewport_tiles_h = WINDOW_HEIGHT / TILE_SIZE
        else:
            viewport_tiles_w, viewport_tiles_h = viewport_tiles
        viewport_left = max(0.0, min(game_map.width - viewport_tiles_w, player.pixel_x / TILE_SIZE - viewport_tiles_w / 2))
        viewport_top = max(0.0, min(game_map.height - viewport_tiles_h, player.pixel_y / TILE_SIZE - viewport_tiles_h / 2))
        viewport_x = int(viewport_left * scale_x)
        viewport_y = int(viewport_top * scale_y)
        viewport_w = max(2, int(viewport_tiles_w * scale_x))
        viewport_h = max(2, int(viewport_tiles_h * scale_y))
        pygame.draw.rect(
            self.screen,
            MINIMAP_VIEWPORT_COLOR,
            (px + viewport_x, py + viewport_y, viewport_w, viewport_h),
            1,
        )

        player_x = px + int((player.grid_x + 0.5) * scale_x)
        player_y = py + int((player.grid_y + 0.5) * scale_y)
        pygame.draw.circle(self.screen, MINIMAP_PLAYER_COLOR, (player_x, player_y), 3)

    def _compute_minimap_rect(self):
        px = WINDOW_WIDTH - MINIMAP_WIDTH - MINIMAP_MARGIN
        py = WINDOW_HEIGHT - MINIMAP_HEIGHT - MINIMAP_MARGIN - 84
        return pygame.Rect(px, py, MINIMAP_WIDTH, MINIMAP_HEIGHT)

    def get_minimap_rect(self):
        return self._compute_minimap_rect()

    def minimap_pos_to_world(self, pos, game_map):
        """Convert minimap mouse position to world pixel coordinates."""
        rect = self._compute_minimap_rect()
        if not rect.collidepoint(pos):
            return None

        nx = (pos[0] - rect.x) / max(1, rect.width)
        ny = (pos[1] - rect.y) / max(1, rect.height)
        nx = max(0.0, min(1.0, nx))
        ny = max(0.0, min(1.0, ny))
        world_x = nx * (game_map.width * TILE_SIZE)
        world_y = ny * (game_map.height * TILE_SIZE)
        return world_x, world_y

    def _draw_use_progress(self, use_state):
        """Draw a small progress bar beneath the cursor while using a tool."""
        ratio = max(0.0, min(1.0, use_state.get("ratio", 0.0)))
        mx, my = use_state.get("mouse_pos", pygame.mouse.get_pos())
        bar_x = mx - TOOL_USE_BAR_WIDTH // 2
        bar_y = my + TOOL_USE_BAR_OFFSET_Y
        self._bar(bar_x, bar_y, TOOL_USE_BAR_WIDTH, TOOL_USE_BAR_HEIGHT, ratio, TOOL_USE_BAR_FILL, TOOL_USE_BAR_BG)
        pygame.draw.rect(
            self.screen,
            TOOL_USE_BAR_BORDER,
            (bar_x, bar_y, TOOL_USE_BAR_WIDTH, TOOL_USE_BAR_HEIGHT),
            1,
            border_radius=4,
        )
