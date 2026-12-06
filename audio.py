"""Дуу ба хөгжим.

Бүх дуу програмаар үүсгэгддэг — интернэт эсвэл дууны файл хэрэггүй.
Хэрэв `assets/sounds/` хавтаст ижил нэртэй .wav файл байвал түүнийг
ашиглана (жишээ: assets/sounds/wind.wav).

2.0 хувилбарт:
  * Мангас зүүн талд байвал зүүн чихэнд, баруун талд байвал баруун
    чихэнд илүү чанга сонсогдоно (stereo pan).
  * Мангас холдох тусам дуу нь суларна.
  * Хөөцөлдөөний үед тусдаа хөгжим аажмаар орж ирнэ.

Ямар ч файл байхгүй, эсвэл компьютерт дууны төхөөрөмж байхгүй бол
тоглоом унахгүй — зүгээр л дуугүй ажиллана.
"""

import array
import math
import os
import random

import pygame

RATE = 22050                      # секундэд дээж
HERE = os.path.dirname(os.path.abspath(__file__))
SOUND_DIR = os.path.join(HERE, "assets", "sounds")

_CACHE = {}                       # нэг удаа үүсгэсэн дуунууд (хурдны төлөө)


# ----------------------------------------------------------------------
# Туслах функцууд
# ----------------------------------------------------------------------
def _make(samples):
    """-1..1 хоорондын тоон жагсаалтыг pygame Sound болгоно."""
    buf = array.array("h")
    for value in samples:
        value = max(-1.0, min(1.0, value))
        v = int(value * 30000)
        buf.append(v)      # зүүн
        buf.append(v)      # баруун
    return pygame.mixer.Sound(buffer=buf.tobytes())


def _tone_seq(notes, note_len=0.16, volume=0.4, decay=6.0):
    """Дараалсан богино ноотууд (эд зүйл авах, ялах гэх мэт)."""
    total = int(RATE * (note_len * len(notes) + 0.35))
    out = [0.0] * total
    for k, freq in enumerate(notes):
        start = int(k * note_len * RATE)
        length = int((note_len + 0.3) * RATE)
        for j in range(length):
            idx = start + j
            if idx >= total:
                break
            t = j / RATE
            env = math.exp(-decay * t) * min(1.0, t * 200.0)
            out[idx] += volume * env * (math.sin(2 * math.pi * freq * t)
                                        + 0.25 * math.sin(4 * math.pi * freq * t))
    return out


# ----------------------------------------------------------------------
# Дуу үүсгэгчид
# ----------------------------------------------------------------------
def _wind(seconds=5.0):
    """Салхины чимээ (шүүлтүүрээр намсгасан шуугиан)."""
    n = int(RATE * seconds)
    rng = random.Random(7)
    out = [0.0] * n
    low = 0.0
    for i in range(n):
        low += (rng.uniform(-1.0, 1.0) - low) * 0.02
        swell = 0.45 + 0.25 * math.sin(2 * math.pi * (i / n) * 2)
        out[i] = low * 1.7 * swell
    return out


def _creak(seconds=0.8):
    """Хаалганы шаржигнах дуу."""
    n = int(RATE * seconds)
    rng = random.Random(11)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / n
        freq = 420 - 250 * t + 14 * math.sin(2 * math.pi * t * 7)
        phase += 2 * math.pi * freq / RATE
        env = min(1.0, t * 12) * (1 - t) ** 0.8
        out[i] = (math.sin(phase) * 0.5 + rng.uniform(-0.3, 0.3)) * env * 0.7
    return out


def _step():
    """Тоглогчийн алхмын чимээ."""
    n = int(RATE * 0.12)
    out = [0.0] * n
    for i in range(n):
        t = i / n
        env = (1 - t) ** 3
        out[i] = (math.sin(2 * math.pi * 95 * i / RATE) * 0.6
                  + math.sin(2 * math.pi * 165 * i / RATE) * 0.2) * env * 0.55
    return out


def _heavy_step():
    """Мангасын хүнд хөлийн чимээ."""
    n = int(RATE * 0.28)
    out = [0.0] * n
    rng = random.Random(5)
    for i in range(n):
        t = i / RATE
        env = math.exp(-14 * t)
        thud = math.sin(2 * math.pi * 48 * t) * 0.9
        grit = rng.uniform(-1.0, 1.0) * 0.35 * math.exp(-35 * t)
        out[i] = (thud + grit) * env
    return out


