"""check_game.py — ESCAPE THE HOUSE 2.0-ийг шалгах програм.

Ажиллуулах:
    python3 check_game.py

Юу шалгах вэ:
  1. Түвшин бүрийн газрын зураг, өрөө, хаалга, эд зүйл, мангас.
  2. Оньсогын дараалал (түлхүүр -> FUSE -> цахилгаан -> сейф -> гарах)
     үнэхээр ажиллаж, түвшин бүр дуусах боломжтой эсэх.
  3. Камер, том газрын зураг дээрх мөргөлдөөн.
  4. Тэсвэр (stamina), гүйх/алхах хурд.
  5. Мангасын AI: patrol/suspicious/chase/search, хана нэвтрэхгүй байх,
     олон мангас зэрэг ажиллах, хоорондоо зай барих.
  6. Нуугдах механизм.
  7. Jumpscare, GAME OVER, reset.
  8. Pause/resume/restart, түвшин шилжих.
  9. Дуугүй горим, гүйцэтгэл (FPS).

График цонх нээхгүй, дуу гаргахгүйгээр ажиллана.
"""

import math
import os
import random
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame  # noqa: E402

import entities  # noqa: E402
import level_data  # noqa: E402
import ui  # noqa: E402
from settings import (RUN_SPEED, STAMINA_MAX, STAMINA_RECOVER_GATE,  # noqa: E402
                      TILE, WALK_SPEED)

failures = []
total = 0


def check(condition, message):
    global total
    total += 1
    if condition:
        print("  OK    " + message)
    else:
        print("  FAIL  " + message)
        failures.append(message)


class FakeKeys:
    """pygame.key.get_pressed()-ийн оронд хэрэглэх энгийн объект."""

    def __init__(self, *keys):
        self.keys = set(keys)

    def __getitem__(self, key):
        return key in self.keys


def teleport(player, level, tx, ty):
    player.x, player.y = level.tile_center(tx, ty)
    if player.hidden:
        player.hidden = False
        player.hide_spot = None


def open_plain_doors(level):
    for door in level.doors.values():
        if door.kind == "door":
            door.open = True


# ----------------------------------------------------------------------
# 1. ГАЗРЫН ЗУРГИЙН ШАЛГАЛТ
# ----------------------------------------------------------------------
EXPECTED = [
    (32, 20, 1, 3, 150.0, 165.0, 0.10),
    (44, 30, 2, 4, 175.0, 140.0, 0.20),
    (56, 40, 3, 6, 195.0, 115.0, 0.35),
    (72, 50, 4, 8, 215.0, 95.0, 0.50),
    (90, 60, 5, 10, 245.0, 80.0, 0.65),
]


