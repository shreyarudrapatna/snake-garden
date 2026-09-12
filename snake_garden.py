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