def _breath():
    """Амьсгалын чимээ."""
    n = int(RATE * 0.9)
    out = [0.0] * n
    rng = random.Random(13)
    low = 0.0
    for i in range(n):
        t = i / n
        low += (rng.uniform(-1.0, 1.0) - low) * 0.12
        env = math.sin(math.pi * t) ** 1.4
        out[i] = low * env * 0.8
    return out


def _beat():
    """Зүрхний цохилт."""
    n = int(RATE * 0.45)
    out = [0.0] * n
    for i in range(n):
        t = i / RATE
        out[i] = math.sin(2 * math.pi * 52 * t) * math.exp(-9 * t) * 0.9
    start = int(RATE * 0.20)
    for i in range(start, n):
        t = (i - start) / RATE
        out[i] += math.sin(2 * math.pi * 44 * t) * math.exp(-12 * t) * 0.55
    return out


def _growl(seconds=1.5):
    """Мангасын архирах чимээ."""
    n = int(RATE * seconds)
    rng = random.Random(3)
    out = [0.0] * n
    phase = 0.0
    low = 0.0
    for i in range(n):
        t = i / n
        freq = 66 - 18 * t + 6 * math.sin(2 * math.pi * t * 3)
        phase += 2 * math.pi * freq / RATE
        tone = (math.sin(phase) + 0.5 * math.sin(phase * 1.5)
                + 0.25 * math.sin(phase * 2.5))
        low += (rng.uniform(-1.0, 1.0) - low) * 0.05
        env = math.sin(math.pi * min(1.0, t * 1.2)) ** 1.5
        out[i] = (tone * 0.35 + low * 0.7) * env * 0.8
    return out


def _laugh(seconds=1.6):
    """Мангасын аймшигтай инээд."""
    n = int(RATE * seconds)
    out = [0.0] * n
    for i in range(n):
        t = i / RATE
        tn = i / n
        pulse = 0.5 + 0.5 * math.cos(2 * math.pi * 6.5 * t)
        vibrato = 1.0 + 0.04 * math.sin(2 * math.pi * 11 * t)
        f0 = (210 - 60 * tn) * vibrato
        tone = (math.sin(2 * math.pi * f0 * t)
                + 0.6 * math.sin(2 * math.pi * f0 * 1.5 * t)
                + 0.3 * math.sin(2 * math.pi * f0 * 2.2 * t))
        env = (0.25 + 0.75 * pulse) * math.sin(math.pi * min(1.0, tn * 1.1))
        out[i] = tone * env * 0.28
    return out


def _sting(seconds=1.4):
    """Баригдсан үеийн аймшигтай авиа."""
    n = int(RATE * seconds)
    out = [0.0] * n
    rng = random.Random(17)
    for i in range(n):
        t = i / RATE
        tn = i / n
        freq = 320 - 190 * tn
        value = (math.sin(2 * math.pi * freq * t)
                 + 0.7 * math.sin(2 * math.pi * freq * 1.48 * t)
                 + 0.5 * math.sin(2 * math.pi * freq * 0.5 * t)
                 + rng.uniform(-1.0, 1.0) * 0.25)
        out[i] = value * 0.3 * math.exp(-2.0 * t)
    return out


def _slam():
    """Хаалга хүчтэй хаагдах дуу."""
    n = int(RATE * 0.5)
    out = [0.0] * n
    rng = random.Random(19)
    low = 0.0
    for i in range(n):
        t = i / RATE
        low += (rng.uniform(-1.0, 1.0) - low) * 0.25
        out[i] = (math.sin(2 * math.pi * 62 * t) * 0.8
                  + low * 0.9) * math.exp(-11 * t)
    return out


def _wood():
    """Мод шаржигнах чимээ."""
    n = int(RATE * 0.6)
    out = [0.0] * n
    rng = random.Random(23)
    for i in range(n):
        t = i / RATE
        if rng.random() < 0.02:
            out[i] = rng.uniform(-0.6, 0.6) * math.exp(-2.5 * t)
        else:
            out[i] = out[i - 1] * 0.92 if i else 0.0
    return out


