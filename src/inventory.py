import json
import os
import pygame
from config import *


# ─────────────────────────────────────────────────────────────────────────────
# Item registry (loaded once from data/items.json)
# ─────────────────────────────────────────────────────────────────────────────

_REGISTRY: dict = {}


def get_registry() -> dict:
    global _REGISTRY
    if not _REGISTRY:
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(project_root, "data", "items.json")
        try:
            with open(path, "r") as f:
                data = json.load(f)
            _REGISTRY = {item["id"]: item for item in data["items"]}
        except Exception as e:
            print(f"Warning: Could not load items.json: {e}")
    return _REGISTRY


# ─────────────────────────────────────────────────────────────────────────────
# Inventory data model
# ─────────────────────────────────────────────────────────────────────────────

class Inventory:
    MAX_SLOTS = 30

    def __init__(self):
        # Each element is either None or {"id": str, "qty": int}
        self.slots = [None] * self.MAX_SLOTS

    def add_item(self, item_id: str, qty: int = 1) -> bool:
        """Add qty of item_id. Returns True if all fitted, False if inventory full."""
        registry = get_registry()
        max_stack = registry.get(item_id, {}).get("max_stack", 99)

        # Fill existing stacks first
        for slot in self.slots:
            if slot and slot["id"] == item_id:
                space = max_stack - slot["qty"]
                add = min(qty, space)
                slot["qty"] += add
                qty -= add
                if qty <= 0:
                    return True

        # Open new slots
        for i, slot in enumerate(self.slots):
            if slot is None and qty > 0:
                add = min(qty, max_stack)
                self.slots[i] = {"id": item_id, "qty": add}
                qty -= add
                if qty <= 0:
                    return True

        return qty <= 0

    def remove_item(self, item_id: str, qty: int = 1) -> bool:
        """Remove qty of item_id. Returns True if all removed."""
        for i, slot in enumerate(self.slots):
            if slot and slot["id"] == item_id:
                remove = min(qty, slot["qty"])
                slot["qty"] -= remove
                qty -= remove
                if slot["qty"] <= 0:
                    self.slots[i] = None
                if qty <= 0:
                    return True
        return qty <= 0

    def count(self, item_id: str) -> int:
        return sum(s["qty"] for s in self.slots if s and s["id"] == item_id)


# ─────────────────────────────────────────────────────────────────────────────
# Inventory screen overlay
# ─────────────────────────────────────────────────────────────────────────────

