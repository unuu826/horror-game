"""Дэлгэц зурах бүх функц: байшин, тоглогч, мангас, гэрэл, HUD, цэс.

Тоглоомын логик энд байхгүй — зөвхөн зураг зурах.

2.0 хувилбарт:
  * Газрын зураг дэлгэцээс том, камер тоглогчийг дагана.
  * Зөвхөн дэлгэцэнд харагдах хэсгийг зурна (culling).
  * Гэрэл ханаар халхлагдана (туяа тусгах арга).
  * Мангас олон давхаргат процедур дүрсээр зурагдана.
"""

import math
import random

import pygame

from settings import (FONT_NAMES, GOLD, GREEN, GREY, HUD_H, LIGHT_RAYS,
                      LIGHT_STEP, PLAYER_H, PLAYER_W, RED, SCREEN_H,
                      SCREEN_W, STAMINA_MAX, TILE, VIEW_H, VIEW_W, WHITE)

_fonts = {}
_menu_bg = None
_fog = None
_vignette = None
_fear_vignette = None


# ----------------------------------------------------------------------
# Бичиг ба текст
# ----------------------------------------------------------------------
def get_font(size, bold=False):
    key = (size, bold)
    if key not in _fonts:
        try:
            _fonts[key] = pygame.font.SysFont(FONT_NAMES, size, bold=bold)
        except Exception:
            _fonts[key] = pygame.font.Font(None, size)
    return _fonts[key]


def draw_text(surface, text, size, color, center=None, topleft=None,
              bold=False, shadow=None):
    font = get_font(size, bold)
    img = font.render(text, True, color)
    rect = img.get_rect()
    if center is not None:
        rect.center = center
    if topleft is not None:
        rect.topleft = topleft
    if shadow is not None:
        surface.blit(font.render(text, True, shadow), rect.move(2, 3))
    surface.blit(img, rect)
    return rect


def _shift(color, amount):
    return (max(0, min(255, color[0] + amount)),
            max(0, min(255, color[1] + amount)),
            max(0, min(255, color[2] + amount)))


def _to_screen(wx, wy, cam):
    return int(wx - cam[0]), int(wy - cam[1])


def _on_screen(sx, sy, margin=90):
    return -margin <= sx <= VIEW_W + margin and -margin <= sy <= VIEW_H + margin