def _distant():
    """Алсаас сонсогдох үл мэдэгдэх чимээ."""
    n = int(RATE * 2.4)
    out = [0.0] * n
    for i in range(n):
        t = i / RATE
        tn = i / n
        env = math.sin(math.pi * tn) ** 2
        tone = (0.5 * math.sin(2 * math.pi * 58 * t + 0.6)
                + 0.3 * math.sin(2 * math.pi * 87 * t)
                + 0.16 * math.sin(2 * math.pi * 131 * t + 1.2))
        out[i] = tone * env * 0.22
    return out


def _power():
    """Цахилгаан сэргэх дуу."""
    n = int(RATE * 1.2)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / RATE
        tn = i / n
        freq = 55 + 110 * tn
        phase += 2 * math.pi * freq / RATE
        hum = math.sin(phase) + 0.5 * math.sin(phase * 2.0)
        out[i] = hum * 0.32 * min(1.0, tn * 4.0)
    return out


def _music_ambient(seconds=9.0):
    """Аажмаар давтагдах аймшигтай аялгуу (loop)."""
    n = int(RATE * seconds)
    out = [0.0] * n
    for i in range(n):
        t = i / RATE
        drone = (0.16 * math.sin(2 * math.pi * 55 * t)
                 + 0.10 * math.sin(2 * math.pi * 82.4 * t)
                 + 0.05 * math.sin(2 * math.pi * 110.0 * t + 0.4))
        out[i] = drone * (0.8 + 0.2 * math.sin(2 * math.pi * t / seconds))

    notes = [220.0, 261.6, 329.6, 392.0, 329.6, 261.6]
    for k, freq in enumerate(notes):
        start = int(k * seconds / len(notes) * RATE)
        length = int(0.9 * RATE)
        for j in range(length):
            idx = start + j
            if idx >= n:
                break
            t = j / RATE
            env = math.exp(-3.0 * t) * min(1.0, t * 40.0)
            out[idx] += 0.09 * env * (math.sin(2 * math.pi * freq * t)
                                      + 0.3 * math.sin(4 * math.pi * freq * t))
    return out


def _music_chase(seconds=6.0):
    """Хөөцөлдөөний хөгжим — хурдан, түгшүүртэй."""
    n = int(RATE * seconds)
    out = [0.0] * n
    for i in range(n):
        t = i / RATE
        pulse = 0.5 + 0.5 * math.sin(2 * math.pi * 3.4 * t)
        bass = math.sin(2 * math.pi * 49 * t) * (0.35 + 0.25 * pulse)
        stab = math.sin(2 * math.pi * 233 * t) * 0.08 * (0.5 + 0.5 * math.sin(2 * math.pi * 6.8 * t))
        diss = math.sin(2 * math.pi * 247 * t) * 0.06
        noise = 0.02 * math.sin(2 * math.pi * 1234 * t) * pulse
        out[i] = bass + stab + diss + noise
    return out


