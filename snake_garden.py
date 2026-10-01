"""
Snake & Garden
==============

A two-in-one toy game built with Pygame.

  * Bottom half : a classic grid-based Snake game. Steer the snake with the
                  arrow keys (or WASD) and eat the apples.
  * Top half    : a living garden that *reacts* to your play. Every apple the
                  snake eats plants a brand-new flower. Every few apples the
                  sky advances through the time of day (dawn -> day -> sunset
                  -> night -> dawn ...), the trees grow taller, and now and then
                  a butterfly appears.

Everything is drawn procedurally with Pygame primitives, so there are no image
or sound assets to download.

Controls
--------
  Arrow keys / WASD ... steer the snake
  SPACE ............... start / restart
  P ................... pause
  Esc / window close .. quit

Run it with:  python3 snake_garden.py
"""

import math
import os
import random
import sys
from collections import deque

import pygame

# --------------------------------------------------------------------------- #
#  Layout & constants
# --------------------------------------------------------------------------- #
CELL = 25                       # size of one snake grid cell, in pixels
GRID_COLS = 24                  # snake board width, in cells
GRID_ROWS = 16                  # snake board height, in cells

BOARD_W = CELL * GRID_COLS      # 600
BOARD_H = CELL * GRID_ROWS      # 400
GARDEN_H = 300                  # height of the garden area on top

WIDTH = BOARD_W                 # 600
HEIGHT = GARDEN_H + BOARD_H     # 700
BOARD_TOP = GARDEN_H            # y where the snake board begins

FPS = 60

# How quickly the snake steps, in milliseconds, and how it speeds up with score.
MOVE_MS_BASE = 135
MOVE_MS_MIN = 70
MOVE_MS_PER_APPLE = 3

# Garden progression.
APPLES_PER_TIME_ADVANCE = 3     # advance the time-of-day every N apples

# Directions (grid deltas).
UP = (0, -1)
DOWN = (0, 1)
LEFT = (-1, 0)
RIGHT = (1, 0)

# Snake colours.
SNAKE_BODY = (38, 96, 168)
SNAKE_BELLY = (96, 158, 226)
SNAKE_HEAD = (30, 78, 142)
EYE_WHITE = (245, 248, 255)
EYE_DARK = (20, 28, 44)

# Apple colours.
APPLE_RED = (224, 60, 66)
APPLE_DARK = (170, 36, 46)
APPLE_LEAF = (76, 175, 80)
APPLE_STEM = (110, 70, 40)

# Snake board checkerboard greens.
BOARD_LIGHT = (172, 214, 96)
BOARD_DARK = (162, 208, 86)
BOARD_EDGE = (70, 110, 50)

FLOWER_PALETTE = [
    (236, 80, 92),    # red
    (242, 132, 180),  # pink
    (172, 112, 222),  # purple
    (246, 162, 72),   # orange
    (250, 212, 86),   # yellow
    (250, 250, 250),  # white
    (112, 152, 236),  # blue
    (250, 122, 112),  # coral
]

BUTTERFLY_PALETTE = [
    (255, 138, 60),
    (255, 92, 140),
    (132, 120, 245),
    (90, 200, 220),
    (255, 205, 70),
]

# Time-of-day themes.  ``day_phase`` eases between consecutive themes, so the
# whole scene cross-fades smoothly as time advances.
THEMES = [
    {  # 0 - Dawn
        "sky_top": (150, 178, 224), "sky_bot": (255, 206, 180),
        "hill_back": (150, 180, 140), "hill_front": (110, 162, 110),
        "ground": (96, 142, 96), "sun": (255, 222, 172),
        "glow": (255, 200, 150), "cloud": (255, 240, 238),
    },
    {  # 1 - Day
        "sky_top": (92, 162, 234), "sky_bot": (176, 216, 246),
        "hill_back": (122, 192, 122), "hill_front": (80, 172, 92),
        "ground": (70, 152, 82), "sun": (255, 240, 150),
        "glow": (255, 245, 180), "cloud": (255, 255, 255),
    },
    {  # 2 - Sunset
        "sky_top": (74, 92, 162), "sky_bot": (255, 150, 92),
        "hill_back": (112, 110, 132), "hill_front": (92, 100, 112),
        "ground": (82, 90, 102), "sun": (255, 132, 82),
        "glow": (255, 162, 92), "cloud": (255, 200, 188),
    },
    {  # 3 - Night
        "sky_top": (14, 20, 50), "sky_bot": (40, 50, 96),
        "hill_back": (36, 46, 72), "hill_front": (28, 36, 58),
        "ground": (24, 32, 50), "sun": (236, 240, 220),
        "glow": (200, 210, 230), "cloud": (120, 130, 162),
    },
]

