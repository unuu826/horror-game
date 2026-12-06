"""ESCAPE THE HOUSE 2.0 — тоглоомын гол файл.

Ажиллуулах:
    python3 main.py        (macOS / Linux)
    python main.py         (Windows)

Энэ файл нь төлөвүүдийг (цэс, тоглоом, pause, jumpscare, game over)
удирдаж, тоглогч, мангас, камер, дуу, гэрлийг нэг дор ажиллуулна.
"""

import asyncio
import math
import random

import pygame

import entities
import level_data
import ui
from audio import AudioManager
from settings import (BLACK, FPS, GOLD, GREY, HUD_H, RED, SCREEN_H, SCREEN_W,
                      TITLE, VIEW_H, VIEW_W, WHITE)

# ---------- Төлөвүүд ----------
MENU = "menu"
HOWTO = "howto"
SETTINGS = "settings"
PLAY = "play"
PAUSE = "pause"
JUMPSCARE = "jumpscare"
GAME_OVER = "game_over"
LEVEL_DONE = "level_done"
WIN = "win"


def _clamp(value, low, high):
    return max(low, min(high, value))


class Game:
    def __init__(self):
        pygame.mixer.pre_init(22050, -16, 2, 512)
        pygame.init()
        pygame.display.set_caption(TITLE)
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        self.clock = pygame.time.Clock()

        self.audio = AudioManager()
        self.audio.init()
        self.audio.set_music(True)
        self.audio.play_ambient(True)

        self.t = 0.0
        self.running = True
        self.state = MENU
        self.rng = random.Random()
        self.max_level = 0
        self.key_provider = None      # тест/бот товчнууд өгөх дэгээ

        self.level = None
        self.player = None
        self.monsters = []
        self.level_index = 0

        self.message = ""
        self.message_timer = 0.0
        self.menu_note = ""
        self.prompt = ""
        self.fear = 0.0
        self.beat_timer = 0.6
        self.breath_timer = 1.0
        self.distant_timer = 7.0
        self.noise = None
        self.door_noise = None

        self.cam_x = 0.0
        self.cam_y = 0.0
        self.shake_timer = 0.0

        self.jumpscare_t = 0.0
        self.jumpscare_dur = 2.1
        self.jumpscare_kind = "hunter"
        self.snapshot = None

        self.settings_shake = True
        self.jumpscare_intensity = 1.0

        # Анхаар: play_surf-д alpha суваг ЗААВАЛ байхгүй байх ёстой.
        # macOS дээр энгийн pygame.Surface() нь дэлгэцийн форматыг (alpha
        # масоктой) өвлөдөг. Тэгвэл гэрэл/манан/сүүдрийн тунгалаг давхаргууд
        # alpha-г 0 болгож, дараагийн blit нь RGB-г бүрэн дарж, өрөөнүүд хар
        # болдог. RGB-only формат зааж өгснөөр blend үргэлж зөв ажиллана.
        self.play_surf = pygame.Surface((VIEW_W, VIEW_H), 0, 32,
                                        (0x00FF0000, 0x0000FF00, 0x000000FF, 0))
        self.dark_surf = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
        self.mask_surf = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
        self.glow_surf = pygame.Surface((VIEW_W, VIEW_H))

        self.build_menus()

    # ------------------------------------------------------------------
    # Цэснүүд
    # ------------------------------------------------------------------
    def build_menus(self):
        self.main_menu = ui.Menu([
            ("PLAY", "play"),
            ("CONTINUE", "continue"),
            ("SETTINGS", "settings"),
            ("HOW TO PLAY", "howto"),
            ("QUIT", "quit"),
        ], top=378, gap=48)

        self.pause_menu = ui.Menu([
            ("RESUME", "resume"),
            ("RESTART LEVEL", "restart"),
            ("MAIN MENU", "menu"),
        ], top=320)

        self.over_menu = ui.Menu([
            ("TRY AGAIN", "retry"),
            ("MAIN MENU", "menu"),
            ("QUIT", "quit"),
        ], top=396)

        self.done_menu = ui.Menu([
            ("NEXT LEVEL", "next"),
            ("PLAY AGAIN", "retry"),
            ("MAIN MENU", "menu"),
        ], top=372)

        self.win_menu = ui.Menu([
            ("PLAY AGAIN", "replay"),
            ("MAIN MENU", "menu"),
        ], top=436)

        self.howto_back = ui.Menu([("BACK", "back")], top=650)
        self.settings_menu = ui.Menu(self.settings_items(), top=318, gap=46)

    def settings_items(self):
        return [
            ("SOUND: " + ("ON" if self.audio.sfx_on else "OFF"), "toggle_sfx"),
            ("MUSIC: " + ("ON" if self.audio.music_on else "OFF"), "toggle_music"),
            ("VOLUME: %d%%" % int(round(self.audio.volume * 100)), "volume"),
            ("SCREEN SHAKE: " + ("ON" if self.settings_shake else "OFF"), "toggle_shake"),
            ("JUMPSCARE: " + ("FULL" if self.jumpscare_intensity > 0.8 else "REDUCED"),
             "toggle_jumpscare"),
            ("BACK", "back"),
        ]

    # ------------------------------------------------------------------
    # Үндсэн давталт
    # ------------------------------------------------------------------
    async def run(self):
        # pygbag (вэб хувилбар) шаарддаг: кадр бүрийн төгсгөлд удирдлагыг
        # хөтөч рүү буцаана. Ширээний Python дээр ч зөв ажиллана.
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            self.t += dt
            self.handle_events()
            self.update(dt)
            self.draw()
            pygame.display.flip()
            await asyncio.sleep(0)
        pygame.quit()

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return

            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if self.state == PLAY:
                    self.state = PAUSE
                    self.pause_menu.selected = 0
                    continue
                if self.state == PAUSE:
                    self.state = PLAY
                    continue
                if self.state in (HOWTO, SETTINGS):
                    self.state = MENU
                    continue

            if self.state == MENU:
                action = self.main_menu.handle_event(event)
                if action:
                    self.do_menu_action(action)

            elif self.state == SETTINGS:
                action = self.settings_menu.handle_event(event)
                if action:
                    self.do_settings_action(action)

            elif self.state == HOWTO:
                if self.howto_back.handle_event(event) == "back":
                    self.state = MENU

            elif self.state == PLAY:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_e:
                    self.interact()

            elif self.state == PAUSE:
                action = self.pause_menu.handle_event(event)
                if action:
                    self.do_pause_action(action)

            elif self.state == LEVEL_DONE:
                action = self.done_menu.handle_event(event)
                if action:
                    self.do_done_action(action)

            elif self.state == GAME_OVER:
                action = self.over_menu.handle_event(event)
                if action:
                    self.do_over_action(action)

            elif self.state == WIN:
                action = self.win_menu.handle_event(event)
                if action:
                    self.do_win_action(action)

    # ------------------------------------------------------------------
    # Цэсний үйлдлүүд
    # ------------------------------------------------------------------
    def do_menu_action(self, action):
        if action == "play":
            self.start_level(0)
        elif action == "continue":
            if self.max_level > 0:
                self.start_level(self.max_level)
            else:
                self.menu_note = "NO SAVED NIGHT — START A NEW GAME"
                self.menu_note_timer = 2.6
        elif action == "settings":
            self.settings_menu.set_items(self.settings_items())
            self.settings_menu.selected = 0
            self.state = SETTINGS
        elif action == "howto":
            self.state = HOWTO
        elif action == "quit":
            self.running = False

    def do_settings_action(self, action):
        audio = self.audio
        if action == "toggle_sfx":
            audio.sfx_on = not audio.sfx_on
            audio.play("pickup", 0.7)
        elif action == "toggle_music":
            audio.set_music(not audio.music_on)
        elif action == "volume":
            steps = [0.3, 0.55, 0.8, 1.0]
            current = audio.volume
            nxt = next((v for v in steps if v > current + 0.01), steps[0])
            audio.set_volume(nxt)
            audio.play("pickup", 0.7)
        elif action == "toggle_shake":
            self.settings_shake = not self.settings_shake
        elif action == "toggle_jumpscare":
            self.jumpscare_intensity = 0.45 if self.jumpscare_intensity > 0.8 else 1.0
        elif action == "back":
            self.state = MENU
        self.settings_menu.set_items(self.settings_items())

    def do_pause_action(self, action):
        if action == "resume":
            self.state = PLAY
        elif action == "restart":
            self.start_level(self.level_index)
        elif action == "menu":
            self.level = None
            self.monsters = []
            self.audio.set_chase(False)
            self.state = MENU

    def do_done_action(self, action):
        if action == "next":
            self.start_level(self.level_index + 1)
        elif action == "retry":
            self.start_level(self.level_index)
        elif action == "menu":
            self.state = MENU

    def do_over_action(self, action):
        if action == "retry":
            self.start_level(self.level_index)
        elif action == "menu":
            self.level = None
            self.monsters = []
            self.state = MENU
        elif action == "quit":
            self.running = False

    def do_win_action(self, action):
        if action == "replay":
            self.start_level(0)
        elif action == "menu":
            self.state = MENU

    # ------------------------------------------------------------------
    # Түвшин эхлэх
    # ------------------------------------------------------------------
    def start_level(self, index, seed=None):
        index = max(0, min(index, level_data.level_count() - 1))
        level = level_data.Level(index, seed=seed)
        self.level = level
        self.level_index = index
        self.max_level = max(self.max_level, index)
        self.player = entities.Player(level)

        self.monsters = []
        for i, spawn in enumerate(level.monster_spawns):
            self.monsters.append(entities.Monster(
                level, spawn["kind"], spawn["tx"], spawn["ty"],
                self.rng, phase=i * 0.37))

        self.fear = 0.0
        self.beat_timer = 0.8
        self.breath_timer = 1.4
        self.distant_timer = 7.0
        self.noise = None
        self.door_noise = None
        self.prompt = ""
        self.message = ""
        self.message_timer = 0.0
        self.jumpscare_t = 0.0
        self.snapshot = None
        self.audio.set_chase(False)

        self.cam_x, self.cam_y = self.camera_target()
        self.state = PLAY
        self.say("LEVEL %d — %s" % (index + 1, level.name), 3.4)
        self.say_hint = level.hint_text

    def say(self, text, seconds=2.6):
        self.message = text
        self.message_timer = seconds

    # ------------------------------------------------------------------
    # Шинэчлэл
    # ------------------------------------------------------------------
    def update(self, dt):
        if self.message_timer > 0:
            self.message_timer -= dt
        if getattr(self, "menu_note_timer", 0) > 0:
            self.menu_note_timer -= dt

        if self.state == PLAY:
            self.update_play(dt)
        elif self.state == JUMPSCARE:
            self.update_jumpscare(dt)

        for door in (self.level.doors.values() if self.level else ()):
            door.update(dt)

    # ------------------------------------------------------------------
    # Тоглоомын шинэчлэл
    # ------------------------------------------------------------------
    def update_play(self, dt):
        level = self.level
        if not level:
            return
        player = self.player

        keys = self.key_provider() if self.key_provider else pygame.key.get_pressed()
        moved = player.update(dt, keys, level)

        # ---------- Чимээ ----------
        if moved:
            player.step_timer += dt
            interval = 0.28 if player.running else 0.44
            if player.step_timer >= interval:
                player.step_timer = 0.0
                strength = player.noise_strength()
                self.noise = (player.x, player.y, strength)
                volume = 0.5 if player.running else 0.3
                self.audio.play("step", volume)
                if player.running:
                    self.audio.play_at("step", player.x, player.y,
                                       player.x, player.y, 400, 0.35)
        else:
            player.step_timer = 0.0

        # Ядарсан үед амьсгалын чимээ мангаст сонсогдоно
        if player.exhausted and not player.hidden:
            if player.breath_timer <= 0:
                player.breath_timer = 1.5
                self.noise = (player.x, player.y, 0.18)

        # ---------- Мангас ----------
        caught = False
        catcher = None
        for monster in self.monsters:
            if monster.update(dt, player, self.noise, self.monsters,
                              {"door": self.on_monster_door}):
                caught = True
                catcher = monster
                break
        entities.separate(self.monsters, self.rng)
        self.noise = None

        if caught:
            self.start_jumpscare(catcher)
            return

        # ---------- Мангасын хөлийн чимээ (байршилтай) ----------
        for monster in self.monsters:
            if monster.moving:
                monster.step_timer += dt
                interval = 0.34 if monster.state == "chase" else 0.58
                if monster.step_timer >= interval:
                    monster.step_timer = 0.0
                    self.audio.play_at("mstep", monster.x, monster.y,
                                       player.x, player.y, 820,
                                       0.95 if monster.state == "chase" else 0.7,
                                       cooldown=0.02)

        # ---------- Айдас ----------
        self.update_fear(dt)

        # ---------- Дуу ----------
        self.update_audio(dt)

        # ---------- Камер ----------
        self.update_camera(dt)

        # ---------- Харилцах боломж ----------
        self.update_prompt()

    def update_fear(self, dt):
        player = self.player
        monsters = self.monsters

        nearest = 9999.0
        chasing = False
        seen = False
        for monster in monsters:
            dist = math.hypot(monster.x - player.x, monster.y - player.y)
            nearest = min(nearest, dist)
            if monster.state == "chase":
                chasing = True
            if monster.sees_now():
                seen = True

        dread = max(0.0, 1.0 - nearest / 520.0)
        target = 0.55 * dread
        if chasing:
            target += 0.18
        if seen:
            target += 0.12
        target += 0.08 * (self.level.darkness / 255.0)
        if player.stamina < 25:
            target += 0.08
        if player.hidden:
            target *= 0.82
        target = min(1.0, target)

        self.fear += (target - self.fear) * min(1.0, dt * 1.7)
        self.fear = _clamp(self.fear, 0.0, 1.0)

        if chasing or (seen and nearest < 260):
            self.audio.set_chase(True)
        elif not chasing:
            self.audio.set_chase(False)

    def update_audio(self, dt):
        player = self.player
        # Зүрхний цохилт
        self.beat_timer -= dt
        if self.beat_timer <= 0:
            self.beat_timer = max(0.34, 1.25 - 0.95 * self.fear)
            if self.fear > 0.12:
                self.audio.play("beat", 0.3 + 0.65 * self.fear)

        # Амьсгал
        self.breath_timer -= dt
        if self.breath_timer <= 0:
            self.breath_timer = max(0.9, 2.0 - 1.0 * self.fear)
            if self.fear > 0.45 or player.stamina < 30:
                self.audio.play("breath", 0.3 + 0.4 * self.fear)

        # Алсаас сонсогдох чимээ
        self.distant_timer -= dt
        if self.distant_timer <= 0:
            self.distant_timer = self.rng.uniform(7.0, 14.0)
            map_w = self.level.pixel_width()
            map_h = self.level.pixel_height()
            self.audio.play_at("distant",
                               self.rng.uniform(0, map_w),
                               self.rng.uniform(0, map_h),
                               player.x, player.y, 1400, 0.4)

        # Мангас ойрхон үед архирах
        if self.fear > 0.6 and self.rng.random() < dt * 0.35:
            monster = self.monsters[0] if self.monsters else None
            if monster is not None:
                self.audio.play_at("growl", monster.x, monster.y,
                                   player.x, player.y, 700, 0.6)

    # ------------------------------------------------------------------
    # Камер
    # ------------------------------------------------------------------
    def camera_target(self):
        level = self.level
        if not level:
            return 0.0, 0.0
        tx = self.player.x - VIEW_W / 2.0
        ty = self.player.y - VIEW_H / 2.0
        max_x = max(0, level.pixel_width() - VIEW_W)
        max_y = max(0, level.pixel_height() - VIEW_H)
        return _clamp(tx, 0, max_x), _clamp(ty, 0, max_y)

    def update_camera(self, dt):
        tx, ty = self.camera_target()
        k = min(1.0, dt * 7.0)
        self.cam_x += (tx - self.cam_x) * k
        self.cam_y += (ty - self.cam_y) * k

    def camera_offsets(self):
        """Зурахад ашиглах камер (чичиргээтэй)."""
        level = self.level
        if not level:
            return 0, 0
        shake_x = shake_y = 0.0
        if self.settings_shake:
            amp = (1.0 + 3.2 * self.fear)
            shake_x = self.rng.uniform(-amp, amp)
            shake_y = self.rng.uniform(-amp, amp)
        max_x = max(0, level.pixel_width() - VIEW_W)
        max_y = max(0, level.pixel_height() - VIEW_H)
        return (int(_clamp(self.cam_x + shake_x, 0, max_x)),
                int(_clamp(self.cam_y + shake_y, 0, max_y)))

    # ------------------------------------------------------------------
    # Харилцах
    # ------------------------------------------------------------------
    def update_prompt(self):
        player = self.player
        if player.hidden:
            self.prompt = "[E] COME OUT"
            return

        self.prompt = ""
        hit = player.find_interaction(self.level)
        if not hit:
            return
        kind, obj = hit
        if kind == "item":
            self.prompt = "[E] TAKE " + obj["name"]
        elif kind == "panel":
            self.prompt = "[E] POWER PANEL"
        elif kind == "safe":
            self.prompt = "[E] OPEN THE SAFE"
        elif kind == "hide":
            self.prompt = "[E] HIDE"
        elif kind == "door":
            if obj.is_exit:
                if self.level.exit_ready(player):
                    self.prompt = "[E] ESCAPE"
                else:
                    self.prompt = "[E] LOCKED"
            elif obj.kind == "key":
                self.prompt = "[E] LOCKED DOOR"
            elif obj.kind == "power":
                self.prompt = "[E] NO POWER"
            else:
                self.prompt = "[E] CLOSE DOOR" if obj.open else "[E] OPEN DOOR"

    def interact(self):
        level = self.level
        player = self.player
        hit = player.find_interaction(level)
        if not hit:
            return
        kind, obj = hit

        if kind == "item":
            obj["taken"] = True
            player.inventory.append(obj["name"])
            self.audio.play("pickup", 0.9)
            self.say("TAKEN: " + obj["name"], 2.4)
            if level.exit_ready(player):
                self.say("THE MAIN DOOR IS UNLOCKED — GET OUT", 3.4)

        elif kind == "panel":
            self.use_panel(obj)

        elif kind == "safe":
            self.use_safe(obj)

        elif kind == "hide":
            self.hide_player(obj)

        elif kind == "unhide":
            player.hidden = False
            player.hide_spot = None
            self.audio.play("door", 0.3)
            self.emit_noise(player.x, player.y, 0.4)

        elif kind == "door":
            self.use_door(obj)

    def use_panel(self, device):
        level = self.level
        player = self.player
        if device["used"]:
            self.say("THE POWER IS ALREADY ON", 2.2)
            return
        if not player.has(level.quest["fuse"]):
            self.say("THE PANEL NEEDS A FUSE", 2.6)
            self.audio.play("door", 0.4)
            return
        device["used"] = True
        level.power_on = True
        if level.gate_door is not None:
            level.gate_door.unlock()
        self.audio.play("power", 0.9)
        self.audio.play("slam", 0.5)
        self.say("POWER RESTORED — A LOCKED DOOR OPENED", 3.6)
        self.emit_noise(player.x, player.y, 0.8)

    def use_safe(self, device):
        level = self.level
        player = self.player
        if device["used"]:
            self.say("THE SAFE IS EMPTY", 2.2)
            return
        if not level.power_on:
            self.say("THE SAFE HAS NO POWER", 2.6)
            self.audio.play("door", 0.4)
            return
        code = level.quest["code"]
        if code and not player.has(code):
            self.say("THE SAFE NEEDS A CODE: " + code, 3.0)
            self.audio.play("door", 0.4)
            return
        device["used"] = True
        final = level.quest["final"]
        player.inventory.append(final)
        self.audio.play("unlock", 0.95)
        self.say("YOU FOUND THE " + final, 3.2)
        if level.exit_ready(player):
            self.say("THE MAIN DOOR IS UNLOCKED — GET OUT", 3.6)

    def use_door(self, door):
        level = self.level
        player = self.player
        if door.is_exit:
            if level.exit_ready(player):
                self.level_complete()
            else:
                missing = level.exit_missing(player)
                self.audio.play("door", 0.5)
                self.say("LOCKED — STILL NEEDED: " + ", ".join(missing[:3]), 3.2)
            return

        if door.kind == "key":
            if player.has(level.quest["key"]):
                door.unlock()
                self.audio.play("unlock", 0.9)
                self.say("THE DOOR OPENS", 2.2)
                self.emit_noise(player.x, player.y, 0.6)
            else:
                self.audio.play("door", 0.45)
                self.say("LOCKED — FIND THE " + level.quest["key"], 2.8)
            return

        if door.kind == "power":
            if level.power_on:
                door.unlock()
                self.audio.play("door", 0.7)
            else:
                self.audio.play("door", 0.45)
                self.say("NO POWER — THE PANEL NEEDS A FUSE", 2.8)
            return

        door.open = not door.open
        self.audio.play("slam" if not door.open else "door", 0.55)
        self.emit_noise(player.x, player.y, 0.55 if door.open else 0.7)

    def hide_player(self, spot):
        player = self.player
        # Нуугдахын өмнө мангас харж байсан бол тухайн газрыг шалгана.
        watchers = [m for m in self.monsters if m.can_see(player)]
        player.hidden = True
        player.hide_spot = spot
        cx, cy = self.level.tile_center(spot["tx"], spot["ty"])
        player.x = float(cx)
        player.y = float(cy)
        player.running = False
        for monster in watchers:
            monster.noticed_hide(spot)
        self.audio.play("door", 0.35)
        if watchers:
            self.say("IT SAW YOU HIDE — MOVE WHEN IT LEAVES", 3.2)
        else:
            self.say("HIDING — STAY QUIET. IT MAY CHECK HERE", 3.2)

    def emit_noise(self, x, y, strength):
        self.door_noise = (x, y, strength)
        self.noise = (x, y, strength)

    def on_monster_door(self, monster):
        self.audio.play_at("door", monster.x, monster.y,
                           self.player.x, self.player.y, 700, 0.8)

    # ------------------------------------------------------------------
    # Jumpscare
    # ------------------------------------------------------------------
    def start_jumpscare(self, monster):
        self.jumpscare_t = 0.0
        self.jumpscare_kind = monster.kind if monster is not None else "hunter"
        self.jumpscare_dur = 2.1
        self.state = JUMPSCARE
        self.audio.set_chase(False)
        self.audio.play("sting", 1.0)
        self.audio.play("laugh", 0.85)
        self.snapshot = self.play_surf.copy()

    def update_jumpscare(self, dt):
        self.jumpscare_t += dt
        if self.jumpscare_t >= self.jumpscare_dur:
            self.jumpscare_t = self.jumpscare_dur
            self.over_menu.selected = 0
            self.state = GAME_OVER

    # ------------------------------------------------------------------
    # Тоглоом дуусах / ялах
    # ------------------------------------------------------------------
    def level_complete(self):
        self.audio.play("unlock", 0.9)
        if self.level_index >= level_data.level_count() - 1:
            self.audio.play("win", 0.9)
            self.win_menu.selected = 0
            self.state = WIN
        else:
            self.done_menu.selected = 0
            self.state = LEVEL_DONE

    # ------------------------------------------------------------------
    # ЗУРАХ
    # ------------------------------------------------------------------
    def draw(self):
        if self.state == MENU:
            self.draw_menu()
        elif self.state == HOWTO:
            self.draw_howto()
        elif self.state == SETTINGS:
            self.draw_settings()
        elif self.state == WIN:
            self.draw_win()
        elif self.state == JUMPSCARE:
            self.draw_jumpscare_scene()
        else:
            self.draw_play()
            if self.state == PAUSE:
                self.draw_overlay_panel("PAUSED", self.pause_menu)
            elif self.state == LEVEL_DONE:
                subtitle = (level_data.LEVEL_CONFIGS[self.level_index + 1]["hint"]
                            if self.level_index + 1 < level_data.level_count()
                            else "")
                self.draw_overlay_panel("LEVEL COMPLETED", self.done_menu, subtitle)
            elif self.state == GAME_OVER:
                self.draw_overlay_panel("GAME OVER", self.over_menu,
                                        "It found you in the dark.", RED)

    def draw_play(self):
        self.screen.fill(BLACK)
        level = self.level
        if not level:
            return

        if level.static is None:
            ui.build_level_surface(level)

        self.play_surf.fill((10, 10, 12))
        cam = self.camera_offsets()
        self.cam_draw = cam

        area = pygame.Rect(cam[0], cam[1], VIEW_W, VIEW_H)
        self.play_surf.blit(level.static, (0, 0), area=area)

        ui.draw_doors(self.play_surf, level, cam, self.player)
        ui.draw_items(self.play_surf, level, self.t, cam)
        ui.draw_devices(self.play_surf, level, self.t, cam)
        ui.draw_hide_highlight(self.play_surf, level, self.player, cam)

        for monster in self.monsters:
            ui.draw_monster(self.play_surf, monster, self.t, cam)
        ui.draw_player(self.play_surf, self.player, self.t, cam)

        ui.draw_lighting(self.play_surf, level, self.player, cam,
                         self.dark_surf, self.mask_surf, self.glow_surf,
                         self.t, self.fear)
        for monster in self.monsters:
            ui.draw_monster_eyes(self.play_surf, monster, self.player, cam)
        ui.draw_fog(self.play_surf, self.t)
        ui.draw_vignette(self.play_surf, self.fear, self.t)
        ui.draw_prompt(self.play_surf, self.player, self.prompt, cam)

        self.screen.blit(self.play_surf, (0, HUD_H))
        ui.draw_hud(self.screen, level, self.player, self.fear)
        ui.draw_message(self.screen, self.message, self.message_timer)

        if self.message_timer > 0 and self.message.startswith("LEVEL"):
            hint = getattr(self, "say_hint", "")
            if hint:
                ui.draw_text(self.screen, hint, 15, (150, 146, 138),
                             center=(SCREEN_W // 2, HUD_H + 30))

    def draw_jumpscare_scene(self):
        self.screen.fill((0, 0, 0))
        progress = self.jumpscare_t / self.jumpscare_dur
        if self.snapshot is not None:
            self.screen.blit(self.snapshot, (0, HUD_H))
            shade = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
            shade.fill((0, 0, 0, int(40 + 180 * min(1.0, progress * 1.7))))
            self.screen.blit(shade, (0, 0))
        ui.draw_jumpscare(self.screen, progress, self.jumpscare_kind,
                          self.jumpscare_intensity, fill=False)

    def draw_overlay_panel(self, title, menu, subtitle=None, color=GOLD):
        overlay = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        overlay.fill((6, 5, 8, 200))
        self.screen.blit(overlay, (0, 0))

        ui.draw_text(self.screen, title, 46, color,
                     center=(SCREEN_W // 2, 190), bold=True, shadow=(0, 0, 0))
        if subtitle:
            ui.draw_text(self.screen, subtitle, 17, GREY,
                         center=(SCREEN_W // 2, 238))
        menu.draw(self.screen)

    def draw_scrim(self, rect, alpha=176):
        panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        panel.fill((8, 7, 11, alpha))
        pygame.draw.rect(panel, (122, 104, 76, 90), panel.get_rect(), 1)
        self.screen.blit(panel, rect.topleft)

    def draw_menu(self):
        ui.draw_menu_background(self.screen, self.t)
        self.draw_scrim(pygame.Rect(SCREEN_W // 2 - 236, 344, 472, 268), 250)
        ui.draw_text(self.screen, "ESCAPE", 82, (234, 228, 212),
                     center=(SCREEN_W // 2, 112), bold=True, shadow=(0, 0, 0))
        ui.draw_text(self.screen, "THE HOUSE", 54, RED,
                     center=(SCREEN_W // 2, 186), bold=True, shadow=(0, 0, 0))
        ui.draw_text(self.screen, "2.0  —  five nights, five hunters", 16, GREY,
                     center=(SCREEN_W // 2, 232))
        self.main_menu.draw(self.screen)
        ui.draw_text(self.screen,
                     "WASD / ARROWS move   ·   E use   ·   SHIFT run   ·   ESC pause",
                     14, (126, 124, 122), center=(SCREEN_W // 2, SCREEN_H - 26))
        if getattr(self, "menu_note_timer", 0) > 0 and self.menu_note:
            ui.draw_text(self.screen, self.menu_note, 16, (216, 174, 108),
                         center=(SCREEN_W // 2, 600))

    def draw_howto(self):
        ui.draw_menu_background(self.screen, self.t)
        ui.draw_text(self.screen, "HOW TO PLAY", 42, GOLD,
                     center=(SCREEN_W // 2, 70), bold=True, shadow=(0, 0, 0))
        self.draw_scrim(pygame.Rect(62, 116, 900, 470), 196)

        lines = [
            ("GOAL", "Find the key, restore the power, open the safe, escape."),
            ("MOVE", "W A S D  or  ARROW KEYS.  ESC pauses."),
            ("RUN", "Hold SHIFT. Running drains STAMINA and monsters hear it."),
            ("SOUND", "The Listener follows noise. Walk when it is near."),
            ("HIDE", "Press E on a closet, bed, tub or crate. Not always safe."),
            ("MONSTERS", "Walls block sight. Some hunt by sound, some wait."),
            ("PUZZLE", "KEY -> FUSE -> POWER PANEL -> SAFE -> FINAL KEY."),
            ("DARK", "Your light is small. Learn the rooms or get lost."),
        ]
        y = 146
        for head, body in lines:
            ui.draw_text(self.screen, head, 17, GOLD, topleft=(100, y), bold=True)
            ui.draw_text(self.screen, body, 17, WHITE, topleft=(244, y))
            y += 54

        self.howto_back.draw(self.screen)

    def draw_settings(self):
        ui.draw_menu_background(self.screen, self.t)
        ui.draw_text(self.screen, "SETTINGS", 42, GOLD,
                     center=(SCREEN_W // 2, 150), bold=True, shadow=(0, 0, 0))
        self.draw_scrim(pygame.Rect(SCREEN_W // 2 - 268, 280, 536, 320))
        self.settings_menu.draw(self.screen)
        ui.draw_text(self.screen, "ENTER / click to change   ·   ESC to go back",
                     15, GREY, center=(SCREEN_W // 2, 572))

    def draw_win(self):
        self.screen.fill((9, 12, 18))

        glow = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        for i in range(22, 0, -1):
            pygame.draw.circle(glow, (250, 208, 130, 5), (SCREEN_W // 2, 168), i * 42)
        self.screen.blit(glow, (0, 0))

        shade = pygame.Surface((SCREEN_W, 260), pygame.SRCALPHA)
        for y in range(260):
            shade.fill((6, 8, 12, int(130 * y / 260)), (0, y, SCREEN_W, 1))
        self.screen.blit(shade, (0, SCREEN_H - 260))

        ui.draw_text(self.screen, "YOU ESCAPED!", 72, GOLD,
                     center=(SCREEN_W // 2, 176), bold=True, shadow=(0, 0, 0))
        ui.draw_text(self.screen, "Five nights are over. The house is behind you.",
                     21, WHITE, center=(SCREEN_W // 2, 252))
        ui.draw_text(self.screen, "Thanks for playing ESCAPE THE HOUSE 2.0",
                     16, GREY, center=(SCREEN_W // 2, 300))
        self.win_menu.draw(self.screen)


# ----------------------------------------------------------------------
# ЭХЛҮҮЛЭХ
# ----------------------------------------------------------------------
def main():
    asyncio.run(Game().run())


if __name__ == "__main__":
    main()