# ----------------------------------------------------------------------
# Цэс (товчлуур ба хулганаар ажиллана)
# ----------------------------------------------------------------------
class Menu:
    def __init__(self, items, top=380, gap=56, size=28):
        self.items = list(items)      # [(текст, үйлдлийн нэр), ...]
        self.top = top
        self.gap = gap
        self.size = size
        self.selected = 0
        self.rects = []

    def set_items(self, items):
        self.items = list(items)
        self.selected = max(0, min(self.selected, len(self.items) - 1))

    def handle_event(self, event):
        if not self.items:
            return None
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_UP, pygame.K_w):
                self.selected = (self.selected - 1) % len(self.items)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.selected = (self.selected + 1) % len(self.items)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                return self.items[self.selected][1]
        elif event.type == pygame.MOUSEMOTION:
            for i, rect in enumerate(self.rects):
                if rect.collidepoint(event.pos):
                    self.selected = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self.rects):
                if rect.collidepoint(event.pos):
                    self.selected = i
                    return self.items[i][1]
        return None

    def draw(self, surface, color=WHITE, selected_color=GOLD):
        self.rects = []
        for i, (label, _action) in enumerate(self.items):
            cy = self.top + i * self.gap
            chosen = (i == self.selected)
            col = selected_color if chosen else color
            prefix = "> " if chosen else "  "
            draw_text(surface, prefix + label, self.size, col,
                      center=(SCREEN_W // 2, cy), bold=chosen, shadow=(0, 0, 0))
            if chosen:
                pygame.draw.line(surface, col, (SCREEN_W // 2 - 150, cy + 20),
                                 (SCREEN_W // 2 + 150, cy + 20), 1)
            self.rects.append(pygame.Rect(SCREEN_W // 2 - 190, cy - 20, 380, 40))


# ----------------------------------------------------------------------
# ЦЭСНИЙ ДЭВСГЭР (шөнийн байшин)
# ----------------------------------------------------------------------
def get_menu_background():
    """Дэвсгэрийг нэг удаа зурж хадгална (хурдны төлөө)."""
    global _menu_bg
    if _menu_bg is not None:
        return _menu_bg

    surf = pygame.Surface((SCREEN_W, SCREEN_H))
    for y in range(SCREEN_H):
        k = y / SCREEN_H
        surf.fill((int(7 + 14 * k), int(8 + 13 * k), int(16 + 22 * k)),
                  (0, y, SCREEN_W, 1))

    rng = random.Random(4)
    for _ in range(90):
        x = rng.randrange(SCREEN_W)
        y = rng.randrange(0, 360)
        c = rng.randint(90, 170)
        surf.set_at((x, y), (c, c, c))

    # сарны туяа
    for i in range(14, 0, -1):
        pygame.draw.circle(surf, (18 + i * 2, 20 + i * 2, 32 + i * 3),
                           (SCREEN_W - 210, 108), 44 + i * 18)
    pygame.draw.circle(surf, (198, 202, 214), (SCREEN_W - 210, 108), 44)
    pygame.draw.circle(surf, (228, 230, 238), (SCREEN_W - 222, 98), 36)

    # газар
    pygame.draw.rect(surf, (10, 11, 15), (0, 556, SCREEN_W, SCREEN_H - 556))

    # байшин
    house = (16, 15, 22)
    pygame.draw.polygon(surf, house, [(276, 348), (512, 168), (748, 348)])
    pygame.draw.rect(surf, house, (304, 338, 416, 236))
    pygame.draw.rect(surf, house, (648, 206, 40, 110))
    pygame.draw.polygon(surf, (12, 11, 17), [(644, 206), (668, 186), (692, 206)])
    pygame.draw.rect(surf, (12, 11, 16), (266, 570, 512, 26))
    pygame.draw.rect(surf, (13, 12, 18), (476, 472, 72, 102))

    # цонхны хүрээ
    for wx in (350, 452, 606):
        pygame.draw.rect(surf, (24, 22, 32), (wx, 388, 66, 64))
        pygame.draw.rect(surf, (40, 36, 48), (wx, 388, 66, 64), 2)
        pygame.draw.line(surf, (40, 36, 48), (wx + 33, 388), (wx + 33, 452), 2)
    pygame.draw.rect(surf, (24, 22, 32), (480, 480, 64, 94))
    pygame.draw.rect(surf, (40, 36, 48), (480, 480, 64, 94), 2)

    _menu_bg = surf
    return surf


def draw_menu_background(surface, t):
    surface.blit(get_menu_background(), (0, 0))

    # цонхны гэрэл анивчина
    for i, wx in enumerate((350, 452, 606)):
        flick = 0.5 + 0.5 * math.sin(t * 1.6 + i * 2.1)
        flick *= 0.75 + 0.25 * math.sin(t * 11.0 + i)
        col = (int(56 + 46 * flick), int(40 + 32 * flick), int(19 + 15 * flick))
        pygame.draw.rect(surface, col, (wx + 5, 393, 56, 54))
        pygame.draw.rect(surface, (24, 22, 32), (wx + 33, 393, 4, 54))
        pygame.draw.rect(surface, (24, 22, 32), (wx + 5, 418, 56, 4))
        pygame.draw.rect(surface, (40, 36, 48), (wx, 388, 66, 64), 2)

    # хааяа цонхны цаанаас харагдах силуэт
    phase = math.sin(t * 0.23)
    if phase > 0.72:
        alpha = int(150 * min(1.0, (phase - 0.72) * 9))
        fig = pygame.Surface((38, 66), pygame.SRCALPHA)
        pygame.draw.ellipse(fig, (8, 7, 10, alpha), (6, 0, 26, 30))
        pygame.draw.polygon(fig, (8, 7, 10, alpha),
                            [(4, 64), (10, 26), (28, 26), (34, 64)])
        surface.blit(fig, (458, 394))

    # намирч байгаа мод
    for k, base_x in enumerate((92, 168, 900, 962)):
        sway = 12 * math.sin(t * 0.8 + k * 1.7)
        pygame.draw.line(surface, (8, 9, 12), (base_x, 620),
                         (base_x + sway * 0.4, 470), 4)
        for j in range(4):
            bx = base_x + sway * (0.5 + j * 0.16)
            by = 540 - j * 26
            pygame.draw.line(surface, (8, 9, 12), (bx, by),
                             (bx + sway - 26 + j * 12, by - 42), 2)

    # манан
    fog = pygame.Surface((SCREEN_W, 180), pygame.SRCALPHA)
    for k in range(4):
        alpha = int(16 + 8 * math.sin(t * 0.6 + k * 1.3))
        x = -200 + k * 300 + 34 * math.sin(t * 0.22 + k)
        pygame.draw.ellipse(fog, (148, 158, 178, alpha), (x, 40, 620, 96))
    surface.blit(fog, (0, 452))


# ----------------------------------------------------------------------
# ГАЗРЫН ЗУРГИЙН ДЭВСГЭР (хана, шал, тавилга) — нэг удаа зурна
# ----------------------------------------------------------------------
WOOD_ROOMS = {"bedroom", "library", "hall"}
TILE_ROOMS = {"kitchen", "bathroom"}
STONE_ROOMS = {"storage", "basement", "boiler", "cellar"}


def _draw_floor(surf, rect, color, kind, rng):
    pygame.draw.rect(surf, color, rect)
    if kind in TILE_ROOMS:
        for gx in range(rect.left, rect.right, 16):
            for gy in range(rect.top, rect.bottom, 16):
                shade = rng.randint(-8, 8)
                pygame.draw.rect(surf, _shift(color, shade), (gx, gy, 16, 16))
                pygame.draw.rect(surf, _shift(color, -22), (gx, gy, 16, 16), 1)
    elif kind in STONE_ROOMS:
        for _ in range(7):
            x = rng.randrange(rect.left, rect.right)
            y = rng.randrange(rect.top, rect.bottom)
            r = rng.randint(1, 3)
            pygame.draw.circle(surf, _shift(color, -12), (x, y), r)
        if rng.random() < 0.22:
            x = rng.randrange(rect.left, rect.right)
            y = rng.randrange(rect.top, rect.bottom)
            pygame.draw.line(surf, _shift(color, -26),
                             (x, y), (x + rng.randint(-9, 9), y + rng.randint(4, 12)), 1)
    else:  # модон шал
        for i in range(0, TILE, 8):
            pygame.draw.line(surf, _shift(color, -10),
                             (rect.left, rect.top + i), (rect.right, rect.top + i), 1)
        if rng.random() < 0.35:
            knot = (rng.randrange(rect.left + 4, rect.right - 4),
                    rng.randrange(rect.top + 4, rect.bottom - 4))
            pygame.draw.ellipse(surf, _shift(color, -18),
                                (knot[0], knot[1], rng.randint(4, 8), 3))
    # хил
    pygame.draw.line(surf, _shift(color, -18),
                     (rect.left, rect.top), (rect.left, rect.bottom))
    pygame.draw.line(surf, _shift(color, -12),
                     (rect.left, rect.top), (rect.right, rect.top))


def _draw_wall(surf, level, tx, ty, rect, theme):
    rng = random.Random(tx * 131 + ty * 17 + level.index)
    base = theme["wall"]
    pygame.draw.rect(surf, base, rect)

    # тоос/толбо
    for _ in range(2):
        x = rng.randrange(rect.left + 2, rect.right - 2)
        y = rng.randrange(rect.top + 2, rect.bottom - 2)
        pygame.draw.circle(surf, _shift(base, rng.randint(-10, 8)), (x, y),
                           rng.randint(1, 3))

    below = level.char(tx, ty + 1)
    above = level.char(tx, ty - 1)
    left = level.char(tx - 1, ty)
    right = level.char(tx + 1, ty)

    if below != "#":
        pygame.draw.rect(surf, theme["wall_top"], (rect.left, rect.top, TILE, 8))
        pygame.draw.rect(surf, _shift(base, -16),
                         (rect.left, rect.bottom - 5, TILE, 5))
        pygame.draw.line(surf, _shift(base, -30),
                         (rect.left, rect.bottom - 5),
                         (rect.right, rect.bottom - 5), 1)
    if above != "#":
        pygame.draw.rect(surf, theme["wall_dark"], (rect.left, rect.top, TILE, 5))
    if left != "#":
        pygame.draw.line(surf, _shift(base, -20),
                         (rect.left, rect.top), (rect.left, rect.bottom), 1)
    if right != "#":
        pygame.draw.line(surf, _shift(base, -20),
                         (rect.right - 1, rect.top), (rect.right - 1, rect.bottom), 1)

    # хагархай
    if rng.random() < 0.10:
        x = rng.randrange(rect.left + 4, rect.right - 6)
        y = rng.randrange(rect.top + 5, rect.bottom - 8)
        pygame.draw.lines(surf, _shift(base, -24), False,
                          [(x, y), (x + 3, y + 6), (x + 1, y + 12)], 1)


def _draw_hide_spot(surf, spot, theme):
    rect = pygame.Rect(spot["tx"] * TILE, spot["ty"] * TILE, TILE, TILE)
    kind = spot["kind"]
    if kind == "closet":
        body = rect.inflate(-4, -6)
        pygame.draw.rect(surf, (86, 62, 40), body)
        pygame.draw.rect(surf, (128, 94, 60), body, 2)
        pygame.draw.line(surf, (56, 38, 24), (body.centerx, body.top + 3),
                         (body.centerx, body.bottom - 3), 1)
        pygame.draw.circle(surf, (214, 184, 116), (body.centerx - 4, body.centery), 2)
        pygame.draw.circle(surf, (214, 184, 116), (body.centerx + 4, body.centery), 2)
        pygame.draw.rect(surf, (44, 30, 20), (body.left + 2, body.top + 2,
                                              body.width - 4, 3))
    elif kind == "bed":
        body = rect.inflate(-2, -12)
        pygame.draw.rect(surf, (70, 58, 52), body)
        pygame.draw.rect(surf, (170, 164, 152),
                         (body.left + 3, body.top + 3, body.width - 6, 8))
        pygame.draw.rect(surf, (100, 68, 74),
                         (body.left + 3, body.top + 12, body.width - 6, body.height - 15))
        pygame.draw.rect(surf, (128, 92, 96),
                         (body.left + 3, body.top + 12, body.width - 6, 3))
        pygame.draw.rect(surf, (52, 42, 38), body, 1)
    elif kind == "tub":
        body = rect.inflate(-4, -10)
        pygame.draw.ellipse(surf, (176, 180, 184), body)
        pygame.draw.ellipse(surf, (126, 132, 138), body, 2)
        pygame.draw.ellipse(surf, (86, 92, 98), body.inflate(-8, -8))
    else:  # crate
        body = rect.inflate(-6, -6)
        pygame.draw.rect(surf, (104, 78, 48), body)
        pygame.draw.rect(surf, (138, 104, 64), body, 2)
        pygame.draw.line(surf, (72, 52, 30), body.topleft, body.bottomright, 2)
        pygame.draw.line(surf, (72, 52, 30), body.topright, body.bottomleft, 2)


FURNITURE_DRAW = {
    "table": lambda s, r: (pygame.draw.rect(s, (96, 68, 44), r.inflate(-4, -10)),
                           pygame.draw.rect(s, (128, 94, 60), r.inflate(-4, -10), 2),
                           pygame.draw.rect(s, (64, 44, 26), (r.left + 5, r.bottom - 8, 4, 7)),
                           pygame.draw.rect(s, (64, 44, 26), (r.right - 9, r.bottom - 8, 4, 7))),
    "chair": lambda s, r: (pygame.draw.rect(s, (82, 58, 40), r.inflate(-14, -16)),
                           pygame.draw.rect(s, (54, 36, 24), (r.left + 12, r.top + 8, 8, 5))),
    "rug": lambda s, r: (pygame.draw.ellipse(s, (78, 54, 58), r.inflate(-2, -8)),
                         pygame.draw.ellipse(s, (104, 72, 76), r.inflate(-10, -14), 1)),
    "shelf": lambda s, r: (pygame.draw.rect(s, (76, 52, 34), r.inflate(-8, -8)),
                           pygame.draw.rect(s, (44, 28, 18), r.inflate(-8, -8), 2),
                           pygame.draw.line(s, (44, 28, 18), (r.left + 8, r.centery),
                                            (r.right - 8, r.centery), 2)),
    "crate": lambda s, r: (pygame.draw.rect(s, (100, 76, 46), r.inflate(-9, -9)),
                           pygame.draw.rect(s, (134, 102, 62), r.inflate(-9, -9), 2)),
    "barrel": lambda s, r: (pygame.draw.ellipse(s, (92, 70, 44), r.inflate(-10, -8)),
                            pygame.draw.ellipse(s, (60, 44, 26), r.inflate(-10, -8), 2)),
    "counter": lambda s, r: (pygame.draw.rect(s, (108, 104, 96), r.inflate(-3, -12)),
                             pygame.draw.rect(s, (70, 68, 64), r.inflate(-3, -12), 2)),
    "sink": lambda s, r: (pygame.draw.ellipse(s, (186, 190, 194), r.inflate(-10, -12)),
                          pygame.draw.ellipse(s, (120, 126, 130), r.inflate(-10, -12), 2)),
    "pipe": lambda s, r: (pygame.draw.line(s, (96, 100, 106), (r.left + 4, r.centery),
                                           (r.right - 4, r.centery), 5),
                          pygame.draw.line(s, (70, 74, 80), (r.left + 4, r.centery),
                                           (r.right - 4, r.centery), 2)),
}


def build_level_surface(level):
    """Байшинг нэг удаа зурж level.static-д хадгална."""
    surf = pygame.Surface((level.pixel_width(), level.pixel_height()))
    theme = level.theme
    surf.fill(theme["wall"])
    rng = random.Random(level.seed)

    kind_at = {}
    for room in level.rooms:
        rect = room["rect"]
        for y in range(rect.top, rect.bottom):
            for x in range(rect.left, rect.right):
                kind_at[(x, y)] = room["kind"]

    for (tx, ty) in level.walkable_tiles():
        rect = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
        kind = kind_at.get((tx, ty), "hall")
        base = theme["floors"].get(kind, theme["floors"]["hall"])
        _draw_floor(surf, rect, base, kind, rng)

    for ty in range(level.height):
        for tx in range(level.width):
            if level.char(tx, ty) != "#":
                continue
            rect = pygame.Rect(tx * TILE, ty * TILE, TILE, TILE)
            _draw_wall(surf, level, tx, ty, rect, theme)

    for spot in level.hide_spots:
        _draw_hide_spot(surf, spot, theme)

    for item in level.furniture:
        rect = pygame.Rect(item["tx"] * TILE, item["ty"] * TILE, TILE, TILE)
        draw = FURNITURE_DRAW.get(item["kind"])
        if draw:
            draw(surf, rect)

    for lamp in level.lamps:
        rect = pygame.Rect(lamp["tx"] * TILE, lamp["ty"] * TILE, TILE, TILE)
        glow = pygame.Surface((96, 96), pygame.SRCALPHA)
        pygame.draw.circle(glow, (250, 208, 130, 22), (48, 48), 44)
        pygame.draw.circle(glow, (250, 214, 150, 30), (48, 48), 24)
        surf.blit(glow, (rect.centerx - 48, rect.centery - 48))
        pygame.draw.line(surf, (60, 56, 52), (rect.centerx, rect.centery),
                         (rect.centerx, rect.top + 6), 2)
        pygame.draw.circle(surf, (232, 206, 148), (rect.centerx, rect.top + 7), 4)

    for window in level.windows:
        rect = pygame.Rect(window["tx"] * TILE, window["ty"] * TILE, TILE, TILE)
        frame = rect.inflate(-8, -8)
        pygame.draw.rect(surf, (30, 34, 46), frame)
        pygame.draw.rect(surf, (16, 18, 26), frame, 2)
        pygame.draw.line(surf, (16, 18, 26), (frame.centerx, frame.top),
                         (frame.centerx, frame.bottom), 1)
        pygame.draw.line(surf, (16, 18, 26), (frame.left, frame.centery),
                         (frame.right, frame.centery), 1)
        pygame.draw.line(surf, (70, 86, 110), (frame.left + 2, frame.bottom - 2),
                         (frame.right - 6, frame.top + 4), 1)

    level.static = surf
    return surf


# ----------------------------------------------------------------------
# ХААЛГА, ЭД ЗҮЙЛ, БАГАЖ
# ----------------------------------------------------------------------
def draw_doors(surface, level, cam, player=None):
    pal = level.palette
    ready = bool(player is not None and level.exit_ready(player))
    for door in level.doors.values():
        rect = pygame.Rect(door.tx * TILE - cam[0], door.ty * TILE - cam[1],
                           TILE, TILE)
        if not _on_screen(rect.centerx, rect.centery, 48):
            continue
        if door.is_exit:
            pygame.draw.rect(surface, (74, 64, 54), rect)
            pygame.draw.rect(surface, (116, 100, 82), rect.inflate(-4, -4), 2)
            lock = GOLD if ready else (170, 168, 160)
            pygame.draw.circle(surface, lock, rect.center, 5, 1)
            pygame.draw.rect(surface, lock, (rect.centerx - 1, rect.centery, 3, 6))
            continue

        frame = _shift(pal["door"], -40)
        pygame.draw.rect(surface, frame, rect)
        if door.open or door.anim > 0.9:
            continue

        leaf_h = int(TILE * (1.0 - door.anim))
        if door.anim < 0.05:
            leaf_h = TILE
        leaf = pygame.Rect(rect.left + 1, rect.top + (TILE - leaf_h) // 2,
                           TILE - 2, leaf_h)
        color = pal["door"]
        if door.kind == "key":
            color = (96, 72, 54)
        elif door.kind == "power":
            color = (70, 78, 92)
        pygame.draw.rect(surface, color, leaf)
        pygame.draw.rect(surface, _shift(color, 26), leaf, 2)
        if door.kind == "key":
            pygame.draw.circle(surface, GREY, (rect.centerx, rect.centery), 3)
        elif door.kind == "power":
            pygame.draw.rect(surface, RED, (rect.centerx - 2, rect.centery - 3, 4, 6))


def draw_items(surface, level, t, cam):
    pulse = 0.5 + 0.5 * math.sin(t * 2.6)
    for item in level.items:
        if item["taken"]:
            continue
        cx, cy = level.tile_center(item["tx"], item["ty"])
        sx, sy = _to_screen(cx, cy, cam)
        if not _on_screen(sx, sy, 40):
            continue

        glow = pygame.Surface((64, 64), pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 214, 120, int(20 + 30 * pulse)), (32, 32), 26)
        pygame.draw.circle(glow, (255, 226, 150, int(38 + 40 * pulse)), (32, 32), 14)
        surface.blit(glow, (sx - 32, sy - 32))

        kind = item["kind"]
        if kind in ("key", "final"):
            gold = (236, 202, 108) if kind == "final" else (206, 184, 128)
            pygame.draw.circle(surface, gold, (sx - 4, sy - 4), 5, 2)
            pygame.draw.line(surface, gold, (sx - 1, sy), (sx + 7, sy + 7), 2)
            pygame.draw.line(surface, gold, (sx + 5, sy + 3), (sx + 8, sy + 6), 2)
        elif kind == "fuse":
            body = pygame.Rect(0, 0, 10, 15)
            body.center = (sx, sy)
            pygame.draw.rect(surface, (198, 190, 170), body)
            pygame.draw.rect(surface, (120, 112, 96), body, 1)
            pygame.draw.line(surface, (150, 140, 120), (sx, sy - 4), (sx, sy + 4), 1)
        elif kind == "code":
            paper = pygame.Rect(0, 0, 11, 14)
            paper.center = (sx, sy)
            pygame.draw.rect(surface, (214, 210, 194), paper)
            pygame.draw.rect(surface, (120, 116, 104), paper, 1)
            for i in range(3):
                pygame.draw.line(surface, (110, 106, 96),
                                 (paper.left + 2, paper.top + 4 + i * 3),
                                 (paper.right - 3, paper.top + 4 + i * 3), 1)
        else:  # memory / trinket
            col = (186, 160, 210)
            pygame.draw.circle(surface, col, (sx, sy), 5, 2)
            pygame.draw.circle(surface, (240, 230, 250), (sx, sy), 2)


def draw_devices(surface, level, t, cam):
    for device in level.devices:
        cx, cy = level.tile_center(device["tx"], device["ty"])
        sx, sy = _to_screen(cx, cy, cam)
        if not _on_screen(sx, sy, 48):
            continue
        rect = pygame.Rect(0, 0, 22, 24)
        rect.center = (sx, sy)

        if device["kind"] == "panel":
            pygame.draw.rect(surface, (56, 60, 68), rect)
            pygame.draw.rect(surface, (88, 92, 100), rect, 2)
            for i in range(3):
                pygame.draw.rect(surface, (30, 32, 38),
                                 (rect.left + 4, rect.top + 5 + i * 6, 6, 4))
            on = level.power_on
            pygame.draw.circle(surface, GREEN if on else RED,
                               (rect.right - 6, rect.top + 6), 2)
            if on:
                glow = pygame.Surface((40, 40), pygame.SRCALPHA)
                pygame.draw.circle(glow, (120, 220, 150, int(20 + 18 * math.sin(t * 7))),
                                   (20, 20), 16)
                surface.blit(glow, (sx - 20, sy - 20))
        else:  # safe
            pygame.draw.rect(surface, (64, 66, 72), rect)
            pygame.draw.rect(surface, (96, 98, 104), rect, 2)
            used = device["used"]
            pygame.draw.circle(surface, (150, 148, 140), (rect.centerx, rect.centery), 6, 1)
            pygame.draw.line(surface, (150, 148, 140),
                             (rect.centerx, rect.centery),
                             (rect.centerx + 4, rect.centery - 4), 1)
            if used:
                pygame.draw.rect(surface, (20, 20, 24),
                                 (rect.left + 2, rect.top + 3, 9, rect.height - 6))
                pygame.draw.line(surface, (210, 190, 120), (rect.centerx + 5, rect.centery - 3),
                                 (rect.centerx + 8, rect.centery + 3), 2)


def draw_hide_highlight(surface, level, player, cam):
    if player.hidden:
        return
    for spot in level.hide_spots:
        cx, cy = level.tile_center(spot["tx"], spot["ty"])
        if math.hypot(cx - player.x, cy - player.y) >= 62:
            continue
        sx, sy = _to_screen(cx, cy, cam)
        rect = pygame.Rect(0, 0, TILE, TILE)
        rect.center = (sx, sy)
        pygame.draw.rect(surface, (214, 188, 122), rect.inflate(-2, -2), 1)


# ----------------------------------------------------------------------
# ТОГЛОГЧ
# ----------------------------------------------------------------------
def draw_player(surface, player, t, cam):
    cx, cy = _to_screen(player.x, player.y, cam)
    if not _on_screen(cx, cy):
        return

    layer = pygame.Surface((48, 56), pygame.SRCALPHA)
    ox, oy = 24, 30
    bob = math.sin(player.anim) * 1.6 if player.moving else 0.0
    alpha = 120 if player.hidden else 255

    pygame.draw.ellipse(layer, (0, 0, 0, 90 if not player.hidden else 40),
                        (12, 42, 24, 10))

    # хөл
    swing = math.sin(player.anim) * 4 if player.moving else 0
    pygame.draw.line(layer, (32, 30, 38, alpha), (20, 34), (20 + swing, 46), 3)
    pygame.draw.line(layer, (32, 30, 38, alpha), (28, 34), (28 - swing, 46), 3)

    # пальто
    pygame.draw.polygon(layer, (44, 48, 62, alpha),
                        [(ox - 9, oy + 8 + bob), (ox + 9, oy + 8 + bob),
                         (ox + 7, oy + 22 + bob), (ox - 7, oy + 22 + bob)])
    pygame.draw.polygon(layer, (56, 62, 78, alpha),
                        [(ox - 9, oy + 8 + bob), (ox, oy + 12 + bob),
                         (ox + 9, oy + 8 + bob), (ox + 6, oy + 6 + bob),
                         (ox - 6, oy + 6 + bob)])

    # гар
    pygame.draw.line(layer, (40, 44, 56, alpha),
                     (ox - 8, oy + 11 + bob), (ox - 11, oy + 20 + bob), 3)
    pygame.draw.line(layer, (40, 44, 56, alpha),
                     (ox + 8, oy + 11 + bob), (ox + 11, oy + 20 + bob), 3)

    # толгой
    pygame.draw.circle(layer, (206, 182, 156, alpha), (ox, int(oy - 1 + bob)), 8)
    pygame.draw.circle(layer, (38, 34, 42, alpha), (ox, int(oy - 3 + bob)), 8, 2)

    # нүүрний чиглэл
    dx = dy = 0
    if player.facing == "left":
        dx = -2
    elif player.facing == "right":
        dx = 2
    elif player.facing == "up":
        dy = -1
    elif player.facing == "down":
        dy = 1
    pygame.draw.circle(layer, (28, 26, 32, alpha), (ox - 3 + dx, int(oy + dy + bob)), 1)
    pygame.draw.circle(layer, (28, 26, 32, alpha), (ox + 3 + dx, int(oy + dy + bob)), 1)

    surface.blit(layer, (cx - 24, cy - 30))


# ----------------------------------------------------------------------
# МАНГАС
# ----------------------------------------------------------------------
MONSTER_LOOK = {
    "hunter": {"body": (44, 42, 50), "skin": (196, 188, 176), "eye": (214, 64, 58)},
    "listener": {"body": (52, 50, 58), "skin": (206, 200, 188), "eye": (222, 96, 72)},
    "stalker": {"body": (24, 22, 28), "skin": (150, 146, 142), "eye": (238, 210, 120)},
    "guardian": {"body": (60, 46, 40), "skin": (186, 168, 148), "eye": (220, 120, 60)},
    "nightmare": {"body": (36, 22, 26), "skin": (208, 198, 190), "eye": (238, 48, 48)},
}


def draw_monster(surface, monster, t, cam):
    cx, cy = _to_screen(monster.x, monster.y, cam)
    if not _on_screen(cx, cy, 90):
        return

    look = MONSTER_LOOK.get(monster.kind, MONSTER_LOOK["hunter"])
    chasing = monster.state in ("chase", "stalk")
    sway = math.sin(t * 2.1 + monster.phase) * 2.4 + math.sin(monster.anim) * 1.8
    lean = 5.0 if chasing else 0.0
    height = 58 + (monster.spec["vision"] - 1.0) * 6

    layer = pygame.Surface((80, 96), pygame.SRCALPHA)
    ox, oy = 40, 62

    # сүүдэр
    pygame.draw.ellipse(layer, (0, 0, 0, 110), (24, 76, 32, 12))

    # хөл — урт, нимгэн
    stride = math.sin(monster.anim * 1.4) * 6 if monster.moving else 0
    pygame.draw.line(layer, look["body"], (ox - 5, oy + 8), (ox - 8 + stride, oy + 26), 4)
    pygame.draw.line(layer, look["body"], (ox + 5, oy + 8), (ox + 8 - stride, oy + 26), 4)
    pygame.draw.circle(layer, (18, 16, 20), (ox - 8 + stride, oy + 27), 3)
    pygame.draw.circle(layer, (18, 16, 20), (ox + 8 - stride, oy + 27), 3)

    # бие — өндөр, нарийн
    pygame.draw.polygon(layer, look["body"], [
        (ox - 9 + lean, oy - height + 8), (ox + 9 + lean, oy - height + 8),
        (ox + 12, oy + 10), (ox - 12, oy + 10)])
    pygame.draw.polygon(layer, _shift(look["body"], 14), [
        (ox - 4 + lean, oy - height + 8), (ox + 3 + lean, oy - height + 8),
        (ox + 6, oy + 8), (ox - 6, oy + 8)])

    # урт гар
    arm_swing = math.sin(monster.anim * 1.2 + 1.2) * 5 if monster.moving else 0
    pygame.draw.line(layer, look["body"], (ox - 9 + lean, oy - height + 14),
                     (ox - 16 + arm_swing, oy + 18), 5)
    pygame.draw.line(layer, look["body"], (ox + 9 + lean, oy - height + 14),
                     (ox + 16 - arm_swing, oy + 18), 5)
    pygame.draw.circle(layer, look["skin"], (ox - 16 + arm_swing, oy + 20), 3)
    pygame.draw.circle(layer, look["skin"], (ox + 16 - arm_swing, oy + 20), 3)

    # толгой — бага зэрэг хазайсан
    head_x = ox + lean + sway * 0.6
    head_y = oy - height + 2
    pygame.draw.ellipse(layer, look["skin"], (head_x - 8, head_y - 9, 16, 19))
    pygame.draw.ellipse(layer, _shift(look["skin"], -46),
                        (head_x - 8, head_y - 9, 16, 7))

    # үс
    for i in range(5):
        hx = head_x - 7 + i * 3.5
        pygame.draw.line(layer, (16, 14, 18),
                         (hx, head_y - 7), (hx + sway * 0.5, head_y + 6), 1)

    # нүд — харанхуйд бүдэгхэн гэрэлтэнэ
    eye_col = look["eye"] if chasing else _shift(look["eye"], -40)
    glow = pygame.Surface((36, 24), pygame.SRCALPHA)
    pygame.draw.ellipse(glow, (look["eye"][0], look["eye"][1], look["eye"][2],
                               26 if chasing else 12), (0, 0, 36, 24))
    layer.blit(glow, (int(head_x) - 18, int(head_y) - 4))
    pygame.draw.circle(layer, (20, 16, 18), (int(head_x) - 3, int(head_y)), 2)
    pygame.draw.circle(layer, (20, 16, 18), (int(head_x) + 3, int(head_y)), 2)
    pygame.draw.circle(layer, eye_col, (int(head_x) - 3, int(head_y)), 1)
    pygame.draw.circle(layer, eye_col, (int(head_x) + 3, int(head_y)), 1)

    # ам
    pygame.draw.line(layer, (30, 24, 26),
                     (int(head_x) - 2, int(head_y) + 7),
                     (int(head_x) + 2, int(head_y) + 7), 1)

    if chasing:
        aura = pygame.Surface((110, 110), pygame.SRCALPHA)
        pygame.draw.circle(aura, (150, 24, 24, 26), (55, 55), 44)
        surface.blit(aura, (cx - 55, cy - 55))

    surface.blit(layer, (cx - ox, cy - oy))


# ----------------------------------------------------------------------
# ХАРАНХУЙ, ГЭРЭЛ
# ----------------------------------------------------------------------
def _visibility(level, x, y, radius, cam):
    """Тоглогчийн эргэн тойрны гэрлийн хүрээ (ханаар халхлагдана).

    Гурван давхарга буцаана: гүн (тод), дунд, гадна (бүдэг). Ингэснээр
    гэрлийн зах зөөлөн бүдгэрнэ.
    """
    inner, mid, outer = [], [], []
    rays = LIGHT_RAYS
    step = LIGHT_STEP
    for i in range(rays):
        ang = 2.0 * math.pi * i / rays
        dx = math.cos(ang)
        dy = math.sin(ang)
        dist = 0.0
        hit = radius
        while dist < radius:
            dist += step
            tx = int(x + dx * dist) // TILE
            ty = int(y + dy * dist) // TILE
            if level.blocks_sight(tx, ty):
                hit = max(0.0, dist - step * 0.6)
                break
        for bucket, ratio in ((inner, 0.34), (mid, 0.66)):
            r = min(hit, radius * ratio)
            bucket.append((x + dx * r - cam[0], y + dy * r - cam[1]))
        outer.append((x + dx * hit - cam[0], y + dy * hit - cam[1]))
    return inner, mid, outer


def draw_lighting(surface, level, player, cam, dark, mask, glow, t, fear):
    alpha = level.darkness
    dark.fill((3, 4, 8, alpha))

    cx = player.x - cam[0]
    cy = player.y - cam[1]
    flicker = 1.0 + 0.018 * math.sin(t * 6.3) + 0.05 * fear * math.sin(t * 27.0)
    radius = level.light_radius * flicker

    if player.hidden:
        radius *= 0.4
    inner, mid, outer = _visibility(level, player.x, player.y, radius, cam)

    mask.fill((255, 255, 255, 0))
    if len(outer) > 2:
        pygame.draw.polygon(mask, (95, 95, 95, 95), outer)
        pygame.draw.polygon(mask, (160, 160, 160, 170), mid)
        pygame.draw.polygon(mask, (255, 255, 255, 255), inner)
    dark.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    surface.blit(dark, (0, 0))

    # бүдэг дулаан туяа
    glow.fill((0, 0, 0))
    if len(inner) > 2:
        pygame.draw.polygon(glow, (26, 21, 15), inner)
    surface.blit(glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    # манан доторх гэрлийн ореол
    halo = pygame.Surface((int(radius * 1.2), int(radius * 1.2)), pygame.SRCALPHA)
    hr = halo.get_width() // 2
    pygame.draw.circle(halo, (250, 214, 150, 10), (hr, hr), int(radius * 0.55))
    surface.blit(halo, (int(cx - hr), int(cy - hr)))


def make_fog():
    global _fog
    if _fog is not None:
        return _fog
    surf = pygame.Surface((VIEW_W + 300, VIEW_H), pygame.SRCALPHA)
    rng = random.Random(9)
    for i in range(6):
        x = rng.randrange(0, VIEW_W + 300)
        y = rng.randrange(40, VIEW_H - 40)
        w = rng.randint(340, 620)
        h = rng.randint(120, 240)
        pygame.draw.ellipse(surf, (150, 160, 180, 7), (x, y, w, h))
    _fog = surf
    return surf


def draw_fog(surface, t):
    fog = make_fog()
    offset = int(-(t * 13.0) % 300)
    surface.blit(fog, (offset, 0))
    surface.blit(fog, (offset - 300, 0))


def make_vignette(color=(0, 0, 0)):
    surf = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
    steps = 22
    for i in range(steps):
        alpha = int(150 * (1.0 - i / steps) ** 2)
        if alpha <= 0:
            continue
        pygame.draw.rect(surf, (color[0], color[1], color[2], alpha),
                         (0, 0, VIEW_W, VIEW_H), steps - i)
    return surf


def draw_vignette(surface, fear, t):
    global _vignette, _fear_vignette

    pulse = 0.5 + 0.5 * math.sin(t * (3.0 + 4.0 * fear))
    alpha = int(70 + 110 * fear * pulse)
    if fear > 0.55:
        if _fear_vignette is None:
            _fear_vignette = make_vignette((92, 8, 12))
        surf = _fear_vignette
    else:
        if _vignette is None:
            _vignette = make_vignette((0, 0, 0))
        surf = _vignette
    surf.set_alpha(max(0, min(255, alpha)))
    surface.blit(surf, (0, 0))


def draw_monster_eyes(surface, monster, player, cam):
    """Харанхуйд мангасын нүд бүдэгхэн гэрэлтэнэ."""
    dist = math.hypot(monster.x - player.x, monster.y - player.y)
    if dist > 380:
        return
    alpha = int(92 * max(0.0, 1.0 - dist / 380.0))
    if alpha < 8:
        return
    cx, cy = _to_screen(monster.x, monster.y, cam)
    if not _on_screen(cx, cy, 40):
        return
    look = MONSTER_LOOK.get(monster.kind, MONSTER_LOOK["hunter"])
    height = 58 + (monster.spec["vision"] - 1.0) * 6
    head_y = cy - height + 2
    glow = pygame.Surface((22, 12), pygame.SRCALPHA)
    for ex in (7, 15):
        pygame.draw.ellipse(glow, (look["eye"][0], look["eye"][1], look["eye"][2], alpha),
                            (ex - 2, 4, 5, 4))
    surface.blit(glow, (cx - 11, head_y - 6), special_flags=pygame.BLEND_RGBA_ADD)
    bright = (min(255, look["eye"][0] + 60),
              min(255, look["eye"][1] + 60),
              min(255, look["eye"][2] + 60))
    pygame.draw.circle(surface, bright, (cx - 3, head_y), 1)
    pygame.draw.circle(surface, bright, (cx + 3, head_y), 1)


def draw_prompt(surface, player, text, cam):
    if not text:
        return
    sx, sy = _to_screen(player.x, player.y, cam)
    font = get_font(14, bold=True)
    img = font.render(text, True, (238, 230, 202))
    box = img.get_rect().inflate(14, 7)
    box.center = (sx, sy - 38)
    box.left = max(4, min(box.left, VIEW_W - box.width - 4))
    box.top = max(4, min(box.top, VIEW_H - box.height - 4))
    panel = pygame.Surface(box.size, pygame.SRCALPHA)
    panel.fill((10, 9, 12, 205))
    pygame.draw.rect(panel, (150, 128, 80, 190), panel.get_rect(), 1)
    surface.blit(panel, box.topleft)
    surface.blit(img, img.get_rect(center=box.center))


# ----------------------------------------------------------------------
# HUD
# ----------------------------------------------------------------------
def _chip(surface, x, y, text, done):
    font = get_font(13, bold=done)
    img = font.render(text, True, GOLD if done else (150, 146, 140))
    box = img.get_rect()
    box.topleft = (x, y)
    pygame.draw.rect(surface, (10, 9, 12), box.inflate(10, 5))
    pygame.draw.rect(surface, (70, 62, 52), box.inflate(10, 5), 1)
    surface.blit(img, box)
    return box.width + 8


def draw_hud(surface, level, player, fear):
    pygame.draw.rect(surface, (16, 15, 19), (0, 0, SCREEN_W, HUD_H))
    pygame.draw.line(surface, (46, 40, 46), (0, HUD_H - 2), (SCREEN_W, HUD_H - 2), 2)

    draw_text(surface, "LEVEL %d  —  %s" % (level.index + 1, level.name),
              19, GOLD, topleft=(16, 8), bold=True)

    draw_text(surface, level.objective(player), 14, (196, 190, 176),
              topleft=(16, 28))

    # Тэсвэрийн хэмжүүр
    bar = pygame.Rect(16, HUD_H - 12, 170, 6)
    pygame.draw.rect(surface, (30, 28, 32), bar)
    ratio = max(0.0, min(1.0, player.stamina / STAMINA_MAX))
    if ratio > 0.5:
        color = GREEN
    elif ratio > 0.25:
        color = (222, 186, 90)
    else:
        color = RED
    pygame.draw.rect(surface, color, (bar.left, bar.top, int(bar.width * ratio), bar.height))
    pygame.draw.rect(surface, (78, 72, 70), bar, 1)
    label = "STAMINA"
    if player.exhausted:
        label = "EXHAUSTED"
    draw_text(surface, label, 11, (150, 146, 138), topleft=(192, HUD_H - 18))

    # Багаж
    x = SCREEN_W - 16
    count = len(player.inventory)
    font = get_font(12)
    shown = player.inventory[-4:]
    for name in reversed(shown):
        img = font.render(name if len(name) <= 14 else name[:13] + ".", True,
                          (206, 196, 172))
        x -= img.get_width() + 12
        pygame.draw.rect(surface, (10, 9, 12),
                         (x - 5, 27, img.get_width() + 10, img.get_height() + 5))
        pygame.draw.rect(surface, (66, 58, 48),
                         (x - 5, 27, img.get_width() + 10, img.get_height() + 5), 1)
        surface.blit(img, (x, 29))
    if count > len(shown):
        draw_text(surface, "+%d" % (count - len(shown)), 12, (150, 146, 138),
                  topleft=(x - 30, 30))
    draw_text(surface, "ESC PAUSE", 12, GREY, topleft=(SCREEN_W - 92, 8))


def draw_message(surface, text, timer):
    if not text or timer <= 0:
        return
    alpha = max(0.0, min(1.0, timer))
    font = get_font(17)
    img = font.render(text, True, WHITE)
    box = img.get_rect().inflate(30, 16)
    box.center = (SCREEN_W // 2, SCREEN_H - 54)

    panel = pygame.Surface(box.size, pygame.SRCALPHA)
    panel.fill((10, 9, 12, int(210 * alpha)))
    pygame.draw.rect(panel, (198, 168, 108, int(180 * alpha)), panel.get_rect(), 1)
    surface.blit(panel, box.topleft)
    img.set_alpha(int(255 * alpha))
    surface.blit(img, img.get_rect(center=box.center))


# ----------------------------------------------------------------------
# JUMPSCARE
# ----------------------------------------------------------------------
def draw_jumpscare(surface, progress, kind, intensity=1.0, fill=True):
    """Мангасын нүүр харанхуйгаас гарч, дэлгэц рүү огцом томорно.

    Зөвхөн гэрэл, сүүдэр, нүүрний хувирлаар айдас төрүүлнэ — цус,
    гэмтлийн дүрслэл байхгүй.
    """
    if fill:
        surface.fill((0, 0, 0))
    p = max(0.0, min(1.0, progress))
    look = MONSTER_LOOK.get(kind, MONSTER_LOOK["hunter"])

    scale = 0.35 + 3.0 * (p ** 0.52)
    shake = 18.0 * p * intensity
    cx = SCREEN_W // 2 + int(random.uniform(-shake, shake))
    cy = SCREEN_H // 2 + int(random.uniform(-shake, shake))

    # арын бүдэг улаавтар гэрэл
    glow = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
    for i in range(7, 0, -1):
        pygame.draw.circle(glow, (100, 18, 20, 5), (cx, cy), int(120 * scale) + i * 42)
    surface.blit(glow, (0, 0))

    w = max(12, int(300 * scale))
    h = max(16, int(330 * scale))

    def P(nx, ny):
        return (cx + int(nx * w * 0.5), cy + int(ny * h * 0.5))

    # гавлын хэлбэр — дээгүүрээ бөөрөнхий, доошоо нарийссан
    outline = [(-0.36, -0.40), (-0.26, -0.52), (-0.12, -0.58), (0.02, -0.57),
               (0.16, -0.59), (0.29, -0.51), (0.37, -0.38), (0.38, -0.12),
               (0.33, 0.10), (0.26, 0.26), (0.15, 0.40), (0.0, 0.47),
               (-0.14, 0.40), (-0.24, 0.26), (-0.32, 0.08), (-0.37, -0.14)]
    # үс — нүүрний ард, хүрээ мэт унана
    for i in range(12):
        hx = cx + int((i / 11.0 - 0.5) * w * 0.95)
        top = cy - int(h * 0.31)
        length = int(h * (0.16 + 0.12 * (i % 3)))
        pygame.draw.line(surface, (8, 7, 10), (hx, top - int(h * 0.10)),
                         (hx + int(math.sin(i * 1.9) * w * 0.10), top + length),
                         max(3, int(5 * scale)))

    skin = _shift(look["skin"], -28)
    face_pts = [P(x, y) for x, y in outline]
    pygame.draw.polygon(surface, skin, face_pts)
    pygame.draw.polygon(surface, _shift(skin, -60), face_pts,
                        max(1, int(2 * scale)))

    # сүүдэр: зүүн хацар, доод эрүү, нүдний доор
    shadow = pygame.Surface((w, h), pygame.SRCALPHA)
    sw, sh = shadow.get_size()
    pygame.draw.ellipse(shadow, (6, 6, 8, 165), (int(sw * 0.02), int(sh * 0.22),
                                                 int(sw * 0.26), int(sh * 0.54)))
    pygame.draw.ellipse(shadow, (6, 6, 8, 130), (int(sw * 0.72), int(sh * 0.24),
                                                 int(sw * 0.26), int(sh * 0.50)))
    pygame.draw.ellipse(shadow, (6, 6, 8, 110), (int(sw * 0.24), int(sh * 0.62),
                                                  int(sw * 0.52), int(sh * 0.30)))
    pygame.draw.ellipse(shadow, (6, 6, 8, 150), (int(sw * 0.24), int(sh * 0.03),
                                                  int(sw * 0.52), int(sh * 0.14)))
    surface.blit(shadow, (cx - w // 2, cy - h // 2))

    # нүдний хонхорхой
    for sign in (-1, 1):
        ex, ey = P(sign * 0.17, -0.13)
        ew = int(w * 0.135)
        eh = int(h * 0.085)
        socket = pygame.Rect(0, 0, ew, eh)
        socket.center = (ex, ey)
        pygame.draw.ellipse(surface, (7, 6, 8), socket)
        inner = pygame.Rect(0, 0, int(ew * 0.62), int(eh * 0.70))
        inner.center = (ex, ey + 2)
        pygame.draw.ellipse(surface, (18, 7, 8), inner)
        pupil = max(2, int(eh * 0.22))
        pygame.draw.circle(surface, look["eye"], (ex, ey + 2), pupil)
        pygame.draw.circle(surface, (255, 236, 214), (ex, ey + 2), max(1, pupil // 2))
        pygame.draw.line(surface, (20, 18, 22), (ex, ey + eh // 2),
                         (ex - sign * int(w * 0.015), ey + int(h * 0.10)),
                         max(1, int(2 * scale)))

    # хамар
    pygame.draw.polygon(surface, (26, 22, 24),
                        [P(-0.045, 0.0), P(0.045, 0.0), P(0.0, 0.115)])

    # ам — өргөн, гүнзгий хөндий
    mouth = pygame.Rect(0, 0, int(w * 0.18), int(h * 0.105))
    mouth.center = P(0.0, 0.31)
    pygame.draw.ellipse(surface, (4, 3, 5), mouth)
    inner = mouth.inflate(-int(mouth.width * 0.16), -int(mouth.height * 0.34))
    inner.centery += max(1, int(mouth.height * 0.10))
    pygame.draw.ellipse(surface, (14, 6, 8), inner)
    teeth = 6
    th = max(3, int(mouth.height * 0.26))
    for i in range(teeth):
        tx = mouth.left + int(mouth.width * (i + 0.5) / teeth)
        half = max(2, int(mouth.width * 0.05))
        pygame.draw.polygon(surface, (176, 168, 154), [
            (tx - half, mouth.top + 4), (tx + half, mouth.top + 4),
            (tx, mouth.top + 4 + th)])
    for i in range(5):
        tx = mouth.left + int(mouth.width * (i + 0.6) / 5.2)
        half = max(2, int(mouth.width * 0.045))
        pygame.draw.polygon(surface, (158, 150, 138), [
            (tx - half, mouth.bottom - 4), (tx + half, mouth.bottom - 4),
            (tx, mouth.bottom - 4 - th)])

    # бүдэг хөндлөн зураас (хуучин кино)
    if scale > 0.7:
        lines = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        for y in range(0, SCREEN_H, 7):
            pygame.draw.line(lines, (0, 0, 0, 46), (0, y), (SCREEN_W, y), 1)
        surface.blit(lines, (0, 0))

    # харанхуй болох
    if p > 0.78:
        fade = int(255 * (p - 0.78) / 0.22)
        black = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        black.fill((0, 0, 0, fade))
        surface.blit(black, (0, 0))
