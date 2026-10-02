# 🐍🌷 Snake & Garden

A cozy two-in-one game made with Python and Pygame.

The screen is split in half:

- **Bottom** — a classic grid-based **Snake** game. Steer the snake and eat apples.
- **Top** — a **living garden** that reacts to your play:
  - every apple you eat **plants a new flower**,
  - every few apples the **time of day advances** (dawn → day → sunset → night → dawn…), cross-fading the whole sky,
  - the **trees grow** taller and **butterflies** appear as you progress.

Everything is drawn procedurally — there are no image or sound files to download.

## Controls

| Key | Action |
| --- | --- |
| Arrow keys / WASD | Steer the snake |
| SPACE | Start / restart |
| P | Pause |
| Esc (or close window) | Quit |

## Run it

```bash
# 1. (optional) install the dependency
python3 -m pip install -r requirements.txt

# 2. play
python3 snake_garden.py
```

That's it — a window titled **Snake & Garden** will open. Eat apples, grow the
snake, and watch the garden bloom from morning to night.

## How it works

All of the game lives in a single file, `snake_garden.py`, organized into a few
small pieces:

- `Garden` — the animated top scene (gradient sky, sun/moon arc, drifting
  clouds, rolling hills, growing trees, blooming `Flower`s and `Butterfly`s).
  Its `on_apple()` hook is what advances the garden each time you score.
- `Snake` — grid movement, buffered turns (so quick double-turns register),
  growth, and wall/self collision.
- `Game` — ties them together: input, the fixed-step movement timer (the snake
  speeds up slightly as it grows), scoring, and the start / pause / game-over
  screens.
