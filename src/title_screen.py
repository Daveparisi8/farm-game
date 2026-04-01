"""
Title screen for Farmgame.
Draws an animated farm scene background, the game title, and a simple menu.
"""

import math
import pygame
from config import WINDOW_WIDTH, WINDOW_HEIGHT, TITLE


# ── Colour palette ─────────────────────────────────────────────────────────────
SKY_TOP        = (120, 180, 255)
SKY_BOTTOM     = (200, 230, 255)
SUN_COLOR      = (255, 230, 80)
SUN_GLOW       = (255, 245, 160)
HILL_FAR       = (90,  160,  70)
HILL_NEAR      = (60,  130,  45)
GRASS_COLOR    = (75,  150,  55)
FIELD_DARK     = (100, 70,  40)
FIELD_LIGHT    = (130, 95,  55)
TREE_TRUNK     = (90,  60,  30)
TREE_TOP       = (45,  110,  35)
CLOUD_COLOR    = (255, 255, 255)
FENCE_COLOR    = (200, 170, 110)
TITLE_COLOR    = (255, 250, 220)
TITLE_SHADOW   = (80,  55,  20)
SUBTITLE_COLOR = (220, 240, 180)

MENU_IDLE      = (235, 225, 180)
MENU_SELECTED  = (255, 245, 100)
MENU_SHADOW    = (60,  50,  20)

OVERLAY        = (15,  10,  5,  140)   # RGBA dark vignette


