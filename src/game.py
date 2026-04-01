import pygame
from config import *
from map import GameMap, SpriteManager
from player import Player
from ui import UI
from inventory import InventoryScreen
from title_screen import TitleScreen
from character_select import CharacterSelectScreen as _CharSelectScreen

class Game:
    """Main game class that manages game state and loop"""
    def __init__(self):
        pygame.init()
        
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption(TITLE)
        
        self.clock = pygame.time.Clock()
        self.running = True
        self.fps = FPS

        # Game state: "title" or "playing"
        self.state = "title"
        self.title_screen = TitleScreen(self.screen)

        # Farm name (set by character select)
        self.farm_name = "Sunrise Farm"

        # Initialize sprite manager
        self.sprite_manager = SpriteManager()
        
        # Game objects
        self.game_map = GameMap(sprite_manager=self.sprite_manager)
        self.player = Player(PLAYER_START_X, PLAYER_START_Y, self.game_map)

        # UI
        self.ui = UI(self.screen)
        self.inventory_screen = InventoryScreen(self.screen)

        # Character select (needs player already constructed for sprite preview)
        self.char_select = _CharSelectScreen(self.screen, self.player)

        # In-game clock
        self.game_hour   = GAME_START_HOUR
        self.game_minute = 0
        self.game_day    = 1
        self.season_index = 0
        self._time_accumulator = 0.0

        # Camera
        self.camera_x = 0
        self.camera_y = 0
        self.zoom = 1.0
        self.zoom_min = 0.6
        self.zoom_max = 2.0
        self.zoom_step = 0.1
        self._world_surface = None
        self._world_surface_size = (0, 0)
        self.camera_follow_player = True
        self.minimap_dragging = False

        # Quit confirmation prompt (shown while playing)
        self.quit_confirm_visible = False
        self.quit_confirm_choice = 0  # 0 = No, 1 = Yes
        self.quit_overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        self.quit_overlay.fill((0, 0, 0, 150))
        self.quit_font_title = pygame.font.SysFont("Georgia", 34, bold=True)
        self.quit_font_body = pygame.font.SysFont("Segoe UI", 22, bold=False)

        box_w, box_h = 520, 220
        self.quit_box = pygame.Rect(
            (WINDOW_WIDTH - box_w) // 2,
            (WINDOW_HEIGHT - box_h) // 2,
            box_w,
            box_h,
        )
        btn_w, btn_h = 140, 44
        btn_y = self.quit_box.bottom - btn_h - 26
        self.quit_btn_no = pygame.Rect(self.quit_box.centerx - btn_w - 14, btn_y, btn_w, btn_h)
        self.quit_btn_yes = pygame.Rect(self.quit_box.centerx + 14, btn_y, btn_w, btn_h)

        # Tool use state
        self.tool_use_active = False
        self.tool_use_elapsed_ms = 0
        self.tool_use_target = None
        self.tool_use_item_id = None
        self.tool_use_required_ms = TOOL_USE_DURATION_MS
        self.tool_use_mouse_pos = (0, 0)
        self.hover_target_tiles = []
        self.hover_target_tile = None

    def _request_quit_confirmation(self):
        """Open quit confirmation prompt while in gameplay."""
        self.quit_confirm_visible = True
        self.quit_confirm_choice = 0

    def _handle_quit_confirm_event(self, event):
        """Handle input while quit confirmation prompt is visible."""
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self.quit_confirm_choice = 0
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.quit_confirm_choice = 1
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.quit_confirm_choice == 1:
                    self.running = False
                else:
                    self.quit_confirm_visible = False
            elif event.key in (pygame.K_ESCAPE, pygame.K_n):
                self.quit_confirm_visible = False
            elif event.key == pygame.K_y:
                self.running = False

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.quit_btn_no.collidepoint(event.pos):
                self.quit_confirm_choice = 0
                self.quit_confirm_visible = False
            elif self.quit_btn_yes.collidepoint(event.pos):
                self.quit_confirm_choice = 1
                self.running = False

    def _cancel_tool_use(self):
        self.tool_use_active = False
        self.tool_use_elapsed_ms = 0
        self.tool_use_target = None
        self.tool_use_item_id = None
        self.tool_use_required_ms = TOOL_USE_DURATION_MS
        self.player.end_tool_action()

    def _get_selected_hotbar_item_id(self):
        slot_index = self.ui.active_slot
        if 0 <= slot_index < len(self.player.inventory.slots):
            entry = self.player.inventory.slots[slot_index]
            if entry:
                return entry["id"]
        return None

    def _screen_to_world_tile(self, mouse_pos):
        """Convert screen pixel position to world tile coordinates, accounting for zoom."""
        viewport_w, viewport_h = self._get_viewport_size()
        world_x = self.camera_x + (mouse_pos[0] * viewport_w / WINDOW_WIDTH)
        world_y = self.camera_y + (mouse_pos[1] * viewport_h / WINDOW_HEIGHT)
        tile_x = int(world_x // TILE_SIZE)
        tile_y = int(world_y // TILE_SIZE)
        return tile_x, tile_y

    def _is_within_tool_radius(self, tile_x, tile_y):
        dx = tile_x - self.player.grid_x
        dy = tile_y - self.player.grid_y
        return max(abs(dx), abs(dy)) <= TOOL_INTERACT_RADIUS_TILES

    def _resolve_hover_target(self):
        """Build a valid tool target from current mouse hover and selected tool."""
        self.tool_use_mouse_pos = pygame.mouse.get_pos()
        selected_item_id = self._get_selected_hotbar_item_id()
        if selected_item_id not in ("hoe", "axe"):
            return None, []

        tile_x, tile_y = self._screen_to_world_tile(self.tool_use_mouse_pos)
        if not self._is_within_tool_radius(tile_x, tile_y):
            return None, []

        if selected_item_id == "hoe" and self.game_map.can_till_tile(tile_x, tile_y):
            return (tile_x, tile_y), [(tile_x, tile_y)]

        if selected_item_id == "axe" and self.game_map.can_chop_tree(tile_x, tile_y):
            footprint = self.game_map.get_tree_tiles_for_tile(tile_x, tile_y)
            if footprint:
                return (tile_x, tile_y), footprint

        return None, []

    def _update_hover_target(self):
        """Update highlighted action target from mouse position."""
        target, tiles = self._resolve_hover_target()
        self.hover_target_tile = target
        self.hover_target_tiles = tiles

    def _get_tool_use_duration_ms(self, item_id):
        """Return hold duration for the selected tool and target type."""
        if item_id == "hoe":
            return TOOL_USE_GRASS_DURATION_MS
        if item_id == "axe":
            return TOOL_USE_TREE_DURATION_MS
        return TOOL_USE_DURATION_MS

    def _begin_tool_use(self, selected_item_id, target_tile):
        """Start timed tool use on a highlighted target."""
        if self.inventory_screen.visible or self.quit_confirm_visible or self.player.is_moving:
            return
        if selected_item_id not in ("hoe", "axe"):
            return

        self.tool_use_active = True
        self.tool_use_elapsed_ms = 0
        self.tool_use_target = target_tile
        self.tool_use_item_id = selected_item_id
        self.tool_use_required_ms = self._get_tool_use_duration_ms(selected_item_id)
        self.player.begin_tool_action(selected_item_id)

    def _get_viewport_size(self):
        """Return the world-space viewport size at the current zoom."""
        viewport_w = max(1, int(WINDOW_WIDTH / self.zoom))
        viewport_h = max(1, int(WINDOW_HEIGHT / self.zoom))
        return viewport_w, viewport_h

    def _clamp_camera(self):
        viewport_w, viewport_h = self._get_viewport_size()
        max_camera_x = (self.game_map.width * TILE_SIZE) - viewport_w
        max_camera_y = (self.game_map.height * TILE_SIZE) - viewport_h
        self.camera_x = max(0, min(self.camera_x, max_camera_x))
        self.camera_y = max(0, min(self.camera_y, max_camera_y))

    def _set_camera_from_minimap_pos(self, pos):
        world_pos = self.ui.minimap_pos_to_world(pos, self.game_map)
        if world_pos is None:
            return False

        viewport_w, viewport_h = self._get_viewport_size()
        world_x, world_y = world_pos
        self.camera_x = int(world_x - viewport_w // 2)
        self.camera_y = int(world_y - viewport_h // 2)
        self._clamp_camera()
        return True

    def _ensure_world_surface(self):
        """Ensure an offscreen surface exists for zoomed world rendering."""
        viewport_w, viewport_h = self._get_viewport_size()
        if self._world_surface is None or self._world_surface_size != (viewport_w, viewport_h):
            self._world_surface = pygame.Surface((viewport_w, viewport_h)).convert()
            self._world_surface_size = (viewport_w, viewport_h)

    def _update_tool_use(self, dt_ms):
        """Advance hold-to-use interactions on the currently highlighted target."""
        self.tool_use_mouse_pos = pygame.mouse.get_pos()

        if self.inventory_screen.visible or self.quit_confirm_visible or self.player.is_moving:
            self._cancel_tool_use()
            return

        left_mouse_down = pygame.mouse.get_pressed(num_buttons=3)[0]
        selected_item_id = self._get_selected_hotbar_item_id()
        target_tile = self.hover_target_tile

        if not left_mouse_down or target_tile is None or selected_item_id not in ("hoe", "axe"):
            self._cancel_tool_use()
            return

        # Start or retarget when holding mouse on a new valid target.
        if (not self.tool_use_active
            or self.tool_use_target != target_tile
            or self.tool_use_item_id != selected_item_id):
            self._begin_tool_use(selected_item_id, target_tile)

        if not self.tool_use_active or self.tool_use_target is None or self.tool_use_item_id is None:
            return

        # Cancel if the active slot no longer matches the tool that started the action.
        if self._get_selected_hotbar_item_id() != self.tool_use_item_id:
            self._cancel_tool_use()
            return

        target_tile = self.tool_use_target
        if self.tool_use_item_id == "hoe" and not self.game_map.can_till_tile(*target_tile):
            self._cancel_tool_use()
            return
        if self.tool_use_item_id == "axe" and not self.game_map.can_chop_tree(*target_tile):
            self._cancel_tool_use()
            return

        self.tool_use_elapsed_ms += dt_ms
        if self.tool_use_elapsed_ms >= self.tool_use_required_ms:
            if self.tool_use_item_id == "hoe" and self.game_map.till_tile(*target_tile):
                self.player.energy = max(0, self.player.energy - 1)
            elif self.tool_use_item_id == "axe" and self.game_map.chop_tree(*target_tile):
                self.player.energy = max(0, self.player.energy - 2)
                self.player.inventory.add_item("wood", 3)
            self._cancel_tool_use()

    def _draw_tool_hover_highlight(self, surface, camera_offset):
        """Draw highlight boxes for currently mouse-targeted tiles in tool range."""
        if not self.hover_target_tiles:
            return

        fill_tile = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
        fill_tile.fill(TOOL_HIGHLIGHT_FILL)

        for tx, ty in self.hover_target_tiles:
            draw_x = tx * TILE_SIZE - camera_offset[0]
            draw_y = ty * TILE_SIZE - camera_offset[1]
            surface.blit(fill_tile, (draw_x, draw_y))
            pygame.draw.rect(
                surface,
                TOOL_HIGHLIGHT_BORDER,
                (draw_x, draw_y, TILE_SIZE, TILE_SIZE),
                2,
            )

    def handle_events(self):
        """Handle pygame events"""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                if self.state == "playing":
                    self._request_quit_confirmation()
                    continue
                self.running = False
                return

            if self.state == "title":
                self.title_screen.handle_event(event)
                if self.title_screen.action == "new_game":
                    self.title_screen.action = None
                    self.char_select.show()
                    self.state = "char_select"
                elif self.title_screen.action == "quit":
                    self.running = False

            elif self.state == "char_select":
                self.char_select.handle_event(event)
                if self.char_select.action == "start":
                    self.player.name             = self.char_select.player_name
                    self.player.appearance_index = self.char_select._appearance
                    self.player.set_character_set(self.char_select.selected_character_set)
                    self.farm_name               = self.char_select.farm_name
                    self.state = "playing"
                elif self.char_select.action == "back":
                    self.title_screen.action  = None
                    self.title_screen.visible = True
                    self.state = "title"

            elif self.state == "playing":
                if self.quit_confirm_visible:
                    self._handle_quit_confirm_event(event)
                    continue

                if event.type == pygame.MOUSEWHEEL:
                    old_zoom = self.zoom
                    if event.y > 0:
                        self.zoom = min(self.zoom_max, self.zoom + self.zoom_step)
                    elif event.y < 0:
                        self.zoom = max(self.zoom_min, self.zoom - self.zoom_step)
                    if self.zoom != old_zoom:
                        self._cancel_tool_use()
                        self.update_camera()

                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.ui.get_minimap_rect().collidepoint(event.pos):
                        self.minimap_dragging = True
                        self.camera_follow_player = False
                        self._cancel_tool_use()
                        self._set_camera_from_minimap_pos(event.pos)
                        continue

                if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    self.minimap_dragging = False

                if event.type == pygame.MOUSEMOTION and self.minimap_dragging:
                    self._set_camera_from_minimap_pos(event.pos)
                    continue

                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        if self.inventory_screen.visible:
                            self.inventory_screen.visible = False
                        else:
                            self._request_quit_confirmation()
                    elif event.key == pygame.K_c:
                        self.camera_follow_player = True
                        self.update_camera()
                    elif event.key in (pygame.K_i, pygame.K_TAB):
                        self.inventory_screen.toggle()
                self.ui.handle_event(event)
                self.inventory_screen.handle_event(event, self.player.inventory)

    def update(self):
        """Update game state"""
        dt = self.clock.get_time()  # ms since last frame

        if self.state == "title":
            self.title_screen.update(dt / 1000.0)
            return

        if self.state == "char_select":
            self.char_select.update(dt / 1000.0)
            return

        keys = pygame.key.get_pressed()
        self.player.handle_input(keys)
        self.player.update()
        if self.camera_follow_player:
            self.update_camera()
        else:
            self._clamp_camera()
        self._update_hover_target()
        self._update_tool_use(dt)
        self._advance_time(dt)

    def _advance_time(self, dt_ms):
        """Advance the in-game clock."""
        self._time_accumulator += dt_ms / 1000.0 * GAME_MINUTES_PER_SECOND
        minutes_passed = int(self._time_accumulator)
        if minutes_passed > 0:
            self._time_accumulator -= minutes_passed
            self.game_minute += minutes_passed
            if self.game_minute >= 60:
                self.game_hour  += self.game_minute // 60
                self.game_minute = self.game_minute % 60
            if self.game_hour >= GAME_END_HOUR:
                self._next_day()

    def _next_day(self):
        self.game_hour   = GAME_START_HOUR
        self.game_minute = 0
        self.game_day   += 1
        if self.game_day > DAYS_PER_SEASON:
            self.game_day  = 1
            self.season_index = (self.season_index + 1) % len(SEASONS)
    
    def update_camera(self):
        """Update camera position to follow player"""
        player_x, player_y = self.player.get_camera_target()
        viewport_w, viewport_h = self._get_viewport_size()
        
        # Center camera on player with offset
        self.camera_x = player_x + TILE_SIZE // 2 - viewport_w // 2
        self.camera_y = player_y + TILE_SIZE // 2 - viewport_h // 2
        self._clamp_camera()

    def draw(self):
        """Draw all game objects"""
        if self.state == "title":
            self.title_screen.draw()
            pygame.display.flip()
            return

        if self.state == "char_select":
            self.char_select.draw()
            pygame.display.flip()
            return

        self._ensure_world_surface()
        self._world_surface.fill(COLOR_BLACK)
        camera_offset = (self.camera_x, self.camera_y)
        self.game_map.draw(self._world_surface, camera_offset)
        self._draw_tool_hover_highlight(self._world_surface, camera_offset)
        self.player.draw(self._world_surface, camera_offset)
        self.game_map.draw_trees_front(self._world_surface, camera_offset)

        if self.zoom == 1.0:
            self.screen.blit(self._world_surface, (0, 0))
        else:
            scaled = pygame.transform.smoothscale(self._world_surface, (WINDOW_WIDTH, WINDOW_HEIGHT))
            self.screen.blit(scaled, (0, 0))

        game_state = {
            "season": SEASONS[self.season_index],
            "day":    self.game_day,
            "hour":   self.game_hour,
            "minute": self.game_minute,
        }
        viewport_w, viewport_h = self._get_viewport_size()
        use_state = {
            "active": self.tool_use_active,
            "ratio": self.tool_use_elapsed_ms / self.tool_use_required_ms if self.tool_use_required_ms else 0.0,
            "mouse_pos": self.tool_use_mouse_pos,
        }
        self.ui.draw(
            self.player,
            game_state,
            self.game_map,
            use_state,
            viewport_tiles=(viewport_w / TILE_SIZE, viewport_h / TILE_SIZE),
        )
        self.inventory_screen.draw(self.player.inventory)

        if self.quit_confirm_visible:
            self.screen.blit(self.quit_overlay, (0, 0))
            pygame.draw.rect(self.screen, (36, 26, 14), self.quit_box, border_radius=8)
            pygame.draw.rect(self.screen, (185, 154, 84), self.quit_box, 2, border_radius=8)

            title = self.quit_font_title.render("Are you sure you want to quit?", True, (255, 242, 190))
            self.screen.blit(
                title,
                (self.quit_box.centerx - title.get_width() // 2, self.quit_box.y + 38),
            )

            body = self.quit_font_body.render("Your progress since last save may be lost.", True, (208, 194, 146))
            self.screen.blit(
                body,
                (self.quit_box.centerx - body.get_width() // 2, self.quit_box.y + 84),
            )

            no_fill = (98, 80, 50) if self.quit_confirm_choice == 0 else (70, 58, 38)
            yes_fill = (150, 66, 48) if self.quit_confirm_choice == 1 else (110, 52, 38)
            pygame.draw.rect(self.screen, no_fill, self.quit_btn_no, border_radius=6)
            pygame.draw.rect(self.screen, yes_fill, self.quit_btn_yes, border_radius=6)
            pygame.draw.rect(self.screen, (150, 129, 89), self.quit_btn_no, 2, border_radius=6)
            pygame.draw.rect(self.screen, (180, 124, 102), self.quit_btn_yes, 2, border_radius=6)

            no_text = self.quit_font_body.render("No", True, (245, 232, 190))
            yes_text = self.quit_font_body.render("Yes, Quit", True, (255, 230, 220))
            self.screen.blit(no_text, no_text.get_rect(center=self.quit_btn_no.center))
            self.screen.blit(yes_text, yes_text.get_rect(center=self.quit_btn_yes.center))

        pygame.display.flip()
    
    def run(self):
        """Main game loop"""
        while self.running:
            self.handle_events()
            self.update()
            self.draw()
            self.clock.tick(self.fps)
        
        pygame.quit()