def check_maps():
    print("\n== 1. Газрын зураг, түвшний тохиргоо ==")
    for index, data in enumerate(level_data.LEVEL_CONFIGS):
        w, h, monsters, pickups, speed, light, hide = EXPECTED[index]
        print("-- LEVEL %d: %s" % (index + 1, data["name"]))
        check(data["w"] == w and data["h"] == h,
              "газрын зураг %dx%d" % (w, h))
        check(len(data["monsters"]) == monsters, "мангасын тоо %d" % monsters)
        check(abs(data["speed"] - speed) < 0.01, "мангасын хурд %.0f" % speed)
        check(abs(data["light"] - light) < 0.01, "гэрлийн радиус %.0f" % light)
        check(abs(data["hide_chance"] - hide) < 0.001,
              "нуух газар шалгах магадлал %.0f%%" % (hide * 100))

        level = level_data.Level(index, seed=4242 + index)
        check(len(level.grid) == h, "мөрийн тоо %d" % h)
        check(all(len(row) == w for row in level.grid),
              "мөр бүр %d тэмдэгт" % w)
        check(level.player_start is not None
              and level.char(*level.player_start) != "#",
              "тоглогчийн эхлэл шал дээр")
        check(level.exit is not None, "гарах гол хаалга байгаа")
        check(len(level.rooms) >= 4, "өрөөний тоо %d (>=4)" % len(level.rooms))
        check(len(level.doors) >= 3, "хаалганы тоо %d" % len(level.doors))
        check(len(level.hide_spots) >= 3,
              "нуух газрын тоо %d" % len(level.hide_spots))
        check(len(level.monster_spawns) == monsters,
              "мангасын байрлал %d" % len(level.monster_spawns))
        for spawn in level.monster_spawns:
            check(level.char(spawn["tx"], spawn["ty"]) != "#",
                  "%s шал дээр эхэлнэ" % spawn["kind"])
        collectible = len(level.items) + (1 if level.safe else 0)
        check(collectible == pickups,
              "цуглуулах зүйл %d (мангасгүй)" % collectible)
        check(level.panel is not None or level.gate_door is None,
              "цахилгааны самбар зөв тохиргоотой")

        # Бүх эд зүйл, багаж, гарц (бүх түгжээ нээгдсэн үед) хүрч болно
        unlocked = level.reachable_tiles(has_key=True, power=True)
        for item in level.items:
            check((item["tx"], item["ty"]) in unlocked,
                  "'%s' хүрч болох газарт" % item["name"])
        for device in level.devices:
            check((device["tx"], device["ty"]) in unlocked,
                  "%s төхөөрөмж хүрч болох газарт" % device["kind"])
        ex = level.exit
        neighbours = [(ex.tx + 1, ex.ty), (ex.tx - 1, ex.ty),
                      (ex.tx, ex.ty + 1), (ex.tx, ex.ty - 1)]
        check(any(n in unlocked for n in neighbours),
              "гарах хаалганы хажууд шал байгаа")

        # Оньсогын хараат байдал: key/fuse/code эхний хэсэгт, safe ард
        first = level.reachable_tiles()
        if level.key_door is not None:
            key_item = level.item_named(level.quest["key"])
            check(key_item is not None
                  and (key_item["tx"], key_item["ty"]) in first,
                  "түлхүүр нээлттэй хэсэгт байна")
            fuse = level.item_named(level.quest["fuse"])
            check(fuse is not None
                  and (fuse["tx"], fuse["ty"]) not in first,
                  "FUSE түгжээтэй өрөөн дотор байна")
            if level.gate_door is not None:
                check(not level.gate_door.open, "цахилгаан хаалга хаалттай эхэлнэ")
        if data["safe"]:
            check(level.safe is not None, "сейф үүссэн")
            check(level.gate_door is not None, "цахилгаан хаалга үүссэн")
        if level.safe is not None:
            check((level.safe["tx"], level.safe["ty"]) not in first,
                  "сейф цахилгаангүйгээр хүрэхгүй газарт")
            check(level.panel is not None,
                  "цахилгааны самбар байгаа")
            check((level.panel["tx"], level.panel["ty"]) in first,
                  "цахилгааны самбар нээлттэй хэсэгт")