# --------------------------------------------------------------------------- #
#  Small helpers
# --------------------------------------------------------------------------- #


def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return (
        int(round(lerp(c1[0], c2[0], t))),
        int(round(lerp(c1[1], c2[1], t))),
        int(round(lerp(c1[2], c2[2], t))),
    )


def clampi(v, lo, hi):
    return max(lo, min(hi, v))


def scale_color(c, f):
    """Multiply a colour's brightness by ``f`` (clamped to 0..255)."""
    return (clampi(int(c[0] * f), 0, 255),
            clampi(int(c[1] * f), 0, 255),
            clampi(int(c[2] * f), 0, 255))


def opposite(d):
    return (-d[0], -d[1])


def draw_glow(surface, center, radius, color, layers=10, max_alpha=120):
    """Blit a soft radial glow centred on ``center``."""
    size = radius * 2
    glow = pygame.Surface((size, size), pygame.SRCALPHA)
    for i in range(layers, 0, -1):
        r = int(radius * i / layers)
        a = int(max_alpha * (1 - i / layers) ** 1.6) + 4
        pygame.draw.circle(glow, (*color, a), (radius, radius), r)
    surface.blit(glow, (center[0] - radius, center[1] - radius),
                 special_flags=pygame.BLEND_PREMULTIPLIED if False else 0)


# --------------------------------------------------------------------------- #
#  Garden
# --------------------------------------------------------------------------- #


class Flower:
    """A single flower that pops up and grows when planted."""

    __slots__ = ("x", "base_y", "kind", "color", "size", "scale", "phase")

    def __init__(self, x, base_y):
        self.x = x
        self.base_y = base_y
        self.kind = random.randint(0, 2)
        self.color = random.choice(FLOWER_PALETTE)
        # Flowers nearer the bottom read as "closer", so make them a touch bigger.
        depth = (base_y - (GARDEN_H - 80)) / 80.0
        self.size = lerp(0.75, 1.25, clampi(depth, 0.0, 1.0)) * random.uniform(0.9, 1.1)
        self.scale = 0.0                      # animates 0 -> 1 when planted
        self.phase = random.uniform(0, math.tau)

    def update(self, dt):
        if self.scale < 1.0:
            self.scale = min(1.0, self.scale + dt * 2.4)

    def draw(self, surf, t, daylight):
        s = self.size * (self.scale * (1.05 - 0.05 * self.scale))  # tiny overshoot
        if s <= 0.01:
            return
        sway = math.sin(t * 1.5 + self.phase) * 2.0 * s
        stem_h = 26 * s
        bx = self.x + sway
        by = self.base_y - stem_h
        col = scale_color(self.color, daylight)
        stem_col = scale_color((70, 150, 70), daylight)

        # Stem.
        pygame.draw.line(surf, stem_col, (self.x, self.base_y), (bx, by),
                         max(1, int(round(3 * s))))
        # A leaf on the stem.
        leaf_y = self.base_y - stem_h * 0.45
        leaf_x = self.x + sway * 0.4
        lr = pygame.Rect(0, 0, 12 * s, 6 * s)
        lr.center = (leaf_x + 6 * s, leaf_y)
        pygame.draw.ellipse(surf, stem_col, lr)

        if self.kind == 1:                    # tulip-style cup
            cup = pygame.Rect(0, 0, 16 * s, 18 * s)
            cup.center = (bx, by)
            pygame.draw.ellipse(surf, col, cup)
            pygame.draw.ellipse(surf, scale_color(self.color, daylight * 0.82),
                                pygame.Rect(cup.left, cup.top, 16 * s, 9 * s))
        else:                                  # daisy / five-petal
            n = 8 if self.kind == 0 else 5
            pr = 7 * s
            dist = 8 * s
            for i in range(n):
                ang = self.phase + i * math.tau / n
                px = bx + math.cos(ang) * dist
                py = by + math.sin(ang) * dist
                if self.kind == 0:
                    petal = pygame.Rect(0, 0, pr * 1.5, pr * 0.9)
                    petal.center = (px, py)
                    pygame.draw.ellipse(surf, col, petal)
                else:
                    pygame.draw.circle(surf, col, (int(px), int(py)), int(pr))
            center_col = ((255, 210, 70) if self.kind == 0
                          else scale_color(self.color, daylight * 0.6))
            pygame.draw.circle(surf, scale_color(center_col, daylight)
                               if self.kind == 0 else center_col,
                               (int(bx), int(by)), int(4.5 * s))


