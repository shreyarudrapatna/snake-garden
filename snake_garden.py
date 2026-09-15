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

