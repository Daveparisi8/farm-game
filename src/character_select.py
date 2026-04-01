"""
Character creation screen — shown after "New Game" before entering the world.
Player picks an appearance, enters their character name and farm name.
"""

import math
import os
import pygame
from config import WINDOW_WIDTH, WINDOW_HEIGHT

# ── Character presets ───────────────────────────────────────────────────────────
CHARACTER_PRESETS = {
    "Character1": {
        "name": "Farmer One",
        "desc": "Classic farmhand look with\nversatile workwear layers.",
        "tint": None,
    },
    "Character2": {
        "name": "Farmer Two",
        "desc": "A rugged alternate style\nfor long days in the field.",
        "tint": None,
    },
    "Character3": {
        "name": "Farmer Three",
        "desc": "A fresh silhouette to\nstand out on your farm.",
        "tint": None,
    },
}

# ── Colour palette ──────────────────────────────────────────────────────────────
BG_TOP            = (22,  14,   6)
BG_BOTTOM         = (55,  36,  18)
PANEL_FILL        = (38,  26,  14)
PANEL_BORDER      = (175, 145,  85)
DIVIDER_COL       = ( 90,  72,  40)
TITLE_COL         = (255, 248, 190)
TITLE_SHD         = ( 70,  50,  18)
SECTION_COL       = (220, 200, 140)
LABEL_COL         = (190, 172, 115)
TEXT_COL          = (250, 242, 205)
AP_NAME_COL       = (255, 235, 100)
AP_DESC_COL       = (170, 205, 150)
INPUT_BG          = ( 22,  16,   8)
INPUT_ACT_BG      = ( 42,  30,  14)
INPUT_BORDER      = (115,  95,  60)
INPUT_ACT_BORDER  = (215, 185,  85)
BTN_START_FILL    = ( 60, 120,  48)
BTN_START_HOV     = ( 80, 152,  62)
BTN_START_TEXT    = (235, 255, 215)
BTN_BACK_FILL     = ( 72,  58,  34)
BTN_BACK_HOV      = (102,  84,  50)
BTN_BACK_TEXT     = (215, 200, 155)
ARROW_COL         = (195, 165,  78)
ARROW_HOV         = (255, 225, 110)
PREVIEW_BG        = ( 26,  18,   8)
PREVIEW_BORDER    = (115,  96,  52)
HINT_COL          = (140, 125,  85)

MAX_NAME_LEN  = 16
MAX_FARM_LEN  = 20
PREVIEW_SIZE  = 180   # px the sprite preview is rendered at


