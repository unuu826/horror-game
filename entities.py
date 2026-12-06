"""Тоглогч, мангас ба замын хайлт.

Энэ файлд тоглоомын "амьд" объектууд байна. График (зураг зурах) нь
ui.py дотор, дуу нь audio.py дотор байна.

МАНГАСЫН AI
-----------
Мангас бүр дараах төлөвтэй:
  patrol      — байшинг тойрон эргэнэ, заримдаа зогсоод ажиглана
  suspicious  — чимээ сонсоод тэр газар руу очиж шалгана
  chase       — тоглогчийг харсан, хурдтайгаар хөөнө
  search      — тоглогчийг алдсан, сүүлд харсан газраа хайна
  stalk       — (The Stalker) алсаас чимээгүй дагана

Мангас хана нэвтрэхгүй, санамсаргүй teleport хийхгүй. Замыг BFS
(Breadth First Search) алгоритмаар бодож, 0.25 секунд тутам шинэчилнэ.
"""

import math
import random
from collections import deque

import pygame

from settings import (CATCH_DIST, INTERACT_DIST, PLAYER_H, PLAYER_W,
                      RUN_SPEED, STAMINA_IDLE_REGEN, STAMINA_MAX,
                      STAMINA_RECOVER_GATE, STAMINA_RUN_COST,
                      STAMINA_WALK_REGEN, TILE, WALK_SPEED)

# ----------------------------------------------------------------------
# МАНГАСЫН ТӨРӨЛ
# ----------------------------------------------------------------------
# speed / chase / vision / hearing — үржүүлэгч
# memory — тоглогчийг алдсаны дараа хэдэн секунд хайх
# hide   — нуугдсан газрыг шалгах нэмэлт магадлал
# stalk  — алсаас дагадаг эсэх
# guard  — нэг газраа хамгаалдаг эсэх
MONSTER_TYPES = {
    "hunter": {
        "label": "THE HUNTER", "speed": 1.00, "chase": 1.14,
        "vision": 1.00, "hearing": 1.00, "memory": 4.5, "hide": 0.00,
    },
    "listener": {
        "label": "THE LISTENER", "speed": 0.88, "chase": 1.05,
        "vision": 0.80, "hearing": 2.30, "memory": 5.0, "hide": 0.05,
    },
    "stalker": {
        "label": "THE STALKER", "speed": 0.92, "chase": 1.02,
        "vision": 1.35, "hearing": 0.70, "memory": 8.0, "hide": 0.15,
        "stalk": True,
    },
    "guardian": {
        "label": "THE GUARDIAN", "speed": 0.80, "chase": 1.10,
        "vision": 1.10, "hearing": 0.90, "memory": 6.0, "hide": 0.10,
        "guard": True,
    },
    "nightmare": {
        "label": "THE NIGHTMARE", "speed": 1.05, "chase": 1.22,
        "vision": 1.25, "hearing": 1.60, "memory": 11.0, "hide": 0.25,
        "stalk": True,
    },
}


# ----------------------------------------------------------------------
# ЗАМЫН ХАЙЛТ — BFS
# ----------------------------------------------------------------------
def find_path(level, start, goal, for_monster=True):
    """(tx,ty) эхлэлээс (tx,ty) зорилт хүртэлх хамгийн богино зам.

    Буцаах утга: нүднүүдийн жагсаалт, эсвэл хүрэх боломжгүй бол None.
    Мангас энгийн хаалгыг өөрөө нээдэг тул тэдгээрийг саад гэж үзэхгүй.
    Түлхүүр/цахилгаан хаалга мангасыг хорино.
    """
    if start is None or goal is None:
        return None
    if start == goal:
        return []

    came_from = {start: None}
    queue = deque([start])
    found = False
    while queue and not found:
        cur = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (cur[0] + dx, cur[1] + dy)
            if nxt in came_from or not level.is_inside(*nxt):
                continue
            if level.blocks_move(nxt[0], nxt[1], for_monster=for_monster):
                continue
            came_from[nxt] = cur
            if nxt == goal:
                found = True
                break
            queue.append(nxt)

    if goal not in came_from:
        return None

    path = []
    node = goal
    while node != start:
        path.append(node)
        node = came_from[node]
    path.reverse()
    return path