# ----------------------------------------------------------------------
# 2. ОНЬСОГЫГ БҮРЭН ШИЙДЭХ
# ----------------------------------------------------------------------
def solve_level(game, index):
    """Түвшин бүрийг бодит тоглоомын үйлдлээр (E, самбар, сейф) дуусгана.

    Алхам бүрийн өмнө тухайн зүйл хүрч болох эсэхийг BFS-ээр шалгана.
    """
    game.start_level(index, seed=4242 + index)
    level = game.level
    player = game.player
    quest = level.quest

    check(not level.exit_ready(player), "эхэнд гол хаалга цоожтой")

    def take(name):
        item = level.item_named(name)
        if item is None:
            return False
        reach = level.reachable_tiles(has_key=bool(level.key_door
                                                   and level.key_door.kind == "door"),
                                      power=level.power_on)
        if (item["tx"], item["ty"]) not in reach:
            return False
        teleport(player, level, item["tx"], item["ty"])
        game.update_prompt()
        game.interact()
        return item["taken"]

    # --- түлхүүр ---
    if level.key_door is not None:
        check(take(quest["key"]), "түлхүүр авсан (%s)" % quest["key"])
        check(player.has(quest["key"]), "түлхүүр багажид орсон")
        game.use_door(level.key_door)
        check(level.key_door.kind == "door" and level.key_door.open,
              "түлхүүрээр түгжээтэй хаалга нээгдсэн")

    # --- FUSE, CODE ---
    check(take(quest["fuse"]), "FUSE авсан")
    if quest["code"]:
        check(take(quest["code"]), "SAFE CODE авсан")

    # --- цахилгаан ---
    if level.panel is not None:
        key_open = bool(level.key_door and level.key_door.kind == "door")
        reach = level.reachable_tiles(has_key=key_open, power=level.power_on)
        check((level.panel["tx"], level.panel["ty"]) in reach,
              "цахилгааны самбарт хүрч байна")
        game.use_panel(level.panel)
        check(level.power_on, "цахилгаан сэргэсэн")
        check(level.gate_door is None or level.gate_door.open,
              "цахилгаан хаалга нээгдсэн")

    # --- сейф / эцсийн түлхүүр ---
    if level.safe is not None:
        reach = level.reachable_tiles(has_key=True, power=True)
        check((level.safe["tx"], level.safe["ty"]) in reach,
              "сейф хүрч болох газарт")
        game.use_safe(level.safe)
        check(player.has(quest["final"]), "эцсийн түлхүүр гарт байна")
    else:
        check(take(quest["final"]), "эцсийн түлхүүр авсан")

    # --- memory (trinket) ---
    reach = level.reachable_tiles(has_key=True, power=True)
    for item in list(level.items):
        if item["kind"] != "trinket":
            continue
        check((item["tx"], item["ty"]) in reach,
              "'%s' хүрч болох газарт" % item["name"])
        take(item["name"])
        check(item["taken"], "'%s' цугларсан" % item["name"])

    check(level.exit_ready(player), "бүх шаардлага хангагдсан")
    check(level.objective(player) == "ESCAPE THROUGH THE MAIN DOOR",
          "зорилго: гарах хаалга")

    # --- гарах ---
    game.use_door(level.exit)
    last = index == level_data.level_count() - 1
    check(game.state == ("win" if last else "level_done"),
          "түвшин %d дууссан" % (index + 1))


def check_quests():
    print("\n== 2. Оньсого ба түвшин дуусгах ==")
    from main import Game
    game = Game()
    for index in range(level_data.level_count()):
        print("-- LEVEL %d" % (index + 1))
        solve_level(game, index)


# ----------------------------------------------------------------------
# 3. КАМЕР
# ----------------------------------------------------------------------
def check_camera():
    print("\n== 3. Камер ==")
    from main import Game
    game = Game()
    game.start_level(4, seed=99)
    level = game.level
    player = game.player

    check(level.static is None, "static зураг зурахаас өмнө хоосон")
    ui.build_level_surface(level)
    check(level.static is not None, "static зураг үүссэн")
    check(level.static.get_width() == level.pixel_width(),
          "static өргөн газрын зурагтай тэнцүү")

    # төвд
    tx = level.width // 2
    ty = level.height // 2
    teleport(player, level, tx, ty)
    for _ in range(60):
        game.update_camera(0.016)
    expected_x = max(0, min(level.pixel_width() - 1024, player.x - 512))
    expected_y = max(0, min(level.pixel_height() - 640, player.y - 320))
    check(abs(game.cam_x - expected_x) < 3, "камер х тэнхлэгээр тоглогчийг дагасан")
    check(abs(game.cam_y - expected_y) < 3, "камер у тэнхлэгээр тоглогчийг дагасан")

    # буланд — хязгаарлагдана
    teleport(player, level, 1, 1)
    for _ in range(120):
        game.update_camera(0.016)
    check(0 <= game.cam_x <= max(0, level.pixel_width() - 1024),
          "камер зүүн хязгаарт зогссон")
    check(0 <= game.cam_y <= max(0, level.pixel_height() - 640),
          "камер дээд хязгаарт зогссон")

    # smooth: нэг кадрт бүх зайг туулахгүй
    teleport(player, level, level.width - 2, level.height - 2)
    before = game.cam_x
    game.update_camera(0.016)
    target_x = max(0, min(level.pixel_width() - 1024, player.x - 512))
    check(abs(game.cam_x - target_x) > 1, "камер нэг кадрт бүрэн үсэрэхгүй")
    check(abs(game.cam_x - before) > 0, "камер аажмаар хөдөлж байна")

    # жижиг газрын зураг дээр камер 0
    game.start_level(0, seed=7)
    for _ in range(30):
        game.update_camera(0.016)
    check(game.cam_x == 0 and game.cam_y == 0,
          "жижиг газрын зурагт камер (0,0)")