class CharacterSelectScreen:
    """Name your character, pick an appearance, and name your farm."""

    def __init__(self, screen: pygame.Surface, player):
        self.screen  = screen
        self.player  = player
        self.visible = False
        self.action  = None   # "start" | "back"

        # Form values
        self.player_name     = "Farmer"
        self.farm_name       = "Sunrise Farm"
        self._appearance     = 0
        self._active_field   = None   # "name" | "farm" | None
        self._cursor_vis     = True
        self._cursor_t       = 0.0

        # Animation state for sprite preview
        self._t          = 0.0
        self._anim_frame = 0
        self._anim_t     = 0.0
        self._frame_dur  = 0.18    # seconds per idle frame

        # Fonts
        self._f_title   = self._make_font(54, bold=True)
        self._f_section = self._make_font(28, bold=True)
        self._f_label   = self._make_font(20, bold=False)
        self._f_input   = self._make_font(24, bold=False)
        self._f_body    = self._make_font(18, bold=False)
        self._f_btn     = self._make_font(27, bold=True)
        self._f_arrow   = self._make_font(36, bold=True)
        self._f_hint    = self._make_font(16, bold=False)

        self.appearances = self._discover_appearances()
        self._layout()
        self._apply_appearance_to_preview()

    # ── Public API ──────────────────────────────────────────────────────────────

    def show(self):
        """Make this screen visible and reset its action state."""
        self.visible     = True
        self.action      = None
        self._anim_frame = 0
        self._anim_t     = 0.0
        self._apply_appearance_to_preview()

    @property
    def selected_character_set(self):
        return self.appearances[self._appearance]["character_set"]

    def handle_event(self, event: pygame.event.Event):
        if not self.visible:
            return

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self._handle_click(event.pos)

        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.action  = "back"
                self.visible = False

            elif event.key == pygame.K_TAB:
                # Cycle focus: None → name → farm → None
                if self._active_field is None:
                    self._active_field = "name"
                elif self._active_field == "name":
                    self._active_field = "farm"
                else:
                    self._active_field = None

            elif event.key == pygame.K_RETURN:
                if self._active_field:
                    # Deselect field on Enter
                    self._active_field = None
                else:
                    self._confirm()

            elif event.key in (pygame.K_LEFT, pygame.K_a):
                if self._active_field is None:
                    self._prev_appearance()

            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                if self._active_field is None:
                    self._next_appearance()

            elif self._active_field:
                self._handle_text_input(event)

    def update(self, dt: float):
        """dt in seconds."""
        if not self.visible:
            return

        self._t      += dt
        self._anim_t += dt
        if self._anim_t >= self._frame_dur:
            self._anim_t -= self._frame_dur
            frames = self._idle_frames()
            if frames:
                self._anim_frame = (self._anim_frame + 1) % len(frames)

        # Cursor blink
        self._cursor_t += dt
        if self._cursor_t >= 0.5:
            self._cursor_t  -= 0.5
            self._cursor_vis = not self._cursor_vis

    def draw(self):
        if not self.visible:
            return
        surf  = self.screen
        mouse = pygame.mouse.get_pos()

        self._draw_bg(surf)
        self._draw_panel(surf)
        self._draw_title(surf)
        self._draw_divider(surf)
        self._draw_preview_section(surf, mouse)
        self._draw_input_section(surf, mouse)
        self._draw_buttons(surf, mouse)

    # ── Private: layout ──────────────────────────────────────────────────────────

    def _layout(self):
        pw, ph = 980, 580
        self._panel = pygame.Rect(
            (WINDOW_WIDTH  - pw) // 2,
            (WINDOW_HEIGHT - ph) // 2,
            pw, ph,
        )
        px, py = self._panel.x, self._panel.y

        # Vertical divider splits the panel: left = preview, right = inputs
        self._div_x = px + 410

        # --- Preview side ---
        left_cx  = px + 205
        prev_y   = py + 298
        self._preview_rect = pygame.Rect(
            left_cx - PREVIEW_SIZE // 2,
            prev_y  - PREVIEW_SIZE // 2,
            PREVIEW_SIZE, PREVIEW_SIZE,
        )
        aw = 44
        self._arrow_l = pygame.Rect(px + 10,             prev_y - aw // 2, aw, aw)
        self._arrow_r = pygame.Rect(self._div_x - aw - 10, prev_y - aw // 2, aw, aw)

        # --- Input side ---
        ix = self._div_x + 28
        iw = self._panel.right - ix - 28

        self._name_label_pos = (ix, py + 140)
        self._name_input     = pygame.Rect(ix, py + 165, iw, 42)

        self._farm_label_pos = (ix, py + 238)
        self._farm_input     = pygame.Rect(ix, py + 263, iw, 42)

        btn_w = min(iw, 265)
        bcx   = ix + iw // 2
        self._start_btn = pygame.Rect(bcx - btn_w // 2, py + 366, btn_w, 52)
        self._back_btn  = pygame.Rect(bcx - btn_w // 2, py + 430, btn_w, 40)

    # ── Private: event handling ──────────────────────────────────────────────────

    def _handle_click(self, pos):
        if self._name_input.collidepoint(pos):
            self._active_field = "name"
        elif self._farm_input.collidepoint(pos):
            self._active_field = "farm"
        elif self._arrow_l.collidepoint(pos):
            self._prev_appearance()
        elif self._arrow_r.collidepoint(pos):
            self._next_appearance()
        elif self._start_btn.collidepoint(pos):
            self._confirm()
        elif self._back_btn.collidepoint(pos):
            self.action  = "back"
            self.visible = False
        else:
            self._active_field = None

    def _handle_text_input(self, event):
        field = self._active_field
        current = self.player_name if field == "name" else self.farm_name
        maxlen  = MAX_NAME_LEN    if field == "name" else MAX_FARM_LEN

        if event.key == pygame.K_BACKSPACE:
            new_val = current[:-1]
        elif event.unicode and event.unicode.isprintable() and event.unicode != "\t":
            if len(current) < maxlen:
                new_val = current + event.unicode
            else:
                return
        else:
            return

        if field == "name":
            self.player_name = new_val
        else:
            self.farm_name = new_val

    def _prev_appearance(self):
        self._appearance = (self._appearance - 1) % len(self.appearances)
        self._apply_appearance_to_preview()

    def _next_appearance(self):
        self._appearance = (self._appearance + 1) % len(self.appearances)
        self._apply_appearance_to_preview()

    def _confirm(self):
        if not self.player_name.strip():
            self.player_name = "Farmer"
        if not self.farm_name.strip():
            self.farm_name = "Sunrise Farm"
        self.action  = "start"
        self.visible = False

    # ── Private: sprite helpers ──────────────────────────────────────────────────

    def _idle_frames(self):
        """Return idle-down frame list from the player, or []."""
        af = getattr(self.player, "action_frames", {})
        if "idle" in af:
            return af["idle"].get("down", [])
        return getattr(self.player, "sprite_frames", [])

    def _discover_appearances(self):
        """Discover available CharacterX sprite packs from assets/sprites."""
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sprites_dir = os.path.join(project_root, "assets", "sprites")

        discovered = []
        if os.path.isdir(sprites_dir):
            for name in sorted(os.listdir(sprites_dir)):
                if not name.startswith("Character"):
                    continue
                standard_dir = os.path.join(sprites_dir, name, "standard")
                if os.path.isdir(standard_dir):
                    preset = CHARACTER_PRESETS.get(name, {
                        "name": name,
                        "desc": f"Use the {name} sprite pack\nfor your farmer.",
                        "tint": None,
                    })
                    discovered.append({
                        "character_set": name,
                        "name": preset["name"],
                        "desc": preset["desc"],
                        "tint": preset.get("tint"),
                    })

        if not discovered:
            discovered.append({
                "character_set": "Character1",
                "name": "Farmer",
                "desc": "Default character sprite set.",
                "tint": None,
            })
        return discovered

    def _apply_appearance_to_preview(self):
        """Load selected character set into player so preview reflects actual in-game sprite."""
        if not self.appearances:
            return
        selected = self.appearances[self._appearance]["character_set"]
        self.player.set_character_set(selected)

    def _preview_surface(self) -> pygame.Surface:
        frames = self._idle_frames()
        if frames:
            frame = frames[self._anim_frame % len(frames)].copy()
        else:
            # Fallback coloured silhouette
            frame = pygame.Surface((64, 64), pygame.SRCALPHA)
            pygame.draw.circle(frame, (150, 120, 90, 220), (32, 18), 16)
            pygame.draw.rect(  frame, (120,  95, 70, 220), (14, 34, 36, 30))

        frame = pygame.transform.smoothscale(frame, (PREVIEW_SIZE, PREVIEW_SIZE))

        # Apply optional tint as a semi-transparent overlay
        tint = self.appearances[self._appearance].get("tint")
        if tint:
            overlay = pygame.Surface((PREVIEW_SIZE, PREVIEW_SIZE), pygame.SRCALPHA)
            overlay.fill((*tint, 85))
            frame.blit(overlay, (0, 0))

        return frame

    # ── Private: drawing ─────────────────────────────────────────────────────────

    @staticmethod
    def _make_font(size: int, bold: bool = False) -> pygame.font.Font:
        for name in ("Georgia", "Palatino Linotype", "Book Antiqua",
                     "Times New Roman", "Segoe UI", "Arial"):
            try:
                f = pygame.font.SysFont(name, size, bold=bold)
                if f:
                    return f
            except Exception:
                pass
        return pygame.font.Font(None, size)

    def _draw_bg(self, surf):
        for y in range(WINDOW_HEIGHT):
            t = y / WINDOW_HEIGHT
            r = int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * t)
            g = int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * t)
            b = int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * t)
            pygame.draw.line(surf, (r, g, b), (0, y), (WINDOW_WIDTH, y))

    def _draw_panel(self, surf):
        s = pygame.Surface((self._panel.width, self._panel.height), pygame.SRCALPHA)
        s.fill((*PANEL_FILL, 225))
        surf.blit(s, self._panel.topleft)
        pygame.draw.rect(surf, PANEL_BORDER, self._panel, 2, border_radius=8)

    def _draw_title(self, surf):
        text  = "Create Your Character"
        ty    = self._panel.y + 20
        shadow = self._f_title.render(text, True, TITLE_SHD)
        surf.blit(shadow, (WINDOW_WIDTH // 2 - shadow.get_width() // 2 + 3, ty + 3))
        main = self._f_title.render(text, True, TITLE_COL)
        surf.blit(main,   (WINDOW_WIDTH // 2 - main.get_width()   // 2,     ty))

    def _draw_divider(self, surf):
        top = self._panel.y + 76
        bot = self._panel.bottom - 18
        pygame.draw.line(surf, DIVIDER_COL, (self._div_x, top), (self._div_x, bot), 1)

    # ── Left (appearance) section ────────────────────────────────────────────────

    def _draw_preview_section(self, surf, mouse):
        px, py = self._panel.x, self._panel.y
        left_cx = px + 205

        # Section heading
        lbl = self._f_section.render("Appearance", True, SECTION_COL)
        surf.blit(lbl, (left_cx - lbl.get_width() // 2, py + 80))

        # Sprite preview box
        pygame.draw.rect(surf, PREVIEW_BG,     self._preview_rect)
        pygame.draw.rect(surf, PREVIEW_BORDER, self._preview_rect, 1)
        surf.blit(self._preview_surface(), self._preview_rect.topleft)

        # Navigation arrows with hover
        l_hov = self._arrow_l.collidepoint(mouse)
        r_hov = self._arrow_r.collidepoint(mouse)
        la = self._f_arrow.render("<", True, ARROW_HOV if l_hov else ARROW_COL)
        ra = self._f_arrow.render(">", True, ARROW_HOV if r_hov else ARROW_COL)
        surf.blit(la, la.get_rect(center=self._arrow_l.center))
        surf.blit(ra, ra.get_rect(center=self._arrow_r.center))

        # Dot indicators for each appearance
        n        = len(self.appearances)
        dot_y    = self._preview_rect.bottom + 14
        spacing  = 16
        total_w  = (n - 1) * spacing
        for i in range(n):
            cx    = left_cx - total_w // 2 + i * spacing
            sel   = (i == self._appearance)
            color = ARROW_HOV if sel else DIVIDER_COL
            pygame.draw.circle(surf, color, (cx, dot_y), 5 if sel else 3)

        # Appearance name (with subtle bob)
        ap   = self.appearances[self._appearance]
        bob  = int(math.sin(self._t * 1.8) * 2)
        nm   = self._f_section.render(ap["name"], True, AP_NAME_COL)
        ny   = dot_y + 14 + bob
        surf.blit(nm, (left_cx - nm.get_width() // 2, ny))

        # Description (multi-line, centred)
        dy = ny + nm.get_height() + 8
        for line in ap["desc"].split("\n"):
            dl = self._f_body.render(line, True, AP_DESC_COL)
            surf.blit(dl, (left_cx - dl.get_width() // 2, dy))
            dy += dl.get_height() + 3

    # ── Right (input) section ────────────────────────────────────────────────────

    def _draw_input_section(self, surf, mouse):
        px, py = self._panel.x, self._panel.y
        ix = self._div_x + 28

        # Section heading
        lbl = self._f_section.render("Your Details", True, SECTION_COL)
        surf.blit(lbl, (ix, py + 80))

        # Character name field
        self._draw_input_field(
            surf,
            label     = "Character Name",
            value     = self.player_name,
            rect      = self._name_input,
            label_pos = self._name_label_pos,
            active    = (self._active_field == "name"),
        )

        # Farm name field
        self._draw_input_field(
            surf,
            label     = "Farm Name",
            value     = self.farm_name,
            rect      = self._farm_input,
            label_pos = self._farm_label_pos,
            active    = (self._active_field == "farm"),
        )

        # Keyboard hint at the bottom of this section
        hint = self._f_hint.render(
            "Tab to switch fields  ·  ← → to change appearance  ·  Enter to confirm",
            True, HINT_COL,
        )
        hy = self._panel.bottom - hint.get_height() - 10
        right_section_cx = self._div_x + (self._panel.right - self._div_x) // 2
        surf.blit(hint, (right_section_cx - hint.get_width() // 2, hy))

    def _draw_input_field(self, surf, label, value, rect, label_pos, active):
        # Label
        lbl = self._f_label.render(label, True, LABEL_COL)
        surf.blit(lbl, label_pos)

        # Box
        bg_col  = INPUT_ACT_BG     if active else INPUT_BG
        brd_col = INPUT_ACT_BORDER if active else INPUT_BORDER
        pygame.draw.rect(surf, bg_col,  rect, border_radius=4)
        pygame.draw.rect(surf, brd_col, rect, 2, border_radius=4)

        # Text with blinking cursor
        display = value + ("|" if active and self._cursor_vis else (" " if active else ""))
        txt = self._f_input.render(display, True, TEXT_COL)
        tx  = rect.x + 10
        ty  = rect.y + (rect.height - txt.get_height()) // 2
        # Clip to box width so long input scrolls left
        clip_w = rect.width - 20
        if txt.get_width() > clip_w:
            src = pygame.Rect(txt.get_width() - clip_w, 0, clip_w, txt.get_height())
            surf.blit(txt, (tx, ty), src)
        else:
            surf.blit(txt, (tx, ty))

    # ── Buttons ──────────────────────────────────────────────────────────────────

    def _draw_buttons(self, surf, mouse):
        # Start Adventure!
        s_hov  = self._start_btn.collidepoint(mouse)
        s_fill = BTN_START_HOV if s_hov else BTN_START_FILL
        pygame.draw.rect(surf, s_fill,        self._start_btn, border_radius=6)
        pygame.draw.rect(surf, PANEL_BORDER,  self._start_btn, 2, border_radius=6)
        sl = self._f_btn.render("Start Adventure!", True, BTN_START_TEXT)
        surf.blit(sl, sl.get_rect(center=self._start_btn.center))

        # Back
        b_hov  = self._back_btn.collidepoint(mouse)
        b_fill = BTN_BACK_HOV if b_hov else BTN_BACK_FILL
        pygame.draw.rect(surf, b_fill,       self._back_btn, border_radius=5)
        pygame.draw.rect(surf, DIVIDER_COL,  self._back_btn, 1, border_radius=5)
        bl = self._f_btn.render("← Back", True, BTN_BACK_TEXT)
        surf.blit(bl, bl.get_rect(center=self._back_btn.center))
