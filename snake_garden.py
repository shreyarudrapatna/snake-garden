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