class Butterfly:
    """A butterfly that wanders the garden with flapping wings."""

    __slots__ = ("x", "y", "vx", "vy", "color", "phase", "flap", "born")

    def __init__(self):
        self.x = random.uniform(40, WIDTH - 40)
        self.y = random.uniform(40, GARDEN_H - 110)
        self.vx = random.choice([-1, 1]) * random.uniform(22, 40)
        self.vy = random.uniform(8, 16)
        self.color = random.choice(BUTTERFLY_PALETTE)
        self.phase = random.uniform(0, math.tau)
        self.flap = random.uniform(9, 13)
        self.born = 0.0

    def update(self, dt, t):
        self.born = min(1.0, self.born + dt * 1.5)
        self.x += self.vx * dt
        self.y += math.sin(t * 1.3 + self.phase) * 14 * dt + self.vy * dt * 0.2
        if self.x < 30 or self.x > WIDTH - 30:
            self.vx *= -1
            self.x = clampi(self.x, 30, WIDTH - 30)
        if self.y < 30:
            self.vy = abs(self.vy)
        if self.y > GARDEN_H - 80:
            self.vy = -abs(self.vy)
        self.y = clampi(self.y, 30, GARDEN_H - 70)

    def draw(self, surf, t, daylight):
        flap = abs(math.sin(t * self.flap + self.phase))
        w = (3 + 7 * flap) * self.born
        col = scale_color(self.color, daylight)
        dark = scale_color(self.color, daylight * 0.7)
        cx, cy = self.x, self.y
        facing = 1 if self.vx >= 0 else -1
        for dy, h in ((-3, 7), (4, 6)):       # upper & lower wing pairs
            for side in (-1, 1):
                wing = pygame.Rect(0, 0, w, h * self.born)
                wing.center = (cx + side * facing * w * 0.55, cy + dy * self.born)
                pygame.draw.ellipse(surf, col if dy < 0 else dark, wing)
        pygame.draw.line(surf, (40, 36, 50), (cx, cy - 5 * self.born),
                         (cx, cy + 5 * self.born), 2)