# ----------------------------------------------------------------------
# 4. ТЭСВЭР, ХУРД, МӨРГӨЛДӨӨН
# ----------------------------------------------------------------------
def check_stamina():
    print("\n== 4. Тэсвэр ба хөдөлгөөн ==")
    from main import Game
    game = Game()
    game.start_level(0, seed=11)
    level = game.level
    player = game.player

    start_x = player.x
    for _ in range(60):
        player.update(0.016, FakeKeys(pygame.K_d), level)
    walk_distance = player.x - start_x
    check(walk_distance > 60, "тоглогч алхаж хөдөлсөн")

    player.reset(level)
    player.reset(level)
    start_x = player.x
    for _ in range(24):
        player.update(0.016, FakeKeys(pygame.K_d, pygame.K_LSHIFT), level)
    run_distance = player.x - start_x
    player.reset(level)
    start_x = player.x
    for _ in range(24):
        player.update(0.016, FakeKeys(pygame.K_d), level)
    short_walk = player.x - start_x
    check(run_distance > short_walk, "гүйх нь алхахаас хурдан")

    player.reset(level)
    for _ in range(62):
        player.update(0.016, FakeKeys(pygame.K_d, pygame.K_LSHIFT), level)
    check(player.stamina < STAMINA_MAX - 15,
          "гүйх үед тэсвэр хорогдсон (%.1f)" % player.stamina)
    check(player.running, "тэсвэртэй үед гүйж байна")

    # тэсвэр дуусах
    player.stamina = 0.4
    player.update(0.05, FakeKeys(pygame.K_d, pygame.K_LSHIFT), level)
    check(player.exhausted, "тэсвэр дуусахад ядарсан төлөв")
    check(not player.running, "ядарсан үед гүйхгүй")
    player.stamina = 10.0
    player.update(0.016, FakeKeys(pygame.K_d, pygame.K_LSHIFT), level)
    check(not player.running, "30-аас доош тэсвэртэй гүйхгүй")
    player.stamina = STAMINA_RECOVER_GATE + 1
    player.update(0.016, FakeKeys(pygame.K_d), level)
    check(not player.exhausted, "тэсвэр 30 хүрэхэд дахин гүйж болно")

    # зогсож амрах
    player.reset(level)
    player.stamina = 20.0
    for _ in range(60):
        player.update(0.016, FakeKeys(), level)
    check(player.stamina > 35, "зогсож байхдаа тэсвэр нөхөгдсөн")

    player.stamina = 20.0
    for _ in range(60):
        player.update(0.016, FakeKeys(pygame.K_w), level)
    walk_regen = player.stamina
    check(walk_regen > 20 + 60 * 0.016 * 8,
          "алхах үед ч тэсвэр нөхөгдөнө")

    # хана
    game.start_level(4, seed=55)
    level = game.level
    player = game.player
    for _ in range(400):
        player.update(0.016, FakeKeys(pygame.K_a), level)
    px = int(player.x) // TILE
    py = int(player.y) // TILE
    check(not level.blocks_move(px, py), "тоглогч хананд ороогүй")
    check(player.x > TILE, "зүүн хана тоглогчийг зогсоосон")


