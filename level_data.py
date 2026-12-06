"""ESCAPE THE HOUSE 2.0 — байшин үүсгэгч, түвшин, оньсого.

ГАЗРЫН ЗУРАГ ХЭРХЭН ҮҮСДЭГ ВЭ
------------------------------
Түвшин бүрийн байшинг тоглоом эхлэхэд BSP (BSP = модыг хагаслан хуваах)
аргаар шинээр үүсгэдэг:

1. Тэгш өнцөгтийг хагаслан жижиг хэсгүүдэд хуваана (өрөөнүүд).
2. Өрөө бүрийг төвүүдээр нь коридороор холбоно (бүгд холбогдсон байна).
3. Өрөөнүүдийн хананд хаалга гаргана.
4. Хамгийн хол өрөөнд гарах гол хаалгыг тавина.
5. Оньсогын дарааллыг (түлхүүр → FUSE → цахилгаан → сейф → эцсийн
   түлхүүр) зөвхөн нэг замаар нээгддэг хаалганууд дээр байрлуулна.
6. Тоглогч, мангасууд, нуух газрууд, тавилга, гэрлийг байрлуулна.

Иймд 90x60 хэмжээтэй харшийг гараар зурах шаардлагагүй бөгөөд тоглох
бүрд байшин бага зэрэг өөр болно. Бүх өрөө, эд зүйл хүрч болох газраа
байгаа эсэхийг check_game.py алгоритмаар шалгана.

ГАРААР ӨӨРЧЛӨХ
--------------
Доорх LEVEL_CONFIGS дотор түвшин бүрийн хэмжээ, мангасын тоо, хурд,
гэрлийн радиус, харанхуй, оньсогын эд зүйлсийн нэрийг бичсэн.
"""

import random
from collections import deque

import pygame

from settings import TILE

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))

# Нуух газрын төрөл -> газрын зураг дээрх тэмдэгт
HIDE_CHARS = {"closet": "C", "bed": "B", "tub": "T", "crate": "R"}
HIDE_BY_ROOM = {
    "bedroom": ("bed", "closet"),
    "bathroom": ("tub",),
    "library": ("closet",),
    "storage": ("crate", "closet"),
    "kitchen": ("closet",),
    "hall": ("closet", "crate"),
    "basement": ("crate",),
    "boiler": ("crate",),
    "cellar": ("crate", "closet"),
}


# ----------------------------------------------------------------------
# ХААЛГА
# ----------------------------------------------------------------------
class Door:
    """Нэг хаалга.

    kind:
      "door"  — энгийн хаалга (тоглогч ч, мангас ч онгойлгож чадна)
      "key"   — түлхүүртэй хаалга (мангас онгойлгож чадахгүй)
      "power" — цахилгаантай хаалга (FUSE суулгасны дараа нээгдэнэ)
      "exit"  — гарах гол хаалга (мангас хэзээ ч нээхгүй)
    """

    def __init__(self, tx, ty, kind="door"):
        self.tx = tx
        self.ty = ty
        self.kind = kind
        self.open = False
        self.anim = 0.0          # 0 = хаалттай, 1 = бүрэн нээлттэй (зураг)
        self.unlocked = (kind == "door")

    @property
    def is_exit(self):
        return self.kind == "exit"

    def unlock(self):
        """Түлхүүр/цахилгаанаар нээгдсэн — цаашид энгийн хаалга."""
        self.kind = "door"
        self.unlocked = True
        self.open = True

    def update(self, dt):
        target = 1.0 if self.open else 0.0
        self.anim += (target - self.anim) * min(1.0, dt * 9.0)


# ----------------------------------------------------------------------
# ТҮВШНИЙ ТОХИРГОО
# ----------------------------------------------------------------------
THEMES = {
    "house": {
        "wall": (48, 42, 38),
        "wall_top": (78, 70, 60),
        "wall_dark": (30, 26, 24),
        "door": (120, 84, 50),
        "floors": {
            "bedroom": (104, 86, 68),
            "kitchen": (112, 108, 100),
            "bathroom": (90, 98, 102),
            "library": (84, 68, 54),
            "storage": (80, 76, 66),
            "hall": (96, 88, 76),
        },
    },
    "basement": {
        "wall": (34, 38, 44),
        "wall_top": (58, 64, 72),
        "wall_dark": (22, 25, 30),
        "door": (92, 68, 48),
        "floors": {
            "basement": (66, 70, 78),
            "storage": (72, 74, 78),
            "boiler": (58, 62, 68),
            "hall": (62, 66, 72),
            "cellar": (60, 64, 70),
        },
    },
    "cursed": {
        "wall": (36, 28, 34),
        "wall_top": (64, 50, 58),
        "wall_dark": (22, 16, 20),
        "door": (104, 62, 62),
        "floors": {
            "bedroom": (86, 66, 70),
            "bathroom": (72, 80, 84),
            "library": (72, 58, 54),
            "storage": (70, 64, 62),
            "hall": (78, 62, 64),
            "cellar": (58, 52, 58),
        },
    },
}