class Garden:
    """The living scene drawn in the top half of the window."""

    def __init__(self):
        self.day_phase = 0.0          # current (eased) position in THEMES
        self.target_phase = 0.0       # where we're heading
        self.flowers = []
        self.butterflies = []
        self.t = 0.0                  # seconds elapsed, for animation

        # Pre-build rolling-hill silhouettes (shape is constant; colour changes).
        self.hill_back = self._make_hill(0.56, 18, 1.3, 0.4)
        self.hill_front = self._make_hill(0.72, 14, 1.0, 2.1)

        # Drifting clouds.
        self.clouds = []
        for _ in range(4):
            self.clouds.append({
                "x": random.uniform(0, WIDTH),
                "y": random.uniform(28, 100),
                "spd": random.uniform(6, 14),
                "scl": random.uniform(0.7, 1.25),
            })

        # Two trees that grow as the score climbs.
        self.trees = [
            {"x": 118, "base": GARDEN_H * 0.60, "grow": 0.0, "seed": 0.0},
            {"x": 474, "base": GARDEN_H * 0.58, "grow": 0.0, "seed": 1.4},
        ]
        self.tree_target = 0.45

        # Twinkling star field (only visible at night).
        self.star_surf = pygame.Surface((WIDTH, GARDEN_H), pygame.SRCALPHA)
        for _ in range(70):
            sx = random.randint(0, WIDTH)
            sy = random.randint(8, 150)
            sr = random.choice([1, 1, 1, 2])
            b = random.randint(180, 255)
            pygame.draw.circle(self.star_surf, (b, b, 240, b), (sx, sy), sr)

        self._grad_surf = None
        self._grad_cached_phase = -999.0

        # Plant a few flowers so the garden never starts barren.
        for _ in range(3):
            self._plant_flower(grown=True)

    # -- construction helpers ------------------------------------------------ #

    def _make_hill(self, baseline_frac, amp, cycles, phase):
        pts = []
        steps = 26
        base = GARDEN_H * baseline_frac
        for i in range(steps + 1):
            x = WIDTH * i / steps
            y = base + math.sin(i / steps * math.pi * 2 * cycles + phase) * amp
            pts.append((x, y))
        pts.append((WIDTH, GARDEN_H))
        pts.append((0, GARDEN_H))
        return pts

    def _plant_flower(self, grown=False):
        x = random.uniform(16, WIDTH - 16)
        base_y = random.uniform(GARDEN_H - 70, GARDEN_H - 12)
        f = Flower(x, base_y)
        if grown:
            f.scale = 1.0
        self.flowers.append(f)
        # Keep the flower bed from getting too crowded.
        if len(self.flowers) > 44:
            self.flowers.pop(0)

    # -- gameplay hooks ------------------------------------------------------ #

    def on_apple(self, score):
        """Called every time the snake eats an apple."""
        self._plant_flower()
        if score % APPLES_PER_TIME_ADVANCE == 0:
            self.target_phase += 1.0
            self.tree_target = min(1.0, self.tree_target + 0.12)
        # Occasionally release a butterfly (capped so it stays tasteful).
        if score >= 2 and score % 4 == 0 and len(self.butterflies) < 6:
            self.butterflies.append(Butterfly())

    def night_amount(self):
        """How "night" it currently is, 0..1 (peaks on the Night theme)."""
        p = self.day_phase % 4.0
        dist = min(abs(p - 3.0), abs(p - 3.0 + 4.0), abs(p - 3.0 - 4.0))
        return clampi(1.0 - dist, 0.0, 1.0)

    def theme_color(self, key):
        p = self.day_phase % len(THEMES)
        i0 = int(math.floor(p)) % len(THEMES)
        i1 = (i0 + 1) % len(THEMES)
        frac = p - math.floor(p)
        return lerp_color(THEMES[i0][key], THEMES[i1][key], frac)

    # -- update -------------------------------------------------------------- #

    def update(self, dt):
        self.t += dt
        # Ease day_phase toward its target for a smooth cross-fade.
        if abs(self.target_phase - self.day_phase) > 1e-4:
            self.day_phase += (self.target_phase - self.day_phase) * min(1.0, dt * 1.3)
        for f in self.flowers:
            f.update(dt)
        for b in self.butterflies:
            b.update(dt, self.t)
        for c in self.clouds:
            c["x"] += c["spd"] * dt
            if c["x"] - 60 * c["scl"] > WIDTH:
                c["x"] = -60 * c["scl"]
                c["y"] = random.uniform(28, 100)
        for tr in self.trees:
            if tr["grow"] < self.tree_target:
                tr["grow"] = min(self.tree_target, tr["grow"] + dt * 0.4)

    # -- drawing ------------------------------------------------------------- #

    def _sky_surface(self):
        if (self._grad_surf is not None
                and abs(self.day_phase - self._grad_cached_phase) < 0.004):
            return self._grad_surf
        top = self.theme_color("sky_top")
        bot = self.theme_color("sky_bot")
        surf = pygame.Surface((WIDTH, GARDEN_H))
        for y in range(GARDEN_H):
            surf.fill(lerp_color(top, bot, y / GARDEN_H), (0, y, WIDTH, 1))
        self._grad_surf = surf
        self._grad_cached_phase = self.day_phase
        return surf

    def _draw_cloud(self, surf, cx, cy, scl, color):
        for dx, dy, r in ((-20, 4, 16), (0, -4, 22), (22, 4, 17), (4, 8, 20)):
            pygame.draw.circle(surf, color,
                               (int(cx + dx * scl), int(cy + dy * scl)),
                               int(r * scl))

    def _draw_tree(self, surf, tr, daylight):
        g = tr["grow"]
        if g <= 0.01:
            return
        h = 70 * g
        trunk_w = max(3, int(8 * g))
        x = tr["x"]
        base = tr["base"]
        sway = math.sin(self.t * 0.9 + tr["seed"]) * 3 * g
        top_y = base - h
        trunk_col = scale_color((110, 78, 52), daylight)
        pygame.draw.line(surf, trunk_col, (x, base), (x + sway, top_y), trunk_w)
        leaf = scale_color((66, 150, 78), daylight)
        leaf_d = scale_color((52, 128, 66), daylight)
        cx = x + sway
        for dx, dy, r in ((0, 0, 26), (-16, 8, 18), (16, 8, 18), (0, 16, 20)):
            pygame.draw.circle(surf, leaf_d if dy > 0 else leaf,
                               (int(cx + dx * g), int(top_y + dy * g)), int(r * g))

    def draw(self, surf):
        daylight = 1.0 - 0.45 * self.night_amount()

        # Sky.
        surf.blit(self._sky_surface(), (0, 0))

        # Stars (night only).
        na = self.night_amount()
        if na > 0.02:
            twinkle = 0.82 + 0.18 * math.sin(self.t * 2.0)
            self.star_surf.set_alpha(int(255 * na * twinkle))
            surf.blit(self.star_surf, (0, 0))

        # Sun / moon travelling along an arc.
        a = (self.day_phase % 4.0) / 4.0 * math.pi
        body_x = lerp(WIDTH * 0.12, WIDTH * 0.88, a / math.pi)
        body_y = GARDEN_H * 0.66 - math.sin(a) * (GARDEN_H * 0.5)
        glow = self.theme_color("glow")
        sun = self.theme_color("sun")
        draw_glow(surf, (body_x, body_y), 52, glow, max_alpha=110)
        pygame.draw.circle(surf, sun, (int(body_x), int(body_y)), 22)
        if na > 0.45:                          # craters on the moon
            cm = scale_color(sun, 0.86)
            for dx, dy, r in ((-6, -4, 4), (5, 2, 5), (-2, 7, 3)):
                pygame.draw.circle(surf, cm, (int(body_x + dx), int(body_y + dy)), r)

        # Clouds.
        cloud_col = self.theme_color("cloud")
        for c in self.clouds:
            self._draw_cloud(surf, c["x"], c["y"], c["scl"], cloud_col)

        # Hills (back then front) for depth.
        pygame.draw.polygon(surf, self.theme_color("hill_back"), self.hill_back)
        for tr in self.trees:
            self._draw_tree(surf, tr, daylight)
        pygame.draw.polygon(surf, self.theme_color("hill_front"), self.hill_front)

        # Ground strip the flowers stand on.
        ground = self.theme_color("ground")
        pygame.draw.rect(surf, ground, (0, GARDEN_H - 26, WIDTH, 26))
        blade = scale_color(ground, 0.8)
        for gx in range(0, WIDTH, 14):
            sway = math.sin(self.t * 1.4 + gx) * 2
            pygame.draw.line(surf, blade, (gx, GARDEN_H - 6),
                             (gx + sway, GARDEN_H - 16), 2)

        # Flowers, drawn back-to-front so nearer ones overlap correctly.
        for f in sorted(self.flowers, key=lambda fl: fl.base_y):
            f.draw(surf, self.t, daylight)

        # Butterflies flutter in front of everything.
        for b in self.butterflies:
            b.draw(surf, self.t, daylight)