# ----------------------------------------------------------------------
# ТОГЛОГЧ
# ----------------------------------------------------------------------
class Player:
    """Тоглогч: алхах, гүйх, тэсвэр, нуугдах, эд зүйл цуглуулах."""

    def __init__(self, level):
        self.reset(level)

    def reset(self, level):
        tx, ty = level.player_start
        self.x = float(tx * TILE + TILE // 2)
        self.y = float(ty * TILE + TILE // 2)
        self.inventory = []
        self.facing = "down"
        self.hidden = False
        self.hide_spot = None
        self.moving = False
        self.running = False
        self.anim = 0.0
        self.step_timer = 0.0
        self.stamina = STAMINA_MAX
        self.exhausted = False
        self.breath_timer = 0.0

    # ---------- Туслах ----------
    @property
    def rect(self):
        rect = pygame.Rect(0, 0, PLAYER_W, PLAYER_H)
        rect.center = (int(round(self.x)), int(round(self.y)))
        return rect

    def tile(self):
        return (int(self.x) // TILE, int(self.y) // TILE)

    def has(self, name):
        return name in self.inventory

    def speed(self):
        return RUN_SPEED if self.running else WALK_SPEED

    def hits_wall(self, level):
        rect = self.rect
        for ty in range(rect.top // TILE, (rect.bottom - 1) // TILE + 1):
            for tx in range(rect.left // TILE, (rect.right - 1) // TILE + 1):
                if level.blocks_move(tx, ty):
                    return True
        return False

    def _move_axis(self, level, dx, dy):
        moved = False
        if dx:
            old = self.x
            self.x += dx
            if self.hits_wall(level):
                self.x = old
            else:
                moved = True
        if dy:
            old = self.y
            self.y += dy
            if self.hits_wall(level):
                self.y = old
            else:
                moved = True
        return moved

    # ---------- Шинэчлэл ----------
    def update(self, dt, keys, level):
        """Товчнуудаас хамаарч хөдөлнө. Хөдөлсөн бол True."""
        self.moving = False
        self.breath_timer -= dt

        if self.hidden:
            self.running = False
            self.moving = False
            self.stamina = min(STAMINA_MAX, self.stamina + STAMINA_IDLE_REGEN * dt)
            if self.exhausted and self.stamina >= STAMINA_RECOVER_GATE:
                self.exhausted = False
            return False

        dx = dy = 0.0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            dx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            dx += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            dy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            dy += 1
        moving_intent = bool(dx or dy)

        want_run = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])

        # ---------- Тэсвэр ----------
        if want_run and moving_intent and not self.exhausted and self.stamina > 0.0:
            self.running = True
            self.stamina -= STAMINA_RUN_COST * dt
            if self.stamina <= 0.0:
                self.stamina = 0.0
                self.exhausted = True
                self.running = False
        else:
            self.running = False
            regen = STAMINA_IDLE_REGEN if not moving_intent else STAMINA_WALK_REGEN
            self.stamina = min(STAMINA_MAX, self.stamina + regen * dt)
            if self.exhausted and self.stamina >= STAMINA_RECOVER_GATE:
                self.exhausted = False

        if not moving_intent:
            return False

        speed = RUN_SPEED if self.running else WALK_SPEED
        length = math.hypot(dx, dy)
        step_x = dx / length * speed * dt
        step_y = dy / length * speed * dt

        moved = self._move_axis(level, step_x, 0.0)
        if self._move_axis(level, 0.0, step_y):
            moved = True

        if moved:
            self.moving = True
            self.anim += dt * (13.0 if self.running else 8.0)
            if abs(step_x) > abs(step_y):
                self.facing = "right" if step_x > 0 else "left"
            else:
                self.facing = "down" if step_y > 0 else "up"
        return moved

    def noise_strength(self):
        """Хөдөлгөөний чимээний хүч (0..1)."""
        if self.hidden:
            return 0.0
        if self.running:
            return 1.0
        if self.moving:
            return 0.35
        return 0.0

    # ---------- E товч ----------
    def find_interaction(self, level):
        """Ойрхон байгаа ашиглах зүйл.

        (төрөл, объект) буцаана:
          item / panel / safe / hide / unhide / door, эсвэл None.
        """
        if self.hidden:
            return ("unhide", self.hide_spot)

        best = None
        best_score = 1e9

        for item in level.items:
            if item["taken"]:
                continue
            cx, cy = level.tile_center(item["tx"], item["ty"])
            dist = math.hypot(cx - self.x, cy - self.y)
            if dist <= INTERACT_DIST and dist < best_score:
                best, best_score = ("item", item), dist

        for device in level.devices:
            cx, cy = level.tile_center(device["tx"], device["ty"])
            dist = math.hypot(cx - self.x, cy - self.y)
            if dist <= INTERACT_DIST and dist + 4 < best_score:
                best, best_score = (device["kind"], device), dist + 4

        for spot in level.hide_spots:
            cx, cy = level.tile_center(spot["tx"], spot["ty"])
            dist = math.hypot(cx - self.x, cy - self.y)
            if dist <= INTERACT_DIST and dist + 10 < best_score:
                best, best_score = ("hide", spot), dist + 10

        door = self.nearby_door(level)
        if door is not None:
            cx, cy = level.tile_center(door.tx, door.ty)
            dist = math.hypot(cx - self.x, cy - self.y)
            if dist + 18 < best_score:
                best = ("door", door)

        return best

    def nearby_door(self, level):
        best = None
        best_dist = INTERACT_DIST + 10
        for door in level.doors.values():
            cx, cy = level.tile_center(door.tx, door.ty)
            dist = math.hypot(cx - self.x, cy - self.y)
            if dist < best_dist:
                best_dist = dist
                best = door
        return best


# ----------------------------------------------------------------------
# МАНГАС
# ----------------------------------------------------------------------
class Monster:
    """Мангас. Төрөл бүр өөрийн зан төлөв, хурд, мэдрэмжтэй."""

    def __init__(self, level, kind, tx, ty, rng=None, phase=0.0):
        self.level = level
        self.kind = kind
        self.spec = MONSTER_TYPES.get(kind, MONSTER_TYPES["hunter"])
        self.rng = rng or random.Random()
        self.phase = phase

        self.x = float(tx * TILE + TILE // 2)
        self.y = float(ty * TILE + TILE // 2)
        self.anchor = (tx, ty)

        base = level.monster_speed
        self.patrol_speed = base * 0.62 * self.spec["speed"]
        self.chase_speed = min(base * self.spec["chase"] * 0.88, RUN_SPEED - 8.0)
        self.view_range = 250.0 * self.spec["vision"] * (1.0 + 0.06 * level.index)
        self.hear_range = 300.0 * self.spec["hearing"] * (1.0 + 0.07 * level.index)
        self.memory = self.spec["memory"] * (1.0 + 0.05 * level.index)
        # Том байшинд мангас алдагдахгүйн тулд бага зэрэг "навигатор":
        # заримдаа тоглогчийн ойролцоох өрөө рүү санаатайгаар хөдөлнө.
        self.director = 0.20 + 0.07 * level.index
        self.player_pos = None

        self.state = "patrol"
        self.path = []
        self.target = None
        self.last_seen = None
        self.repath_timer = self.rng.random() * 0.3
        self.vision_timer = self.phase
        self.sees_player = False
        self.search_left = 0.0
        self.idle = self.rng.uniform(0.4, 1.6)
        self.check_spot = None
        self.check_timer = 0.0
        self.checked = set()
        self.stalk_timer = 0.0
        self.grace = max(1.0, 2.0 - 0.15 * level.index)
        self.anim = 0.0
        self.facing = "down"
        self.moving = False
        self.step_timer = 0.0
        self.hide_bonus = 0.0
        self.on_door = None
        self.caught_here = False

    # ---------- Туслах ----------
    def tile(self):
        return (int(self.x) // TILE, int(self.y) // TILE)

    def distance_to(self, other):
        return math.hypot(other.x - self.x, other.y - self.y)

    def _line_clear(self, target_x, target_y):
        dx = target_x - self.x
        dy = target_y - self.y
        steps = int(math.hypot(dx, dy) // 8) + 1
        for i in range(1, steps):
            t = i / steps
            x = self.x + dx * t
            y = self.y + dy * t
            if self.level.blocks_sight(int(x) // TILE, int(y) // TILE):
                return False
        return True

    def can_see(self, player):
        if player.hidden:
            return False
        if self.distance_to(player) > self.view_range:
            return False
        return self._line_clear(player.x, player.y)

    def _hits_wall(self):
        half = 8
        left = int(self.x - half) // TILE
        right = int(self.x + half) // TILE
        top = int(self.y - half) // TILE
        bottom = int(self.y + half) // TILE
        for ty in range(top, bottom + 1):
            for tx in range(left, right + 1):
                if self.level.blocks_move(tx, ty):
                    return True
        return False

    def _move(self, dx, dy):
        moved = False
        stuck = self._hits_wall()
        if dx:
            self.x += dx
            if not stuck and self._hits_wall():
                self.x -= dx
            else:
                moved = True
        if dy:
            self.y += dy
            if not stuck and self._hits_wall():
                self.y -= dy
            else:
                moved = True
        return moved

    def _step(self, dt, speed):
        """Замдаа байгаа дараагийн нүд рүү алхана."""
        self.moving = False
        if not self.path:
            return False
        tx, ty = self.path[0]

        door = self.level.door(tx, ty)
        if door is not None and not door.open:
            if door.kind == "door":
                door.open = True
                if self.on_door:
                    self.on_door(self)
            else:
                self.path = []
                return False

        cx, cy = self.level.tile_center(tx, ty)
        dx, dy = cx - self.x, cy - self.y
        dist = math.hypot(dx, dy)
        if dist < 3:
            self.path.pop(0)
            return False

        step = min(speed * dt, dist)
        self._move(dx / dist * step, dy / dist * step)
        self.anim += dt * (11.0 if self.state == "chase" else 5.5)
        self.moving = True
        if abs(dx) > abs(dy):
            self.facing = "right" if dx > 0 else "left"
        else:
            self.facing = "down" if dy > 0 else "up"
        if dist <= step + 1.5:
            self.path.pop(0)
        return True

    def _room_center_near(self, tile, radius=8):
        """Тухайн нүднээс холгүй санамсаргүй шал."""
        tx, ty = tile
        pool = getattr(self.level, "open_tiles", None) or self.level.walkable_tiles()
        tiles = [t for t in pool if abs(t[0] - tx) + abs(t[1] - ty) <= radius]
        if not tiles:
            tiles = list(pool) or [tile]
        return self.rng.choice(tiles)

    def _pick_patrol_target(self):
        if self.spec.get("guard"):
            return self._room_center_near(self.anchor, 7)
        rooms = self.level.rooms
        if not rooms:
            return self._room_center_near(self.tile(), 6)

        here = self.tile()
        # 30-60% магадлалаар тоглогчийн ойролцоох өрөөг сонгоно.
        if self.player_pos is not None and self.rng.random() < self.director:
            ptile = (int(self.player_pos[0]) // TILE, int(self.player_pos[1]) // TILE)
            nearby = [r for r in rooms
                      if abs(r["rect"].centerx - ptile[0])
                      + abs(r["rect"].centery - ptile[1]) <= 13]
            if nearby:
                rect = self.rng.choice(nearby)["rect"]
                if abs(rect.centerx - here[0]) + abs(rect.centery - here[1]) > 3:
                    return (rect.centerx, rect.centery)

        for _ in range(8):
            room = self.rng.choice(rooms)
            rect = room["rect"]
            tile = (rect.centerx, rect.centery)
            if abs(tile[0] - here[0]) + abs(tile[1] - here[1]) > 4:
                return tile
        return self._room_center_near(here, 6)

    def _is_walkable_tile(self, tile):
        return (self.level.is_inside(*tile)
                and not self.level.blocks_move(tile[0], tile[1], for_monster=True))

    def _path_to(self, tile, interval=0.28):
        self.repath_timer -= interval
        if not self.path or self.repath_timer <= 0:
            self.path = find_path(self.level, self.tile(), tile) or []
            self.repath_timer = interval
            if not self.path and self.tile() != tile:
                return False
        return True

    # ---------- Төлөвийн шилжилт ----------
    def _enter_chase(self):
        if self.state != "chase":
            self.state = "chase"
            self.idle = 0.0

    def _enter_search(self, seconds=None):
        self.state = "search"
        self.search_left = self.memory * 0.75 if seconds is None else seconds
        self.checked = set()
        self.check_spot = None
        self.check_timer = 0.0
        self.path = []

    def _enter_patrol(self):
        self.state = "patrol"
        self.path = []
        self.target = None
        self.idle = self.rng.uniform(0.6, 2.2)
        self.check_spot = None
        self.sees_player = False
        self.hide_bonus = 0.0

    # ---------- Гаднаас дуудах ----------
    def hear_noise(self, noise):
        """Чимээ сонсох. noise = (x, y, strength)."""
        if self.state == "chase" or self.grace > 0:
            return
        nx, ny, strength = noise
        if math.hypot(nx - self.x, ny - self.y) > self.hear_range * strength:
            return
        tile = (int(nx) // TILE, int(ny) // TILE)
        if not self._is_walkable_tile(tile):
            tile = self._room_center_near(tile, 3)
        self.state = "suspicious"
        self.target = tile
        self.path = []
        self.idle = 1.2

    def noticed_hide(self, spot):
        """Тоглогч нуугдаж байгааг харсан — тухайн газрыг шалгана."""
        self.hide_bonus = 0.35
        self.last_seen = (spot["tx"], spot["ty"])
        self._enter_search(self.memory)
        self.check_spot = spot
        self.check_timer = 0.0

    # ---------- Үндсэн шинэчлэл ----------
    def update(self, dt, player, noise, monsters, hooks=None):
        """Мангасыг хөдөлгөнө. Тоглогчийг барьсан бол True."""
        hooks = hooks or {}
        self.on_door = hooks.get("door")
        self.moving = False
        self.player_pos = (player.x, player.y)

        if self.grace > 0:
            self.grace -= dt
            self.vision_timer -= dt
            return False

        # ---------- Харж байна уу? (0.1 сек тутам) ----------
        self.vision_timer -= dt
        if self.vision_timer <= 0:
            self.vision_timer = 0.10 + self.phase * 0.5
            self.sees_player = self.can_see(player)
            if self.sees_player:
                self.last_seen = (int(player.x) // TILE, int(player.y) // TILE)
                self.search_left = self.memory
                if self.state in ("patrol", "suspicious", "search"):
                    if (self.spec.get("stalk") and self.distance_to(player) > 250
                            and self.state != "chase"):
                        self.state = "stalk"
                        self.stalk_timer = 3.0
                    else:
                        self._enter_chase()

        sees = self.sees_player

        # ---------- Чимээ ----------
        if noise is not None and not sees:
            self.hear_noise(noise)

        # ---------- Төлөв ----------
        if self.state == "chase":
            self._update_chase(dt, player, sees, noise)
        elif self.state == "stalk":
            self._update_stalk(dt, player, sees)
        elif self.state == "suspicious":
            self._update_suspicious(dt)
        elif self.state == "search":
            self._update_search(dt, player)
        else:
            self._update_patrol(dt)

        # ---------- Баригдсан эсэх ----------
        if self.caught_here:
            self.caught_here = False
            return True
        if not player.hidden and self.distance_to(player) < CATCH_DIST:
            return True
        return False

    # ---------- Төлөвүүд ----------
    def _update_chase(self, dt, player, sees, noise):
        if sees:
            self.last_seen = (int(player.x) // TILE, int(player.y) // TILE)
            self.search_left = self.memory
        else:
            self.search_left -= dt

        target = self.last_seen or self.tile()
        self.repath_timer -= dt
        if not self.path or self.repath_timer <= 0:
            self.path = find_path(self.level, self.tile(), target) or []
            self.repath_timer = 0.26
        self._step(dt, self.chase_speed)

        if not sees and (self.search_left <= 0
                         or (self.tile() == target and not self.path)):
            self._enter_search()

    def _update_stalk(self, dt, player, sees):
        self.stalk_timer -= dt
        dist = self.distance_to(player)
        if dist < 200 or self.stalk_timer <= 0 or not sees:
            self._enter_chase()
            self.last_seen = (int(player.x) // TILE, int(player.y) // TILE)
            return
        self.repath_timer -= dt
        if not self.path or self.repath_timer <= 0:
            self.path = find_path(self.level, self.tile(),
                                  (int(player.x) // TILE, int(player.y) // TILE)) or []
            self.repath_timer = 0.4
        self._step(dt, self.patrol_speed * 1.05)

    def _update_suspicious(self, dt):
        if self.path:
            self._step(dt, self.patrol_speed * 1.1)
            return
        if self.target is not None and self.tile() != self.target:
            self.repath_timer -= dt
            if self.repath_timer <= 0:
                self.path = find_path(self.level, self.tile(), self.target) or []
                self.repath_timer = 0.5
                if not self.path:
                    self._enter_patrol()
            return
        # Газраа шалгаж, эргэн тойрноо ажиглана
        self.idle -= dt
        self.facing = ["left", "right", "up", "down"][int(self.anim * 2) % 4]
        if self.idle <= 0:
            self._enter_search(self.memory * 0.5)

    def _update_search(self, dt, player):
        self.search_left -= dt
        if self.search_left <= 0:
            self._enter_patrol()
            return

        # Шалгах нуух газар сонгох
        if self.check_spot is None and self.last_seen is not None:
            self.check_spot = self._pick_hide_spot()
            self.check_timer = 0.0
            if self.check_spot is not None:
                self.path = find_path(self.level, self.tile(),
                                      (self.check_spot["tx"], self.check_spot["ty"])) or []

        if self.check_spot is not None:
            cx, cy = self.level.tile_center(self.check_spot["tx"],
                                            self.check_spot["ty"])
            if math.hypot(cx - self.x, cy - self.y) < 26:
                self.facing = "down"
                self.check_timer += dt
                if self.check_timer >= 0.75:
                    if self._resolve_hide_check(player, self.check_spot):
                        return
                    self.checked.add((self.check_spot["tx"], self.check_spot["ty"]))
                    self.check_spot = None
                    self.check_timer = 0.0
                return
            if self.path:
                self._step(dt, self.patrol_speed * 1.2)
            else:
                self.check_spot = None
            return

        # Сүүлд харсан газар руу
        if self.last_seen is not None and self.tile() != self.last_seen:
            if not self.path:
                self.path = find_path(self.level, self.tile(), self.last_seen) or []
            if self.path:
                self._step(dt, self.patrol_speed * 1.2)
                return
        # Ойр орчимд тэнэж шалгана
        if not self.path:
            self.target = self._room_center_near(self.tile(), 4)
            self.path = find_path(self.level, self.tile(), self.target) or []
        self._step(dt, self.patrol_speed)

    def _pick_hide_spot(self):
        if not self.level.hide_spots:
            return None
        origin = self.last_seen or self.tile()

        def distance(spot):
            return abs(spot["tx"] - origin[0]) + abs(spot["ty"] - origin[1])

        options = [spot for spot in self.level.hide_spots
                   if (spot["tx"], spot["ty"]) not in self.checked
                   and distance(spot) <= 7]
        if not options:
            return None
        options.sort(key=distance)
        return options[0]

    def _resolve_hide_check(self, player, spot):
        """Нуух газрыг шалгана — тоглогч тэнд байвал баригдана."""
        if not player.hidden or player.hide_spot is not spot:
            return False
        chance = self.level.hide_chance + self.spec["hide"] + self.hide_bonus
        if self.rng.random() < chance:
            self.caught_here = True
            return True
        return False

    def sees_now(self):
        """Сүүлд шалгасан харц (HUD/тестэд)."""
        return self.sees_player

    def _update_patrol(self, dt):
        if self.path:
            self._step(dt, self.patrol_speed)
            if self.path:
                return
        self.idle -= dt
        if self.idle > 0:
            # Зогсоод эргэн тойрноо ажиглана
            self.facing = ["left", "right", "up", "down"][int(self.anim * 2) % 4]
            return
        self.target = self._pick_patrol_target()
        self.path = find_path(self.level, self.tile(), self.target) or []
        self.idle = self.rng.uniform(1.2, 3.2)
        self.repath_timer = 0.0


# ----------------------------------------------------------------------
# ОЛОН МАНГАСЫГ ЗАЙДЛАХ
# ----------------------------------------------------------------------
def separate(monsters, rng=None):
    """Мангасууд нэг цэг дээр бөөгнөрөхгүй, хоорондоо зай барина."""
    rng = rng or random.Random()
    for i, a in enumerate(monsters):
        for b in monsters[i + 1:]:
            dx = b.x - a.x
            dy = b.y - a.y
            dist = math.hypot(dx, dy)
            if dist <= 0.01:
                ax, ay = a.x, a.y
                bx, by = b.x, b.y
                a.x -= 23.0
                a.y -= 4.0
                b.x += 23.0
                b.y += 4.0
                if a._hits_wall():
                    a.x, a.y = ax, ay
                if b._hits_wall():
                    b.x, b.y = bx, by
                continue
            if dist >= 46.0:
                continue
            push = (46.0 - dist) / 2.0
            ux, uy = dx / dist, dy / dist
            ax, ay = a.x, a.y
            bx, by = b.x, b.y
            a.x -= ux * push
            a.y -= uy * push
            b.x += ux * push
            b.y += uy * push
            if a._hits_wall():
                a.x, a.y = ax, ay
            if b._hits_wall():
                b.x, b.y = bx, by