LEVEL_CONFIGS = [
    {
        "name": "THE ABANDONED HOUSE",
        "w": 32, "h": 20, "depth": 3,
        "theme": "house",
        "kinds": ["bedroom", "kitchen", "bathroom", "library", "storage", "hall"],
        "monsters": ["hunter"],
        "speed": 150.0, "light": 165.0, "darkness": 150, "hide_chance": 0.10,
        "key": "RUSTY KEY", "fuse": "FUSE", "code": None,
        "final": "FINAL KEY", "safe": False,
        "trinkets": [],
        "hint": "One monster haunts these halls. Find the key, restore the power, escape.",
    },
    {
        "name": "THE DARK BASEMENT",
        "w": 44, "h": 30, "depth": 4,
        "theme": "basement",
        "kinds": ["basement", "storage", "boiler", "hall", "basement", "storage"],
        "monsters": ["hunter", "listener"],
        "speed": 175.0, "light": 140.0, "darkness": 174, "hide_chance": 0.20,
        "key": "BASEMENT KEY", "fuse": "FUSE", "code": "SAFE CODE",
        "final": "FINAL KEY", "safe": True,
        "trinkets": [],
        "hint": "Narrow tunnels. One of them hunts by sound alone.",
    },
    {
        "name": "THE FORGOTTEN MANSION",
        "w": 56, "h": 40, "depth": 4,
        "theme": "house",
        "kinds": ["bedroom", "library", "kitchen", "hall", "bathroom", "storage"],
        "monsters": ["hunter", "listener", "stalker"],
        "speed": 195.0, "light": 115.0, "darkness": 188, "hide_chance": 0.35,
        "key": "MANSION KEY", "fuse": "FUSE", "code": "SAFE CODE",
        "final": "FINAL KEY", "safe": True,
        "trinkets": ["OLD PHOTO", "LULLABY TAPE"],
        "hint": "A mansion full of dead ends. Something follows you quietly.",
    },
    {
        "name": "THE CURSED LABYRINTH",
        "w": 72, "h": 50, "depth": 6,
        "theme": "cursed",
        "kinds": ["hall", "storage", "cellar", "library", "hall", "storage"],
        "monsters": ["hunter", "listener", "stalker", "guardian"],
        "speed": 215.0, "light": 95.0, "darkness": 202, "hide_chance": 0.50,
        "key": "IRON KEY", "fuse": "FUSE", "code": "SAFE CODE",
        "final": "FINAL KEY", "safe": True,
        "trinkets": ["CANDLE", "DIARY", "MUSIC BOX", "DOLL"],
        "hint": "You can barely see your own hands. Four of them are awake.",
    },
    {
        "name": "THE FINAL NIGHTMARE",
        "w": 90, "h": 60, "depth": 6,
        "theme": "cursed",
        "kinds": ["bedroom", "bathroom", "library", "storage", "hall", "cellar"],
        "monsters": ["hunter", "listener", "stalker", "guardian", "nightmare"],
        "speed": 245.0, "light": 80.0, "darkness": 214, "hide_chance": 0.65,
        "key": "CRACKED KEY", "fuse": "FUSE", "code": "SAFE CODE",
        "final": "FINAL KEY", "safe": True,
        "trinkets": ["LETTER", "RING", "PHOTO", "TAPE", "BELL", "MIRROR"],
        "hint": "The last house. Five of them. Every skill you have, or nothing.",
    },
]