class InventoryScreen:
    COLS       = 6
    ROWS       = 5
    SLOT_SIZE  = 64
    SLOT_PAD   = 8
    CATEGORIES = ["All", "Seeds", "Crops", "Tools", "Food", "Materials", "Fish"]

    def __init__(self, screen: pygame.Surface):
        self.screen       = screen
        self.visible      = False
        self.selected     = 0          # index into filtered list
        self.active_tab   = "All"
        self._tab_rects   : dict = {}
        self._slot_rects  : dict = {}

        self.font_sm  = pygame.font.Font(None, 22)
        self.font_md  = pygame.font.Font(None, 28)
        self.font_lg  = pygame.font.Font(None, 40)

    # ── public ───────────────────────────────────────────────────────────────

    def toggle(self):
        self.visible = not self.visible

    def handle_event(self, event: pygame.event.Event, inventory: Inventory):
        if not self.visible:
            return
        if event.type == pygame.KEYDOWN:
            # K_i, K_TAB, K_ESCAPE are handled by game.py — don't double-process here
            if event.key == pygame.K_ESCAPE:
                self.visible = False
                return
            max_idx = inventory.MAX_SLOTS - 1
            if event.key == pygame.K_LEFT:
                self.selected = max(0, self.selected - 1)
            elif event.key == pygame.K_RIGHT:
                self.selected = min(max_idx, self.selected + 1)
            elif event.key == pygame.K_UP:
                self.selected = max(0, self.selected - self.COLS)
            elif event.key == pygame.K_DOWN:
                self.selected = min(max_idx, self.selected + self.COLS)

        elif event.type == pygame.MOUSEBUTTONDOWN:
            for tab, rect in self._tab_rects.items():
                if rect.collidepoint(event.pos):
                    self.active_tab = tab
                    self.selected   = 0
                    return
            for idx, rect in self._slot_rects.items():
                if rect.collidepoint(event.pos):
                    self.selected = idx
                    return

    def draw(self, inventory: Inventory):
        if not self.visible:
            return
        registry = get_registry()

        # ── dim background ────────────────────────────────────────────────
        overlay = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 170))
        self.screen.blit(overlay, (0, 0))

        # ── main panel ───────────────────────────────────────────────────
        pw, ph = 900, 580
        px = (WINDOW_WIDTH  - pw) // 2
        py = (WINDOW_HEIGHT - ph) // 2
        self._panel(px, py, pw, ph, (28, 18, 8, 248), UI_HOTBAR_BORDER_OFF, radius=14)

        # title
        self.screen.blit(self.font_lg.render("Inventory", True, UI_COIN_COLOR),
                         (px + 24, py + 18))
        self.screen.blit(self.font_sm.render("[I] Close", True, (160, 120, 60)),
                         (px + pw - 90, py + 22))
        pygame.draw.line(self.screen, UI_HOTBAR_BORDER_OFF,
                         (px + 14, py + 56), (px + pw - 14, py + 56), 1)

        # ── tabs (left column) ────────────────────────────────────────────
        tab_x  = px + 14
        tab_y0 = py + 70
        tab_w, tab_h = 108, 36
        self._tab_rects = {}
        for i, tab in enumerate(self.CATEGORIES):
            ty     = tab_y0 + i * (tab_h + 6)
            active = tab == self.active_tab
            bg     = UI_HOTBAR_ACTIVE   if active else UI_HOTBAR_INACTIVE
            bdr    = UI_HOTBAR_BORDER_ON if active else UI_HOTBAR_BORDER_OFF
            self._panel(tab_x, ty, tab_w, tab_h, (*bg[:3], 230), bdr, radius=6, border=1)
            lbl = self.font_sm.render(tab, True,
                                      COLOR_WHITE if active else (160, 120, 60))
            self.screen.blit(lbl, (tab_x + 10, ty + 10))
            self._tab_rects[tab] = pygame.Rect(tab_x, ty, tab_w, tab_h)

        # ── item grid ─────────────────────────────────────────────────────
        grid_x = px + 136
        grid_y = py + 70
        slot_s = self.SLOT_SIZE
        pad    = self.SLOT_PAD
        filtered  = self._filtered_slots(inventory, registry)
        self._slot_rects = {}

        for i in range(self.ROWS * self.COLS):
            col_i = i % self.COLS
            row_i = i // self.COLS
            sx = grid_x + col_i * (slot_s + pad)
            sy = grid_y + row_i * (slot_s + pad)
            rect = pygame.Rect(sx, sy, slot_s, slot_s)
            self._slot_rects[i] = rect

            active = i == self.selected
            bg  = UI_HOTBAR_ACTIVE   if active else (45, 30, 12)
            bdr = UI_HOTBAR_BORDER_ON if active else UI_HOTBAR_BORDER_OFF
            self._panel(sx, sy, slot_s, slot_s, (*bg[:3], 220), bdr,
                        radius=6, border=2 if active else 1)

            entry = filtered[i] if i < len(filtered) else None
            if entry:
                item_def  = registry.get(entry["id"], {})
                icon_col  = tuple(item_def.get("icon_color", [140, 100, 50]))
                icon_rect = pygame.Rect(sx + 8, sy + 6, slot_s - 16, slot_s - 22)
                pygame.draw.rect(self.screen, icon_col, icon_rect, border_radius=4)
                letter = self.font_md.render(
                    item_def.get("name", "?")[0].upper(), True, COLOR_WHITE)
                self.screen.blit(letter,
                    (sx + slot_s // 2 - letter.get_width() // 2,
                     sy + slot_s // 2 - letter.get_height() // 2 - 4))
                qty_s = self.font_sm.render(str(entry["qty"]), True, UI_COIN_COLOR)
                self.screen.blit(qty_s,
                    (sx + slot_s - qty_s.get_width() - 4, sy + slot_s - 18))

        # ── detail panel (right) ─────────────────────────────────────────
        det_x = grid_x + self.COLS * (slot_s + pad) + 10
        det_y = py + 70
        det_w = pw - (det_x - px) - 14
        det_h = ph - 90
        self._panel(det_x, det_y, det_w, det_h, (20, 12, 4, 230),
                    UI_HOTBAR_BORDER_OFF, radius=10, border=1)

        sel = filtered[self.selected] if self.selected < len(filtered) else None
        if sel:
            item_def = registry.get(sel["id"], {})
            icon_col = tuple(item_def.get("icon_color", [140, 100, 50]))

            # large icon
            pygame.draw.rect(self.screen, icon_col,
                             (det_x + 12, det_y + 12, 52, 52), border_radius=8)
            big_l = self.font_lg.render(
                item_def.get("name", "?")[0].upper(), True, COLOR_WHITE)
            self.screen.blit(big_l, (det_x + 12 + 26 - big_l.get_width() // 2,
                                     det_y + 16))

            # name & category
            self.screen.blit(
                self.font_md.render(item_def.get("name", ""), True, UI_COIN_COLOR),
                (det_x + 72, det_y + 14))
            self.screen.blit(
                self.font_sm.render(
                    item_def.get("category", "").capitalize(), True, (180, 140, 80)),
                (det_x + 72, det_y + 40))

            # qty
            self.screen.blit(
                self.font_sm.render(f"In bag: {sel['qty']}", True, COLOR_WHITE),
                (det_x + 12, det_y + 76))

            # description (word-wrapped)
            desc    = item_def.get("description", "")
            wrapped = self._wrap(desc, self.font_sm, det_w - 24)
            for j, line in enumerate(wrapped):
                surf = self.font_sm.render(line, True, (200, 175, 130))
                self.screen.blit(surf, (det_x + 12, det_y + 104 + j * 20))

            # prices
            py_offset = det_y + det_h - 80
            if item_def.get("buy_price") is not None:
                self.screen.blit(
                    self.font_sm.render(
                        f"Buy:  ${item_def['buy_price']}", True, (100, 220, 100)),
                    (det_x + 12, py_offset))
            if item_def.get("sell_price") is not None:
                self.screen.blit(
                    self.font_sm.render(
                        f"Sell: ${item_def['sell_price']}", True, UI_COIN_COLOR),
                    (det_x + 12, py_offset + 24))

            # energy / health restore badges
            extra_y = py_offset + 52
            if item_def.get("energy_restore"):
                self.screen.blit(
                    self.font_sm.render(
                        f"⚡ +{item_def['energy_restore']} Energy",
                        True, UI_ENERGY_COLOR),
                    (det_x + 12, extra_y))
                extra_y += 20
            if item_def.get("health_restore"):
                self.screen.blit(
                    self.font_sm.render(
                        f"❤ +{item_def['health_restore']} Health",
                        True, UI_HEALTH_COLOR),
                    (det_x + 12, extra_y))
        else:
            self.screen.blit(
                self.font_sm.render("Select an item to inspect it.", True, (100, 80, 50)),
                (det_x + 12, det_y + 16))

    # ── helpers ──────────────────────────────────────────────────────────────

    def _panel(self, x, y, w, h, bg_rgba, border_col, radius=8, border=2):
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(surf, bg_rgba, (0, 0, w, h), border_radius=radius)
        self.screen.blit(surf, (x, y))
        pygame.draw.rect(self.screen, border_col, (x, y, w, h), border, border_radius=radius)

    def _filtered_slots(self, inventory: Inventory, registry: dict) -> list:
        result = []
        for slot in inventory.slots:
            if slot is None:
                result.append(None)
                continue
            if self.active_tab == "All":
                result.append(slot)
            else:
                cat = registry.get(slot["id"], {}).get("category", "")
                result.append(slot if cat.lower() == self.active_tab.lower() else None)
        return result

    @staticmethod
    def _wrap(text: str, font: pygame.font.Font, max_w: int) -> list:
        words, lines, current = text.split(), [], ""
        for word in words:
            test = (current + " " + word).strip()
            if font.size(test)[0] <= max_w:
                current = test
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
        return lines