# --------------------------------------------------------------------------- #
#  Snake
# --------------------------------------------------------------------------- #


class Snake:
    def __init__(self):
        cy = GRID_ROWS // 2
        self.body = deque([(4, cy), (3, cy), (2, cy)])   # head is body[0]
        self.dir = RIGHT
        self.queue = deque()                              # buffered turns
        self.grow_pending = 0
        self.alive = True

    def head(self):
        return self.body[0]

    def turn(self, nd):
        # Validate against the last queued (or current) heading to avoid 180s
        # and to allow a quick two-step turn to register correctly.
        last = self.queue[-1] if self.queue else self.dir
        if nd == last or nd == opposite(last):
            return
        if len(self.queue) < 2:
            self.queue.append(nd)

    def step(self, apple):
        """Advance one cell.  Returns True if the apple was eaten."""
        if self.queue:
            self.dir = self.queue.popleft()
        hx, hy = self.body[0]
        nx, ny = hx + self.dir[0], hy + self.dir[1]
        new_head = (nx, ny)

        # Wall collision.
        if not (0 <= nx < GRID_COLS and 0 <= ny < GRID_ROWS):
            self.alive = False
            return False

        ate = (new_head == apple)
        growing = ate or self.grow_pending > 0
        # Self collision.  When not growing, the tail cell frees up as the snake
        # moves, so it's a safe square to enter; exclude it from the check.
        collide_cells = set(self.body)
        if not growing:
            collide_cells.discard(self.body[-1])
        if new_head in collide_cells:
            self.alive = False
            return False

        self.body.appendleft(new_head)
        if ate:
            self.grow_pending += 1
        if self.grow_pending > 0:
            self.grow_pending -= 1
        else:
            self.body.pop()
        return ate

    # -- drawing ------------------------------------------------------------- #

    def draw(self, surf):
        n = len(self.body)
        for i, (gx, gy) in enumerate(self.body):
            x = gx * CELL
            y = BOARD_TOP + gy * CELL
            rect = pygame.Rect(x + 1, y + 1, CELL - 2, CELL - 2)
            if i == 0:
                self._draw_head(surf, rect)
            else:
                fade = 1.0 - 0.35 * (i / max(1, n))
                pygame.draw.rect(surf, scale_color(SNAKE_BODY, fade), rect,
                                 border_radius=8)
                belly = rect.inflate(-CELL * 0.42, -CELL * 0.42)
                pygame.draw.rect(surf, scale_color(SNAKE_BELLY, fade), belly,
                                 border_radius=6)

    def _draw_head(self, surf, rect):
        pygame.draw.rect(surf, SNAKE_HEAD, rect, border_radius=9)
        # Eyes, placed toward the direction of travel.
        dx, dy = self.dir
        cx, cy = rect.center
        perp = (-dy, dx)
        fwd = (dx, dy)
        eye_off = CELL * 0.20
        fwd_off = CELL * 0.16
        pupil = CELL * 0.07
        for side in (-1, 1):
            ex = cx + perp[0] * eye_off * side + fwd[0] * fwd_off
            ey = cy + perp[1] * eye_off * side + fwd[1] * fwd_off
            pygame.draw.circle(surf, EYE_WHITE, (int(ex), int(ey)), int(CELL * 0.13))
            pygame.draw.circle(surf, EYE_DARK,
                               (int(ex + fwd[0] * pupil), int(ey + fwd[1] * pupil)),
                               int(CELL * 0.065))