# ----------------------------------------------------------------------
# 5. МАНГАСЫН AI
# ----------------------------------------------------------------------
def check_ai():
    print("\n== 5. Мангасын AI ==")
    from main import Game
    game = Game()
    game.start_level(0, seed=21)
    level = game.level
    player = game.player
    monster = game.monsters[0]
    monster.grace = 0.0

    # харж байна -> chase
    spawn = level.monster_spawns[0]
    teleport(player, level, spawn["tx"] + 1, spawn["ty"])
    monster.vision_timer = 0.0
    for _ in range(4):
        monster.update(0.05, player, None, [monster], {})
    check(monster.state == "chase", "тоглогчийг хараад хөөж эхэлсэн")

    # алдсан -> search
    player.hidden = True
    player.hide_spot = {"kind": "closet", "tx": 0, "ty": 0}
    monster.sees_player = False
    monster.vision_timer = 0.0
    monster.search_left = 0.2
    for _ in range(10):
        monster.update(0.05, player, None, [monster], {})
    check(monster.state in ("search", "patrol"),
          "тоглогчийг алдсан үед search/patrol")
    player.hidden = False

    # чимээ -> suspicious
    game.start_level(0, seed=22)
    level = game.level
    monster = game.monsters[0]
    monster.grace = 0.0
    far = level.monster_spawns[0]
    noise = (monster.x + 90, monster.y, 1.0)
    monster.hear_noise(noise)
    check(monster.state == "suspicious", "чимээ сонсоод шалгаж эхэлсэн")
    monster.vision_timer = 0.0
    monster.update(0.05, game.player, None, [monster], {})
    check(monster.target is not None, "чимээний байрлал зорилт болсон")

    # хаалга мангасыг хорино
    game.start_level(1, seed=33)
    level = game.level
    if level.key_door is not None:
        door = level.key_door
        check(level.blocks_move(door.tx, door.ty, for_monster=True),
              "түлхүүртэй хаалга мангасыг хорино")
        door.unlock()
        check(not level.blocks_move(door.tx, door.ty, for_monster=True),
              "нээгдсэн хаалгаар мангас алхаж чадна")

    plain = [d for d in level.doors.values() if d.kind == "door"]
    if plain:
        pdoor = plain[0]
        check(not level.blocks_move(pdoor.tx, pdoor.ty, for_monster=True),
              "энгийн хаалгыг мангас онгойлгож чадна")

    # олон мангас + хана нэвтрэхгүй байх
    game.start_level(4, seed=44)
    level = game.level
    player = game.player
    for monster in game.monsters:
        monster.grace = 0.0

    bad_tiles = 0
    for _ in range(600):
        game.update(0.016)
        if game.state != "play":
            break
        for monster in game.monsters:
            if monster._hits_wall():
                bad_tiles += 1
    check(bad_tiles == 0, "мангас 600 кадрт хана нэвтрээгүй")
    check(len(game.monsters) == 5, "5 мангас зэрэг ажиллаж байна")
    positions = {(round(m.x), round(m.y)) for m in game.monsters}
    check(len(positions) == len(game.monsters),
          "мангасууд нэг цэг дээр бөөгнөрөөгүй")

    # separate шууд шалгах
    game.start_level(4, seed=45)
    a = game.monsters[0]
    b = game.monsters[1]
    b.x, b.y = a.x, a.y
    entities.separate([a, b], random.Random(1))
    check(math.hypot(a.x - b.x, a.y - b.y) > 20,
          "separate мангасуудыг зайлуулсан")

    # search үед нуух газар шалгах
    game.start_level(1, seed=46)
    level = game.level
    player = game.player
    monster = game.monsters[0]
    monster.grace = 0.0
    spot = level.hide_spots[0]
    teleport(player, level, spot["tx"], spot["ty"])
    player.hidden = True
    player.hide_spot = spot
    monster.rng = random.Random(1)
    monster.rng.random = lambda: 0.0
    caught = monster._resolve_hide_check(player, spot)
    check(caught, "мангас нуугдсан тоглогчийг олж чадна")
    monster.rng = random.Random(1)
    monster.rng.random = lambda: 0.999
    check(not monster._resolve_hide_check(player, spot),
          "магадлал муу үед олж чадахгүй")