# ----------------------------------------------------------------------
# ДУУНЫ МЕНЕЖЕР
# ----------------------------------------------------------------------
class AudioManager:
    """Бүх дууг удирдана: эффект, хөгжим, байршилтай дуу."""

    def __init__(self):
        self.ok = False
        self.sfx_on = True
        self.music_on = True
        self.volume = 0.8
        self.sounds = {}
        self.music = None
        self.chase_music = None
        self.music_channel = None
        self.ambient_channel = None
        self.chase_channel = None
        self._chase_on = False
        self._last_play = {}
        self._builders = {
            "wind": _wind,
            "step": _step,
            "mstep": _heavy_step,
            "breath": _breath,
            "beat": _beat,
            "door": _creak,
            "slam": _slam,
            "wood": _wood,
            "distant": _distant,
            "growl": _growl,
            "laugh": _laugh,
            "sting": _sting,
            "power": _power,
            "pickup": lambda: _tone_seq((660.0, 880.0), 0.10, 0.32, 9.0),
            "unlock": lambda: _tone_seq((523.0, 659.0, 784.0, 1047.0), 0.16, 0.35, 5.0),
            "win": lambda: _tone_seq((523.0, 659.0, 784.0, 1047.0, 1319.0), 0.22, 0.38, 3.0),
        }

    # ---------- Эхлэх ----------
    def init(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(RATE, -16, 2, 512)
            pygame.mixer.set_num_channels(16)
            self.ok = True
        except Exception as exc:
            print("[audio] Дуу асаах боломжгүй (тоглоом дуугүй ажиллана):", exc)
            self.ok = False
            return

        for name, builder in self._builders.items():
            snd = self._load_override(name)
            if snd is None:
                snd = _CACHE.get(name)
                if snd is None:
                    try:
                        snd = _make(builder())
                    except Exception as exc:
                        print("[audio] '%s' дуу үүсгэж чадсангүй: %s" % (name, exc))
                        snd = None
                    else:
                        _CACHE[name] = snd
            if snd is not None:
                self.sounds[name] = snd

        self.music = self._load_override("music")
        if self.music is None:
            self.music = _CACHE.get("music")
            if self.music is None:
                self.music = _make(_music_ambient())
                _CACHE["music"] = self.music

        self.chase_music = self._load_override("chase")
        if self.chase_music is None:
            self.chase_music = _CACHE.get("chase")
            if self.chase_music is None:
                self.chase_music = _make(_music_chase())
                _CACHE["chase"] = self.chase_music

        self.music_channel = pygame.mixer.Channel(0)
        self.ambient_channel = pygame.mixer.Channel(1)
        self.chase_channel = pygame.mixer.Channel(2)
        self.set_volume(self.volume)

    def _load_override(self, name):
        """assets/sounds/<name>.wav байвал түүнийг ашигла."""
        path = os.path.join(SOUND_DIR, name + ".wav")
        if not os.path.isfile(path):
            return None
        try:
            return pygame.mixer.Sound(path)
        except Exception as exc:
            print("[audio] %s файлыг уншиж чадсангүй: %s" % (path, exc))
            return None

    # ---------- Тохиргоо ----------
    def set_volume(self, value):
        self.volume = max(0.0, min(1.0, value))
        if not self.ok:
            return
        for snd in self.sounds.values():
            snd.set_volume(self.volume)
        if self.music is not None:
            self.music.set_volume(self.volume * 0.7)
        if self.chase_music is not None:
            self.chase_music.set_volume(self.volume * 0.8)

    def set_music(self, on):
        self.music_on = on
        if not self.ok or self.music is None or self.music_channel is None:
            return
        if on:
            self.music_channel.play(self.music, loops=-1, fade_ms=800)
        else:
            self.music_channel.fadeout(400)

    # ---------- Тоглуулах ----------
    def play(self, name, volume=1.0):
        if not self.ok or not self.sfx_on:
            return
        snd = self.sounds.get(name)
        if snd is None:
            return
        try:
            snd.set_volume(self.volume * max(0.0, min(1.0, volume)))
            snd.play()
        except Exception:
            pass

    def play_at(self, name, x, y, listener_x, listener_y,
                max_dist=760.0, base=0.9, cooldown=0.06):
        """Байршилтай дуу: холдох тусам суларч, зүүн/баруун тийш эргэнэ."""
        if not self.ok or not self.sfx_on:
            return
        snd = self.sounds.get(name)
        if snd is None:
            return

        now = pygame.time.get_ticks()
        last = self._last_play.get(name, -100000)
        if now - last < cooldown * 1000:
            return
        self._last_play[name] = now

        dx = x - listener_x
        dy = y - listener_y
        dist = math.hypot(dx, dy)
        if dist > max_dist:
            return
        falloff = (1.0 - dist / max_dist) ** 2
        pan = max(-1.0, min(1.0, dx / max(1.0, max_dist * 0.55)))
        level = self.volume * base * falloff
        left = level * (1.0 - max(0.0, pan) * 0.75)
        right = level * (1.0 - max(0.0, -pan) * 0.75)
        try:
            channel = pygame.mixer.find_channel()
            if channel is None:
                return
            channel.play(snd)
            channel.set_volume(left, right)
        except Exception:
            pass

    def set_chase(self, on):
        """Хөөцөлдөөний хөгжим аажмаар оруулна / намдаана."""
        if not self.ok or self.chase_music is None or self.chase_channel is None:
            return
        if on == self._chase_on:
            return
        self._chase_on = on
        if on:
            self.chase_channel.play(self.chase_music, loops=-1, fade_ms=650)
        else:
            self.chase_channel.fadeout(1400)

    def play_ambient(self, on=True):
        """Салхины чимээг давтан тоглуулна."""
        if not self.ok or self.ambient_channel is None:
            return
        snd = self.sounds.get("wind")
        if snd is None:
            return
        if on:
            snd.set_volume(self.volume * 0.4)
            self.ambient_channel.play(snd, loops=-1, fade_ms=1500)
        else:
            self.ambient_channel.fadeout(800)