# --------------------------------------------------------------------------- #
#  Game
# --------------------------------------------------------------------------- #

STATE_START = "start"
STATE_PLAYING = "playing"
STATE_PAUSED = "paused"
STATE_OVER = "over"


class Game:
    def __init__(self):
        os.environ.setdefault("SDL_VIDEO_CENTERED", "1")
        pygame.init()
        pygame.display.set_caption("Snake & Garden")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()

        self.font_big = pygame.font.SysFont("Helvetica Neue,Helvetica,Arial", 46, bold=True)
        self.font_mid = pygame.font.SysFont("Helvetica Neue,Helvetica,Arial", 26, bold=True)
        self.font_small = pygame.font.SysFont("Helvetica Neue,Helvetica,Arial", 18)

        self.best = 0
        self.state = STATE_START
        self.garden = Garden()
        self.snake = Snake()
        self.apple = (0, 0)
        self.score = 0
        self.move_acc = 0.0
        self._spawn_apple()

    # -- lifecycle ----------------------------------------------------------- #

    def new_game(self):
        self.snake = Snake()
        self.garden = Garden()          # garden regrows from morning each run
        self.score = 0
        self.move_acc = 0.0
        self._spawn_apple()
        self.state = STATE_PLAYING

    def _spawn_apple(self):
        occupied = set(self.snake.body)
        free = [(x, y) for x in range(GRID_COLS) for y in range(GRID_ROWS)
                if (x, y) not in occupied]
        self.apple = random.choice(free) if free else (0, 0)

    def _move_interval_ms(self):
        return max(MOVE_MS_MIN, MOVE_MS_BASE - self.score * MOVE_MS_PER_APPLE)

    # -- main loop ----------------------------------------------------------- #

    def run(self, selftest_frames=0):
        frame = 0
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)          # guard against huge steps after a stall

            running = self._handle_events()

            # In self-test mode, drive the snake automatically so every code
            # path (eating, growing, theme changes, game over) gets exercised.
            if selftest_frames:
                self._selftest_drive(frame)

            self.garden.update(dt)

            if self.state == STATE_PLAYING:
                self.move_acc += dt * 1000.0
                interval = self._move_interval_ms()
                while self.move_acc >= interval:
                    self.move_acc -= interval
                    self._tick_snake()
                    if self.state != STATE_PLAYING:
                        break

            self._draw()
            pygame.display.flip()

            frame += 1
            if selftest_frames and frame >= selftest_frames:
                running = False

        pygame.quit()

    def _tick_snake(self):
        ate = self.snake.step(self.apple)
        if not self.snake.alive:
            self.best = max(self.best, self.score)
            self.state = STATE_OVER
            return
        if ate:
            self.score += 1
            self.garden.on_apple(self.score)
            self._spawn_apple()

    # -- input --------------------------------------------------------------- #

    def _handle_events(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return False
            if e.type != pygame.KEYDOWN:
                continue
            k = e.key
            if k == pygame.K_ESCAPE:
                return False
            if k in (pygame.K_UP, pygame.K_w):
                self.snake.turn(UP)
            elif k in (pygame.K_DOWN, pygame.K_s):
                self.snake.turn(DOWN)
            elif k in (pygame.K_LEFT, pygame.K_a):
                self.snake.turn(LEFT)
            elif k in (pygame.K_RIGHT, pygame.K_d):
                self.snake.turn(RIGHT)
            elif k in (pygame.K_SPACE, pygame.K_RETURN):
                if self.state in (STATE_START, STATE_OVER):
                    self.new_game()
            elif k == pygame.K_p:
                if self.state == STATE_PLAYING:
                    self.state = STATE_PAUSED
                elif self.state == STATE_PAUSED:
                    self.state = STATE_PLAYING
        return True

    def _selftest_drive(self, frame):
        if self.state in (STATE_START, STATE_OVER):
            self.new_game()
        # Make the apple appear right in front of the head so the snake keeps
        # eating, which drives the garden's growth logic.
        if frame % 6 == 0 and self.state == STATE_PLAYING:
            hx, hy = self.snake.head()
            nx, ny = hx + self.snake.dir[0], hy + self.snake.dir[1]
            if 0 <= nx < GRID_COLS and 0 <= ny < GRID_ROWS:
                self.apple = (nx, ny)
        if frame % 23 == 0:
            self.snake.turn(random.choice([UP, DOWN, LEFT, RIGHT]))

    # -- rendering ----------------------------------------------------------- #

    def _draw(self):
        self.garden.draw(self.screen)
        self._draw_board()
        self.snake.draw(self.screen)
        self._draw_apple()
        self._draw_hud()

        if self.state == STATE_START:
            self._overlay_start()
        elif self.state == STATE_PAUSED:
            self._overlay_center("Paused", "Press  P  to resume")
        elif self.state == STATE_OVER:
            self._overlay_over()

    def _draw_board(self):
        for gy in range(GRID_ROWS):
            for gx in range(GRID_COLS):
                col = BOARD_LIGHT if (gx + gy) % 2 == 0 else BOARD_DARK
                pygame.draw.rect(self.screen, col,
                                 (gx * CELL, BOARD_TOP + gy * CELL, CELL, CELL))
        pygame.draw.line(self.screen, BOARD_EDGE, (0, BOARD_TOP), (WIDTH, BOARD_TOP), 3)

    def _draw_apple(self):
        gx, gy = self.apple
        cx = gx * CELL + CELL // 2
        cy = BOARD_TOP + gy * CELL + CELL // 2
        pulse = 1.0 + 0.06 * math.sin(self.garden.t * 4.0)
        r = int(CELL * 0.36 * pulse)
        pygame.draw.circle(self.screen, APPLE_DARK, (cx, cy + 2), r)
        pygame.draw.circle(self.screen, APPLE_RED, (cx, cy), r)
        pygame.draw.circle(self.screen, (255, 150, 150), (cx - r // 3, cy - r // 3),
                           max(2, r // 4))
        pygame.draw.line(self.screen, APPLE_STEM, (cx, cy - r), (cx + 2, cy - r - 6), 2)
        leaf = pygame.Rect(0, 0, 10, 6)
        leaf.center = (cx + 7, cy - r - 4)
        pygame.draw.ellipse(self.screen, APPLE_LEAF, leaf)

    def _text(self, text, font, color, center=None, topleft=None, shadow=True):
        if shadow:
            sh = font.render(text, True, (0, 0, 0))
            sh.set_alpha(110)
            if center:
                r = sh.get_rect(center=(center[0] + 2, center[1] + 2))
            else:
                r = sh.get_rect(topleft=(topleft[0] + 2, topleft[1] + 2))
            self.screen.blit(sh, r)
        img = font.render(text, True, color)
        r = img.get_rect(center=center) if center else img.get_rect(topleft=topleft)
        self.screen.blit(img, r)

    def _draw_hud(self):
        self._text(f"Score  {self.score}", self.font_mid, (255, 255, 255),
                   topleft=(12, 8))
        self._text(f"Best  {self.best}", self.font_small, (255, 255, 255),
                   topleft=(14, 40))

    def _dim(self, alpha=150):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 14, 22, alpha))
        self.screen.blit(overlay, (0, 0))

    def _overlay_center(self, title, subtitle):
        self._dim(120)
        self._text(title, self.font_big, (255, 255, 255),
                   center=(WIDTH // 2, HEIGHT // 2 - 16))
        self._text(subtitle, self.font_mid, (230, 235, 245),
                   center=(WIDTH // 2, HEIGHT // 2 + 28))

    def _overlay_start(self):
        self._dim(120)
        cx = WIDTH // 2
        self._text("Snake & Garden", self.font_big, (255, 255, 255),
                   center=(cx, HEIGHT // 2 - 70))
        lines = [
            "Eat apples to grow the snake",
            "and watch the garden bloom.",
            "",
            "Arrow keys / WASD  to steer",
            "P  to pause",
        ]
        y = HEIGHT // 2 - 14
        for ln in lines:
            self._text(ln, self.font_small, (235, 238, 246), center=(cx, y))
            y += 26
        self._text("Press  SPACE  to play", self.font_mid, (255, 235, 130),
                   center=(cx, y + 16))

    def _overlay_over(self):
        self._dim(150)
        cx = WIDTH // 2
        self._text("Game Over", self.font_big, (255, 120, 120),
                   center=(cx, HEIGHT // 2 - 56))
        self._text(f"You ate {self.score} apple{'s' if self.score != 1 else ''}",
                   self.font_mid, (255, 255, 255), center=(cx, HEIGHT // 2))
        self._text(f"Best  {self.best}", self.font_small, (220, 225, 235),
                   center=(cx, HEIGHT // 2 + 30))
        self._text("Press  SPACE  to play again", self.font_mid, (255, 235, 130),
                   center=(cx, HEIGHT // 2 + 70))


# --------------------------------------------------------------------------- #
#  Entry point
# --------------------------------------------------------------------------- #


def main():
    selftest = os.environ.get("SNAKE_SELFTEST")
    if selftest:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        game = Game()
        game.run(selftest_frames=int(selftest))
        print("self-test OK")
        return
    Game().run()


if __name__ == "__main__":
    main()