# ----------------------------------------------------------------------
# 6. НУУГДАХ
# ----------------------------------------------------------------------
def check_hiding():
    print("\n== 6. Нуугдах ==")
    from main import Game
    game = Game()
    game.start_level(1, seed=51)
    level = game.level
    player = game.player
    monster = game.monsters[0]
    monster.grace = 0.0

    spot = level.hide_spots[0]
    teleport(player, level, spot["tx"], spot["ty"])
    game.update_prompt()
    check("[E] HIDE" in game.prompt, "нуух газрын сануулга гарсан")
    game.interact()
    check(player.hidden, "тоглогч нуугдсан")
    check(not monster.can_see(player), "нуугдсан тоглогчийг харж чадахгүй")

    teleport(player, level, spot["tx"], spot["ty"])
    player.hidden = True
    player.hide_spot = spot
    check(game.player.find_interaction(level)[0] == "unhide",
          "E товч нуухаас гаргана")
    game.interact()
    check(not player.hidden, "тоглогч нуухаас гарсан")

    # харж байхад нуугдвал мангас шалгана
    teleport(player, level, spot["tx"], spot["ty"])
    neighbour = None
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if not level.blocks_move(spot["tx"] + dx, spot["ty"] + dy):
            neighbour = (spot["tx"] + dx, spot["ty"] + dy)
            break
    check(neighbour is not None, "нуух газрын хажууд шал байгаа")
    if neighbour is not None:
        monster.x, monster.y = level.tile_center(*neighbour)
        monster.sees_player = True
        monster.vision_timer = 0.2
        game.hide_player(spot)
        check(player.hidden, "нуугдсан")
        check(monster.state == "search", "харсан мангас хайж эхэлсэн")