class TitleScreen:
    """Animated title / main-menu screen."""

    MENU_ITEMS = ["New Game", "Quit"]

    def __init__(self, screen: pygame.Surface):
        self.screen  = screen
        self.visible = True
        self.action  = None   # set to "new_game" or "quit" when user chooses

        self._selected = 0
        self._t        = 0.0  # animation timer in seconds

        # Cloud positions  [x, y, speed, width_scale]
        self._clouds = [
            [100,  70, 18, 1.0],
            [400,  45, 12, 1.3],
            [720,  85, 22, 0.9],
            [1000, 55, 15, 1.1],
        ]

        # Pre-build fonts  (try a nice font, fall back to system default)
        self._font_title    = self._make_font(88, bold=True)
        self._font_subtitle = self._make_font(28, bold=False)
        self._font_menu     = self._make_font(42, bold=True)
        self._font_hint     = self._make_font(20, bold=False)

        # Mouse events can arrive before the first draw, so initialize menu hitboxes now.
        self._menu_rects = []

        # Overlay surface for vignette
        self._overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        self._draw_vignette(self._overlay)

    # ── Public API ──────────────────────────────────────────────────────────────

    def handle_event(self, event: pygame.event.Event) -> None:
        if not self.visible:
            return
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self._selected = (self._selected - 1) % len(self.MENU_ITEMS)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._selected = (self._selected + 1) % len(self.MENU_ITEMS)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._confirm()
        elif event.type == pygame.MOUSEMOTION:
            idx = self._menu_index_at(event.pos)
            if idx is not None:
                self._selected = idx
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            idx = self._menu_index_at(event.pos)
            if idx is not None:
                self._selected = idx
                self._confirm()

    def update(self, dt: float) -> None:
        """dt in seconds."""
        if not self.visible:
            return
        self._t += dt
        for cloud in self._clouds:
            cloud[0] += cloud[2] * dt
            if cloud[0] > WINDOW_WIDTH + 200:
                cloud[0] = -200

    def draw(self) -> None:
        if not self.visible:
            return
        surf = self.screen

        self._draw_sky(surf)
        self._draw_sun(surf)
        self._draw_clouds(surf)
        self._draw_hills(surf)
        self._draw_fields(surf)
        self._draw_fence(surf)
        self._draw_trees(surf)
        surf.blit(self._overlay, (0, 0))
        self._draw_title(surf)
        self._draw_menu(surf)
        self._draw_hint(surf)

    # ── Private: input helpers ───────────────────────────────────────────────────

    def _confirm(self):
        choice = self.MENU_ITEMS[self._selected]
        if choice == "New Game":
            self.action  = "new_game"
            self.visible = False
        elif choice == "Quit":
            self.action = "quit"

    def _menu_index_at(self, pos):
        """Return menu item index if pos is over it, else None."""
        mx, my = pos
        for i, rect in enumerate(self._menu_rects):
            if rect.collidepoint(mx, my):
                return i
        return None

    # ── Private: drawing helpers ─────────────────────────────────────────────────

    @staticmethod
    def _make_font(size: int, bold: bool) -> pygame.font.Font:
        for name in ("Georgia", "Palatino Linotype", "Book Antiqua",
                     "Times New Roman", "Segoe UI", "Arial"):
            try:
                f = pygame.font.SysFont(name, size, bold=bold)
                if f:
                    return f
            except Exception:
                pass
        return pygame.font.Font(None, size)

    @staticmethod
    def _draw_vignette(surf: pygame.Surface) -> None:
        """Draw a soft dark oval vignette onto surf (SRCALPHA)."""
        w, h = surf.get_size()
        cx, cy = w // 2, h // 2
        for r in range(40, 0, -1):
            alpha = int(120 * (1 - r / 40) ** 1.5)
            rx = int(cx * r / 40)
            ry = int(cy * r / 40)
            rect = pygame.Rect(cx - rx, cy - ry, rx * 2, ry * 2)
            color = (0, 0, 0, alpha)
            # draw a filled ellipse on a temp surf and blit
            tmp = pygame.Surface((rx * 2, ry * 2), pygame.SRCALPHA)
            pygame.draw.ellipse(tmp, color, tmp.get_rect())
            surf.blit(tmp, rect.topleft, special_flags=pygame.BLEND_RGBA_SUB)

    def _draw_sky(self, surf):
        for y in range(WINDOW_HEIGHT):
            t = y / WINDOW_HEIGHT
            r = int(SKY_TOP[0] + (SKY_BOTTOM[0] - SKY_TOP[0]) * t)
            g = int(SKY_TOP[1] + (SKY_BOTTOM[1] - SKY_TOP[1]) * t)
            b = int(SKY_TOP[2] + (SKY_BOTTOM[2] - SKY_TOP[2]) * t)
            pygame.draw.line(surf, (r, g, b), (0, y), (WINDOW_WIDTH, y))

    def _draw_sun(self, surf):
        sx = int(WINDOW_WIDTH * 0.82)
        sy = int(WINDOW_HEIGHT * 0.16)
        # Glow rings
        for radius, alpha in [(58, 30), (46, 50), (36, 80)]:
            s = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*SUN_GLOW, alpha), (radius, radius), radius)
            surf.blit(s, (sx - radius, sy - radius))
        pygame.draw.circle(surf, SUN_COLOR, (sx, sy), 28)

    def _draw_clouds(self, surf):
        for cx, cy, _, ws in self._clouds:
            self._draw_cloud(surf, int(cx), int(cy), ws)

    @staticmethod
    def _draw_cloud(surf, cx, cy, scale):
        w = int(80 * scale)
        blobs = [(0, 0, 28), (-int(w * 0.35), 10, 20), (int(w * 0.35), 10, 20),
                 (-int(w * 0.15), 15, 16), (int(w * 0.15), 15, 16)]
        for dx, dy, r in blobs:
            s = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*CLOUD_COLOR, 220), (r, r), r)
            surf.blit(s, (cx + dx - r, cy + dy - r))

    def _draw_hills(self, surf):
        # Far hill
        pts = [(0, WINDOW_HEIGHT)]
        for x in range(0, WINDOW_WIDTH + 1, 4):
            y = int(WINDOW_HEIGHT * 0.48
                    + math.sin(x * 0.008 + 1.2) * 40
                    + math.sin(x * 0.003) * 25)
            pts.append((x, y))
        pts.append((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.draw.polygon(surf, HILL_FAR, pts)

        # Near hill
        pts2 = [(0, WINDOW_HEIGHT)]
        for x in range(0, WINDOW_WIDTH + 1, 4):
            y = int(WINDOW_HEIGHT * 0.58
                    + math.sin(x * 0.006 + 0.4) * 30
                    + math.cos(x * 0.012) * 15)
            pts2.append((x, y))
        pts2.append((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.draw.polygon(surf, HILL_NEAR, pts2)

    def _draw_fields(self, surf):
        base_y = int(WINDOW_HEIGHT * 0.62)
        pygame.draw.rect(surf, GRASS_COLOR,
                         (0, base_y, WINDOW_WIDTH, WINDOW_HEIGHT - base_y))
        # Ploughed field rows
        row_h = 14
        for i, y in enumerate(range(base_y + 30, WINDOW_HEIGHT - 20, row_h)):
            color = FIELD_DARK if i % 2 == 0 else FIELD_LIGHT
            pygame.draw.rect(surf, color,
                             (int(WINDOW_WIDTH * 0.35), y,
                              int(WINDOW_WIDTH * 0.45), row_h - 2))

    def _draw_fence(self, surf):
        base_y = int(WINDOW_HEIGHT * 0.63)
        # Horizontal rails
        pygame.draw.line(surf, FENCE_COLOR, (0, base_y + 8),
                         (WINDOW_WIDTH, base_y + 8), 3)
        pygame.draw.line(surf, FENCE_COLOR, (0, base_y + 20),
                         (WINDOW_WIDTH, base_y + 20), 3)
        # Vertical posts
        for x in range(0, WINDOW_WIDTH, 60):
            pygame.draw.rect(surf, FENCE_COLOR, (x - 3, base_y - 4, 6, 32))

    def _draw_trees(self, surf):
        base_y = int(WINDOW_HEIGHT * 0.61)
        positions = [50, 130, 220, 1050, 1140, 1220]
        for tx in positions:
            # Trunk
            pygame.draw.rect(surf, TREE_TRUNK, (tx - 5, base_y - 30, 10, 30))
            # Canopy
            pygame.draw.circle(surf, TREE_TOP, (tx, base_y - 45), 28)
            pygame.draw.circle(surf, TREE_TOP, (tx - 16, base_y - 35), 20)
            pygame.draw.circle(surf, TREE_TOP, (tx + 16, base_y - 35), 20)

    def _draw_title(self, surf):
        # Determine vertical bobbing for title
        bob = math.sin(self._t * 1.4) * 4

        # Shadow
        shadow = self._font_title.render(TITLE.upper(), True, TITLE_SHADOW)
        sx = WINDOW_WIDTH // 2 - shadow.get_width() // 2 + 4
        sy = int(WINDOW_HEIGHT * 0.20) + 4 + int(bob)
        surf.blit(shadow, (sx, sy))

        # Main text
        text = self._font_title.render(TITLE.upper(), True, TITLE_COLOR)
        tx = WINDOW_WIDTH // 2 - text.get_width() // 2
        ty = int(WINDOW_HEIGHT * 0.20) + int(bob)
        surf.blit(text, (tx, ty))

        # Subtitle
        sub = self._font_subtitle.render(
            "A Farming Adventure", True, SUBTITLE_COLOR)
        sx2 = WINDOW_WIDTH // 2 - sub.get_width() // 2
        sy2 = ty + text.get_height() + 6
        surf.blit(sub, (sx2, sy2))

    def _draw_menu(self, surf):
        self._menu_rects = []

        menu_top = int(WINDOW_HEIGHT * 0.56)
        spacing  = 64

        for i, label in enumerate(self.MENU_ITEMS):
            selected = (i == self._selected)

            # Animated scale pulse on selected item
            scale = 1.0 + (math.sin(self._t * 3.0) * 0.03 if selected else 0)
            font  = self._font_menu

            color  = MENU_SELECTED if selected else MENU_IDLE
            text   = font.render(label, True, color)
            shadow = font.render(label, True, MENU_SHADOW)

            if selected and scale != 1.0:
                new_w = int(text.get_width() * scale)
                new_h = int(text.get_height() * scale)
                text   = pygame.transform.smoothscale(text,   (new_w, new_h))
                shadow = pygame.transform.smoothscale(shadow, (new_w, new_h))

            cx = WINDOW_WIDTH // 2
            y  = menu_top + i * spacing

            # Draw shadow
            surf.blit(shadow, (cx - shadow.get_width() // 2 + 2, y + 2))
            # Draw text
            surf.blit(text,   (cx - text.get_width()   // 2,     y))

            # Store rect for mouse hit-testing (use un-scaled position)
            font_plain = self._font_menu.render(label, True, MENU_IDLE)
            rect = pygame.Rect(cx - font_plain.get_width() // 2 - 20,
                               y - 4,
                               font_plain.get_width() + 40,
                               font_plain.get_height() + 8)
            self._menu_rects.append(rect)

            # Selection indicator arrow
            if selected:
                arrow = self._font_menu.render(">", True, MENU_SELECTED)
                surf.blit(arrow, (cx - font_plain.get_width() // 2
                                  - arrow.get_width() - 12, y))

    def _draw_hint(self, surf):
        hint = self._font_hint.render(
            "  Arrow keys / mouse to navigate  ·  Enter or click to select  ",
            True, (180, 200, 140))
        hx = WINDOW_WIDTH  // 2 - hint.get_width()  // 2
        hy = WINDOW_HEIGHT - hint.get_height() - 16
        surf.blit(hint, (hx, hy))