# ----------------------------------------------------------------------
# ГАЗРЫН ЗУРАГ ҮҮСГЭХ ТУСЛАХ ФУНКЦУУД
# ----------------------------------------------------------------------
def _split(rect, depth, rng, out, min_size=7):
    """Тэгш өнцөгтийг хоёр хэсэгт хувааж, жижиг өрөөнүүд гаргана."""
    if depth <= 0:
        out.append(rect)
        return
    can_x = rect.width >= min_size * 2 + 1
    can_y = rect.height >= min_size * 2 + 1
    if not can_x and not can_y:
        out.append(rect)
        return
    if can_x and can_y:
        split_x = rect.width > rect.height
        if rect.width == rect.height:
            split_x = rng.random() < 0.5
    else:
        split_x = can_x

    if split_x:
        cut = rng.randint(min_size, rect.width - min_size - 1)
        a = pygame.Rect(rect.x, rect.y, cut, rect.height)
        b = pygame.Rect(rect.x + cut + 1, rect.y, rect.width - cut - 1, rect.height)
    else:
        cut = rng.randint(min_size, rect.height - min_size - 1)
        a = pygame.Rect(rect.x, rect.y, rect.width, cut)
        b = pygame.Rect(rect.x, rect.y + cut + 1, rect.width, rect.height - cut - 1)

    _split(a, depth - 1, rng, out, min_size)
    _split(b, depth - 1, rng, out, min_size)


def _set_floor(grid, x, y):
    if 0 <= y < len(grid) and 0 <= x < len(grid[0]):
        if grid[y][x] == "#":
            grid[y][x] = "."


def _carve_rect(grid, rect):
    for y in range(rect.top, rect.bottom):
        for x in range(rect.left, rect.right):
            _set_floor(grid, x, y)


def _carve_corridor(grid, p1, p2, rng):
    x1, y1 = p1
    x2, y2 = p2
    if rng.random() < 0.5:
        for x in range(min(x1, x2), max(x1, x2) + 1):
            _set_floor(grid, x, y1)
        for y in range(min(y1, y2), max(y1, y2) + 1):
            _set_floor(grid, x2, y)
    else:
        for y in range(min(y1, y2), max(y1, y2) + 1):
            _set_floor(grid, x1, y)
        for x in range(min(x1, x2), max(x1, x2) + 1):
            _set_floor(grid, x, y2)