# ----------------------------------------------------------------------
# 7. JUMPSCARE, GAME OVER, RESET
# ----------------------------------------------------------------------
def check_jumpscare_and_reset():
    print("\n== 7. Jumpscare ба reset ==")
    from main import Game, JUMPSCARE, GAME_OVER, PLAY, PAUSE, LEVEL_DONE
    game = Game()
    game.start_level(2, seed=61)
    level = game.level
    player = game.player

    game.fear = 0.8
    player.stamina = 5.0
    player.inventory.append("TEST ITEM")

    game.start_jumpscare(game.monsters[0])
    check(game.state == JUMPSCARE, "jumpscare төлөв эхэлсэн")
    check(game.jumpscare_intensity > 0, "jumpscare хүч тохируулагдсан")
    game.update_jumpscare(1.0)
    check(game.state == JUMPSCARE, "1 секундэд дуусаагүй")
    ui.draw_jumpscare(game.screen, 0.5, "hunter", 1.0)
    check(True, "jumpscare зураг алдаагүй")
    game.update_jumpscare(1.2)
    check(game.state == GAME_OVER, "jumpscare дуусаад GAME OVER")

    # reset
    game.do_over_action("retry")
    check(game.state == PLAY, "TRY AGAIN тоглоом руу буцсан")
    check(game.player.stamina == STAMINA_MAX, "тэсвэр бүрэн сэргэсэн")
    check(not game.player.inventory, "багаж цэвэрлэгдсэн")
    check(game.fear == 0.0, "айдас 0 болсон")
    check(all(m.grace > 0 for m in game.monsters),
          "мангасууд дахин эхэлсэн")
    check(game.player.x == level.player_start[0] * TILE + TILE // 2
          or abs(game.player.x - (game.level.player_start[0] * TILE + TILE // 2)) < 2,
          "тоглогч эхлэх цэг дээр")

    # pause / resume / restart
    game.state = PLAY
    game.do_pause_action("restart")
    check(game.state == PLAY and game.player.stamina == STAMINA_MAX,
          "restart level ажилласан")
    game.state = PAUSE
    game.do_pause_action("resume")
    check(game.state == PLAY, "resume ажилласан")


# ----------------------------------------------------------------------
# 8. ТҮВШИН ШИЛЖИХ, ДУУ, ДЭЛГЭЦ
# ----------------------------------------------------------------------
def check_transitions_and_audio():
    print("\n== 8. Түвшин шилжих, дуу, дэлгэц ==")
    from main import Game, MENU, HOWTO, SETTINGS, PLAY, GAME_OVER, LEVEL_DONE, WIN
    game = Game()

    game.start_level(0, seed=71)
    game.player.inventory.append("OLD THING")
    game.fear = 0.5
    game.start_level(1, seed=72)
    check(not game.player.inventory, "түвшин шилжихэд багаж үлдээгүй")
    check(game.fear == 0.0, "түвшин шилжихэд айдас 0")
    check(len(game.monsters) == 2, "шинэ түвшний мангасууд")
    check(all(m.state == "patrol" for m in game.monsters),
          "мангасууд patrol төлөвөөс эхэлсэн")

    # дуугүй горим
    ok_before = game.audio.ok
    game.audio.ok = False
    game.update(0.016)
    game.audio.play("step")
    game.audio.play_at("mstep", 10, 10, 0, 0)
    game.audio.set_chase(True)
    check(True, "дууны төхөөрөмжгүй үед алдаагүй")
    game.audio.ok = ok_before
    game.audio.set_chase(False)

    # бүх дэлгэц зурагдана
    for state in (MENU, HOWTO, SETTINGS, PLAY, GAME_OVER, LEVEL_DONE, WIN):
        game.state = state
        if state in (GAME_OVER, LEVEL_DONE):
            game.start_level(0, seed=73)
            game.state = state
        try:
            game.draw()
            ok = True
        except Exception as exc:  # noqa: BLE001
            ok = False
            print("     алдаа:", exc)
        check(ok, "%s дэлгэц зурагдсан" % state)

    # settings үйлдлүүд
    game.settings_menu.set_items(game.settings_items())
    game.do_settings_action("toggle_shake")
    check(game.settings_shake is False, "screen shake унтарсан")
    game.do_settings_action("toggle_shake")
    game.do_settings_action("toggle_jumpscare")
    check(game.jumpscare_intensity < 1.0, "jumpscare хүч багассан")
    game.do_settings_action("toggle_jumpscare")
    check(game.jumpscare_intensity == 1.0, "jumpscare хүч бүрэн")


# ----------------------------------------------------------------------
# 9. ГҮЙЦЭТГЭЛ
# ----------------------------------------------------------------------
def check_performance():
    print("\n== 9. Гүйцэтгэл ==")
    from main import Game
    game = Game()
    game.start_level(4, seed=81)
    ui.build_level_surface(game.level)

    frames = 90
    start = time.time()
    for _ in range(frames):
        game.t += 0.016
        game.update(0.016)
        game.draw()
    elapsed = time.time() - start
    per_frame = elapsed / frames * 1000.0
    print("     дундаж %.2f мс/кадр (L5, %d мангас)" % (per_frame, len(game.monsters)))
    check(per_frame < 33.0, "90 кадрт дундаж %.1f мс (< 33 мс)" % per_frame)

    # pathfinding хямд эсэх
    level = game.level
    start = time.time()
    for _ in range(40):
        entities.find_path(level, level.player_start, (level.width - 2, level.height - 2))
    find_ms = (time.time() - start) / 40 * 1000.0
    print("     BFS дундаж %.2f мс" % find_ms)
    check(find_ms < 40.0, "BFS нэг удаа %.1f мс (< 40 мс)" % find_ms)


# ----------------------------------------------------------------------
def main():
    print("== ESCAPE THE HOUSE 2.0 — ШАЛГАЛТ ==")
    check_maps()
    check_quests()
    check_camera()
    check_stamina()
    check_ai()
    check_hiding()
    check_jumpscare_and_reset()
    check_transitions_and_audio()
    check_performance()

    print()
    if failures:
        print("НИЙТ %d ШАЛГАЛТ, %d АЛДАА:" % (total, len(failures)))
        for name in failures:
            print("   - " + name)
        sys.exit(1)

    print("БҮГД ЗӨВ — %d шалгалт амжилттай." % total)


if __name__ == "__main__":
    main()