def _connect_rooms(grid, rooms, rng):
    """Бүх өрөөг хамгийн ойрын холбоогоор (MST) холбоно."""
    if len(rooms) < 2:
        return
    connected = [0]
    rest = list(range(1, len(rooms)))
    while rest:
        best = None
        for a in connected:
            ax, ay = rooms[a]["rect"].center
            for b in rest:
                bx, by = rooms[b]["rect"].center
                dist = abs(ax - bx) + abs(ay - by)
                if best is None or dist < best[0]:
                    best = (dist, a, b)
        _d, a, b = best
        _carve_corridor(grid, rooms[a]["rect"].center, rooms[b]["rect"].center, rng)
        connected.append(b)
        rest.remove(b)

    # Хэдэн нэмэлт холбоос — төөрдөг, сонирхолтой болгоно.
    for _ in range(max(0, len(rooms) // 6)):
        a, b = rng.sample(range(len(rooms)), 2)
        _carve_corridor(grid, rooms[a]["rect"].center, rooms[b]["rect"].center, rng)


def _room_doors(grid, rect, doors):
    """Өрөөний ханаар гарсан коридорын амыг хаалга болгоно."""
    h, w = len(grid), len(grid[0])
    ring = []
    for x in range(rect.left - 1, rect.right + 1):
        ring.append((x, rect.top - 1))
        ring.append((x, rect.bottom))
    for y in range(rect.top, rect.bottom):
        ring.append((rect.left - 1, y))
        ring.append((rect.right, y))

    for (x, y) in ring:
        if 0 <= x < w and 0 <= y < h and grid[y][x] == ".":
            grid[y][x] = "D"
            doors[(x, y)] = Door(x, y, "door")


def _add_pillars(grid, rooms, rng, pillars):
    """Том өрөөнд багана нэмж, харцны шугамыг хугална."""
    for room in rooms:
        rect = room["rect"]
        if rect.width < 8 or rect.height < 8:
            continue
        for _ in range(rng.randint(0, 2)):
            x = rng.randint(rect.left + 2, rect.right - 3)
            y = rng.randint(rect.top + 2, rect.bottom - 3)
            if grid[y][x] == ".":
                grid[y][x] = "#"
                pillars.append((x, y))


def _flood(grid, start, blocked=None):
    """start-аас хүрэх бүх нүд (ханаас бусад). blocked — хаасан нүднүүд."""
    h, w = len(grid), len(grid[0])
    sx, sy = start
    if not (0 <= sx < w and 0 <= sy < h) or grid[sy][sx] == "#":
        return set()
    seen = {(sx, sy)}
    queue = deque([(sx, sy)])
    while queue:
        x, y = queue.popleft()
        for dx, dy in DIRS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in seen:
                if blocked and (nx, ny) in blocked:
                    continue
                if grid[ny][nx] != "#":
                    seen.add((nx, ny))
                    queue.append((nx, ny))
    return seen


def _floor_count(grid):
    return sum(row.count(".") + row.count("D") + row.count("K")
               + row.count("G") + row.count("E") for row in grid)


def _repair_connectivity(grid, start, pillars):
    """Багана тавьснаар зам тасарвал буцааж арилгана."""
    need = _floor_count(grid)
    while len(_flood(grid, start)) < need and pillars:
        x, y = pillars.pop()
        grid[y][x] = "."


def _free_near(grid, point):
    """Тухайн цэгтэй хамгийн ойр шал."""
    px, py = point
    best = None
    best_d = 1e9
    for y, row in enumerate(grid):
        for x, ch in enumerate(row):
            if ch == ".":
                d = abs(x - px) + abs(y - py)
                if d < best_d:
                    best_d = d
                    best = (x, y)
    return best


def _place_exit(grid, rect, rng):
    """Өрөөний хананд гарах гол хаалга тавина."""
    h, w = len(grid), len(grid[0])
    cands = []
    for x in range(rect.left - 1, rect.right + 1):
        for y in (rect.top - 1, rect.bottom):
            if 0 <= x < w and 0 <= y < h and grid[y][x] == "#":
                cands.append((x, y))
    for y in range(rect.top, rect.bottom):
        for x in (rect.left - 1, rect.right):
            if 0 <= x < w and 0 <= y < h and grid[y][x] == "#":
                cands.append((x, y))

    def outdoor(pos):
        x, y = pos
        return x <= 1 or y <= 1 or x >= w - 2 or y >= h - 2

    def has_floor_neighbour(pos):
        x, y = pos
        for dx, dy in DIRS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < w and 0 <= ny < h and grid[ny][nx] != "#":
                return True
        return False

    # Хаалганы өөр талд шал байх ёстой — эсрэг тохиолдолд тоглогч
    # хаалган дээр зогсоод харилцах боломжгүй болно.
    cands = [c for c in cands if has_floor_neighbour(c)]
    outer_cands = [c for c in cands if outdoor(c)]
    pool = outer_cands or cands
    if not pool:
        return None
    return rng.choice(pool)


def _wall_adjacent(grid, x, y):
    h, w = len(grid), len(grid[0])
    for dx, dy in DIRS:
        nx, ny = x + dx, y + dy
        if not (0 <= nx < w and 0 <= ny < h):
            return True
        if grid[ny][nx] == "#":
            return True
    return False


def _free_region_tiles(grid, region, occupied):
    return [(x, y) for (x, y) in region
            if grid[y][x] == "." and (x, y) not in occupied]


def _pick(grid, region, occupied, rng, near_wall=False):
    pool = _free_region_tiles(grid, region, occupied)
    if near_wall:
        wall_pool = [t for t in pool if _wall_adjacent(grid, t[0], t[1])]
        if wall_pool:
            pool = wall_pool
    if not pool:
        return None
    return rng.choice(pool)


# ----------------------------------------------------------------------
# ТҮВШИН
# ----------------------------------------------------------------------
class Level:
    """Нэг түвшний бүх мэдээлэл: газрын зураг, хаалга, эд зүйл, оньсого."""

    def __init__(self, index, seed=None):
        cfg = LEVEL_CONFIGS[index]
        self.index = index
        self.cfg = cfg
        self.name = cfg["name"]
        self.hint_text = cfg["hint"]
        self.darkness = cfg["darkness"]
        self.light_radius = cfg["light"]
        self.hide_chance = cfg["hide_chance"]
        self.monster_speed = cfg["speed"]
        self.theme = THEMES[cfg["theme"]]
        self.palette = {
            "floor": self.theme["floors"].get("hall", (90, 84, 74)),
            "wall": self.theme["wall"],
            "wall_top": self.theme["wall_top"],
            "wall_dark": self.theme["wall_dark"],
            "door": self.theme["door"],
        }

        self.seed = seed if seed is not None else random.randrange(1 << 30)

        # Түгжээтэй өрөөтэй оньсого заавал байх ёстой түвшинд хэдэн удаа
        # дахин үүсгэж үзнэ. Байшин санамсаргүй тул заримдаа тохирох
        # тусгаарлагдах өрөө олдохгүй байж болно.
        attempts = 6 if cfg["safe"] else 1
        for attempt in range(attempts):
            self._reset_state()
            _generate(self, cfg, random.Random(self.seed + attempt * 7919))
            if not cfg["safe"] or (self.safe is not None and self.gate_door is not None):
                break

    def _reset_state(self):
        """Дахин үүсгэхэд бүх талбарыг цэвэрлэнэ."""
        cfg = self.cfg
        self.grid = []
        self.width = cfg["w"]
        self.height = cfg["h"]
        self.rooms = []
        self.doors = {}
        self.items = []
        self.devices = []
        self.hide_spots = []
        self.furniture = []
        self.lamps = []
        self.windows = []
        self.monster_spawns = []
        self.player_start = (0, 0)
        self.exit = None
        self.key_door = None
        self.gate_door = None
        self.panel = None
        self.safe = None
        self.power_on = False
        self.static = None
        self.open_tiles = set()
        self.quest = {"key": None, "fuse": None, "code": None,
                      "final": "FINAL KEY", "trinkets": []}

    # ---------- Асуултууд ----------
    def is_inside(self, tx, ty):
        return 0 <= ty < self.height and 0 <= tx < self.width

    def char(self, tx, ty):
        if not self.is_inside(tx, ty):
            return "#"
        return self.grid[ty][tx]

    def door(self, tx, ty):
        return self.doors.get((tx, ty))

    def blocks_move(self, tx, ty, for_monster=False):
        """Энэ нүдээр алхаж болохгүй юу?"""
        if self.char(tx, ty) == "#":
            return True
        door = self.door(tx, ty)
        if door is None or door.open:
            return False
        if door.kind == "exit":
            return True
        if for_monster:
            # Мангас зөвхөн энгийн хаалгыг өөрөө онгойлгоно.
            return door.kind != "door"
        return True

    def blocks_sight(self, tx, ty):
        """Харц халхлагдах уу? (хана, хаалттай хаалга)"""
        if self.char(tx, ty) == "#":
            return True
        door = self.door(tx, ty)
        return bool(door is not None and not door.open)

    @staticmethod
    def tile_center(tx, ty):
        return (tx * TILE + TILE // 2, ty * TILE + TILE // 2)

    def walkable_tiles(self):
        if not hasattr(self, "_walkable"):
            self._walkable = [(x, y) for y in range(self.height)
                              for x in range(self.width)
                              if self.grid[y][x] != "#"]
        return self._walkable

    def pixel_width(self):
        return self.width * TILE

    def pixel_height(self):
        return self.height * TILE

    # ---------- Оньсого ----------
    def items_left(self):
        return [item["name"] for item in self.items if not item["taken"]]

    def trinkets_left(self):
        return [item for item in self.items
                if item["kind"] == "trinket" and not item["taken"]]

    def exit_ready(self, player):
        if not player.has(self.quest["final"]):
            return False
        return not self.trinkets_left()

    def exit_missing(self, player):
        missing = []
        if not player.has(self.quest["final"]):
            missing.append(self.quest["final"])
        missing.extend(item["name"] for item in self.trinkets_left())
        return missing

    def reachable_tiles(self, has_key=False, power=False):
        """Тоглогч яг одоо хаашаа алхаж чадах вэ.

        Энгийн хаалгыг тоглогч өөрөө онгойлгодог тул нээлттэй гэж үзнэ.
        Түлхүүр/цахилгаан хаалга зөвхөн нөхцөл хангагдвал нээгдэнэ.
        """
        blocked = set()
        for pos, door in self.doors.items():
            if door.open or door.kind == "door":
                continue
            if door.kind == "key" and has_key:
                continue
            if door.kind == "power" and power:
                continue
            blocked.add(pos)
        return _flood(self.grid, self.player_start, blocked)

    def item_named(self, name):
        for item in self.items:
            if item["name"] == name:
                return item
        return None

    def objective(self, player):
        """HUD дээр харуулах одоогийн зорилго."""
        quest = self.quest
        if (quest["key"] and self.key_door is not None
                and self.key_door.kind == "key"):
            if player.has(quest["key"]):
                return "UNLOCK THE DOOR WITH THE " + quest["key"]
            return "FIND THE " + quest["key"]

        if self.panel is not None and not self.panel["used"]:
            if player.has(quest["fuse"]):
                return "USE THE FUSE ON THE POWER PANEL"
            return "FIND THE FUSE"

        if self.safe is not None and not self.safe["used"]:
            if not self.power_on:
                return "RESTORE THE POWER"
            if quest["code"] and not player.has(quest["code"]):
                return "FIND THE " + quest["code"]
            return "OPEN THE SAFE"

        if not player.has(quest["final"]):
            return "FIND THE " + quest["final"]

        count = len(self.trinkets_left())
        if count:
            return "COLLECT %d MORE MEMORIES" % count
        return "ESCAPE THROUGH THE MAIN DOOR"

    def all_items_taken(self):
        return not self.items_left()


# ----------------------------------------------------------------------
# ҮҮСГЭГЧ
# ----------------------------------------------------------------------
def _generate(level, cfg, rng):
    w, h = cfg["w"], cfg["h"]
    grid = [["#"] * w for _ in range(h)]
    level.grid = grid
    level.width, level.height = w, h

    leaves = []
    _split(pygame.Rect(1, 1, w - 2, h - 2), cfg["depth"], rng, leaves)

    rooms = []
    kinds = cfg["kinds"]
    for k, leaf in enumerate(leaves):
        rect = leaf.inflate(-2, -2)
        if rect.width < 3 or rect.height < 3:
            continue
        _carve_rect(grid, rect)
        rooms.append({"rect": rect, "kind": kinds[k % len(kinds)]})
    if not rooms:
        rect = pygame.Rect(2, 2, w - 4, h - 4)
        _carve_rect(grid, rect)
        rooms.append({"rect": rect, "kind": kinds[0]})
    level.rooms = rooms

    _connect_rooms(grid, rooms, rng)

    doors = {}
    for room in rooms:
        _room_doors(grid, room["rect"], doors)

    # --- эхлэх цэг ---
    start_room = rng.choice(rooms)
    start = _free_near(grid, start_room["rect"].center)
    level.player_start = start

    pillars = []
    _add_pillars(grid, rooms, rng, pillars)
    _repair_connectivity(grid, start, pillars)

    # --- гарах гол хаалга ---
    exit_room = max(rooms, key=lambda r: abs(r["rect"].centerx - start[0])
                    + abs(r["rect"].centery - start[1]))
    exit_pos = _place_exit(grid, exit_room["rect"], rng)
    if exit_pos is None:
        exit_pos = _free_near(grid, start)
    grid[exit_pos[1]][exit_pos[0]] = "E"
    doors[exit_pos] = Door(exit_pos[0], exit_pos[1], "exit")
    level.exit = doors[exit_pos]

    # --- оньсогын хаалганууд ---
    # Нэг өрөөг бүхэлд нь түгжинэ. Түгжихэд байшингийн бусад хэсэг
    # холбогдсон хэвээр байх ёстой — үүнийг _lock_isolates_only шалгана.
    level.doors = doors
    full = _flood(grid, start)
    room_door_map = [_room_door_tiles(doors, room["rect"]) for room in rooms]
    order = sorted(range(len(rooms)),
                   key=lambda i: abs(rooms[i]["rect"].centerx - start[0])
                   + abs(rooms[i]["rect"].centery - start[1]))
    exit_index = rooms.index(exit_room)

    key_index = None
    for i in order:
        if i == exit_index or not room_door_map[i]:
            continue
        if len(_room_tiles(rooms[i]["rect"])) < 6:
            continue
        if _lock_isolates_only(grid, start, full, [rooms[i]["rect"]],
                               room_door_map[i]):
            key_index = i
            break

    safe_index = None
    key_block = room_door_map[key_index] if key_index is not None else []
    keep = [rooms[key_index]["rect"]] if key_index is not None else []
    for i in reversed(order):
        if i in (key_index, exit_index) or not room_door_map[i]:
            continue
        if len(_room_tiles(rooms[i]["rect"])) < 6:
            continue
        if _lock_isolates_only(grid, start, full,
                               keep + [rooms[i]["rect"]],
                               key_block + room_door_map[i]):
            safe_index = i
            break

    key_region = set()
    if key_index is not None:
        key_region = _room_tiles(rooms[key_index]["rect"])
        for pos in room_door_map[key_index]:
            level.doors[pos].kind = "key"
            grid[pos[1]][pos[0]] = "K"
        level.key_door = level.doors[room_door_map[key_index][0]]

    gate_region = set()
    if safe_index is not None:
        gate_region = _room_tiles(rooms[safe_index]["rect"])
        for pos in room_door_map[safe_index]:
            level.doors[pos].kind = "power"
            grid[pos[1]][pos[0]] = "G"
        level.gate_door = level.doors[room_door_map[safe_index][0]]

    # --- оньсогын эд зүйлс ---
    occupied = set(doors.keys()) | {exit_pos}
    locked_doors = set()
    for block in (key_block, room_door_map[safe_index] if safe_index is not None else []):
        locked_doors |= set(block)
    accessible = _flood(grid, start, locked_doors)
    items = []
    devices = []

    def add_item(name, kind, region):
        pos = _pick(grid, region, occupied, rng)
        if pos is None:
            return False
        occupied.add(pos)
        items.append({"name": name, "kind": kind,
                      "tx": pos[0], "ty": pos[1], "taken": False})
        return True

    level.quest["key"] = cfg["key"] if key_index is not None else None
    level.quest["fuse"] = cfg["fuse"]
    level.quest["code"] = cfg["code"]
    level.quest["final"] = cfg["final"]
    level.quest["trinkets"] = list(cfg["trinkets"])

    if level.quest["key"]:
        add_item(cfg["key"], "key", accessible)

    # FUSE болон CODE — түлхүүртэй өрөөн дотор (эсвэл нээлттэй газар)
    fuse_region = key_region or accessible
    add_item(cfg["fuse"], "fuse", fuse_region)
    if cfg["code"]:
        add_item(cfg["code"], "code", fuse_region)

    use_safe = bool(cfg["safe"] and safe_index is not None)
    if use_safe:
        pos = _pick(grid, gate_region, occupied, rng, near_wall=True)
        if pos is not None:
            occupied.add(pos)
            devices.append({"kind": "safe", "tx": pos[0], "ty": pos[1], "used": False})
    if not use_safe:
        add_item(cfg["final"], "final", gate_region or accessible)

    # Цахилгааны самбар — нээлттэй өрөөнд, хананд ойрхон
    if safe_index is not None:
        pos = _pick(grid, accessible, occupied, rng, near_wall=True)
        if pos is not None:
            occupied.add(pos)
            devices.append({"kind": "panel", "tx": pos[0], "ty": pos[1], "used": False})

    # Олон тооны жижиг эд зүйл (memories) — өөр өөр өрөөнд
    trinket_rooms = [r for r in rooms
                     if (r["rect"].centerx, r["rect"].centery) in accessible]
    rng.shuffle(trinket_rooms)
    for i, name in enumerate(cfg["trinkets"]):
        room = trinket_rooms[i % len(trinket_rooms)] if trinket_rooms else None
        region = set()
        if room is not None:
            rect = room["rect"]
            region = {(x, y) for y in range(rect.top, rect.bottom)
                      for x in range(rect.left, rect.right)} & accessible
        if not add_item(name, "trinket", region or accessible):
            add_item(name, "trinket", accessible)

    # --- мангасын байрлал ---
    spawn_rooms = sorted(rooms, key=lambda r: -abs(r["rect"].centerx - start[0])
                         - abs(r["rect"].centery - start[1]))
    spawn_rooms = [r for r in spawn_rooms
                   if (r["rect"].centerx, r["rect"].centery) in accessible]
    if not spawn_rooms:
        spawn_rooms = rooms
    for i, kind in enumerate(cfg["monsters"]):
        room = spawn_rooms[i % len(spawn_rooms)]
        pos = _free_near_region(grid, accessible, room["rect"].center)
        level.monster_spawns.append({"kind": kind, "tx": pos[0], "ty": pos[1]})

    # --- нуух газрууд ---
    taken = set(occupied)
    for room in rooms:
        rect = room["rect"]
        count = 1 + min(2, (rect.width * rect.height) // 45)
        kinds_here = HIDE_BY_ROOM.get(room["kind"], ("closet",))
        for _ in range(count):
            pos = _pick_from_rect(grid, rect, taken, rng, near_wall=True)
            if pos is None:
                continue
            kind = rng.choice(kinds_here)
            taken.add(pos)
            level.hide_spots.append({"kind": kind, "tx": pos[0], "ty": pos[1]})
            grid[pos[1]][pos[0]] = HIDE_CHARS[kind]

    # --- тавилга (гоёл чимэглэл), гэрэл, цонх ---
    _decorate(level, rooms, taken, rng, grid)
    level.devices = devices
    for device in devices:
        if device["kind"] == "safe":
            level.safe = device
        elif device["kind"] == "panel":
            level.panel = device
    level.items = items
    level.open_tiles = accessible
    level.visual_seed = rng.randrange(1 << 30)


def door_positions(doors):
    return list(doors.keys())


def _room_tiles(rect):
    return {(x, y) for y in range(rect.top, rect.bottom)
            for x in range(rect.left, rect.right)}


def _room_door_tiles(doors, rect):
    """Өрөөний хананд байгаа бүх хаалга."""
    ring = set()
    for x in range(rect.left - 1, rect.right + 1):
        ring.add((x, rect.top - 1))
        ring.add((x, rect.bottom))
    for y in range(rect.top, rect.bottom):
        ring.add((rect.left - 1, y))
        ring.add((rect.right, y))
    return [pos for pos in doors if pos in ring and doors[pos].kind == "door"]


def _lock_isolates_only(grid, start, full, rects, block, must_reach=None):
    """Түгжихэд зөвхөн тэдгээр өрөө тусгаарлагдах уу?

    "Бусад бүх шал холбогдсон хэвээр" байх ёстой — тэгэхгүй бол
    тоглогч хаалга онгойлгохгүйгээр хаана ч хүрэхгүй болно.
    """
    blocked = set(block)
    reach = _flood(grid, start, blocked)
    interior = set()
    for rect in rects:
        interior |= _room_tiles(rect)
    leftover = full - reach - interior - blocked
    if leftover:
        return False
    if must_reach is not None and must_reach not in reach:
        return False
    return True


def _free_near_region(grid, region, point):
    px, py = point
    best = None
    best_d = 1e9
    for (x, y) in region:
        if grid[y][x] == ".":
            d = abs(x - px) + abs(y - py)
            if d < best_d:
                best_d = d
                best = (x, y)
    if best is None:
        best = _free_near(grid, point)
    return best


def _pick_from_rect(grid, rect, occupied, rng, near_wall=False):
    region = {(x, y) for y in range(rect.top, rect.bottom)
              for x in range(rect.left, rect.right)}
    return _pick(grid, region, occupied, rng, near_wall=near_wall)


def _decorate(level, rooms, taken, rng, grid):
    """Тавилга, гэрэл, эвдэрсэн цонх нэмнэ (алхахад саад болохгүй)."""
    decor_by_room = {
        "bedroom": ("table", "chair", "rug"),
        "kitchen": ("table", "counter", "chair", "rug"),
        "bathroom": ("sink", "rug"),
        "library": ("shelf", "table", "chair"),
        "storage": ("crate", "barrel", "shelf"),
        "hall": ("rug", "chair", "shelf"),
        "basement": ("crate", "barrel", "pipe"),
        "boiler": ("pipe", "crate", "barrel"),
        "cellar": ("crate", "barrel", "shelf"),
    }
    for room in rooms:
        rect = room["rect"]
        options = decor_by_room.get(room["kind"], ("rug",))
        for _ in range(rng.randint(1, 3)):
            pos = _pick_from_rect(grid, rect, taken, rng)
            if pos is None:
                continue
            taken.add(pos)
            level.furniture.append({"kind": rng.choice(options),
                                    "tx": pos[0], "ty": pos[1]})
        if rng.random() < 0.65:
            pos = _pick_from_rect(grid, rect, taken, rng, near_wall=True)
            if pos is not None:
                taken.add(pos)
                level.lamps.append({"tx": pos[0], "ty": pos[1],
                                    "phase": rng.random() * 6.28})

    # Цонх — гадна хананд
    w, h = level.width, level.height
    border = []
    for x in range(w):
        border.extend([(x, 0), (x, h - 1)])
    for y in range(h):
        border.extend([(0, y), (w - 1, y)])
    rng.shuffle(border)
    for (x, y) in border:
        if len(level.windows) >= 12:
            break
        if grid[y][x] == "#":
            level.windows.append({"tx": x, "ty": y,
                                  "horizontal": y in (0, h - 1)})


# ----------------------------------------------------------------------
# Бүх түвшин байгаа эсэхийг хялбар шалгах
# ----------------------------------------------------------------------
def level_count():
    return len(LEVEL_CONFIGS)
