import os
import sys

import pygame


def _base_dir():
    if getattr(sys, "frozen", False):
        return sys._MEIPASS
    return os.path.dirname(__file__)


# ── 中文字体 ─────────────────────────────────────────────────────
_FONT_PATHS = [
    os.path.join(_base_dir(), "simhei.ttf"),
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simsun.ttc",
]

_font_cache = {}


def get_font(size):
    """返回指定大小的中文字体，加载失败则回退到默认字体"""
    if size not in _font_cache:
        for path in _FONT_PATHS:
            if os.path.exists(path):
                try:
                    _font_cache[size] = pygame.font.Font(path, size)
                    break
                except Exception:
                    continue
        else:
            _font_cache[size] = pygame.font.Font(None, size)
    return _font_cache[size]


# 窗口
CELL_SIZE = 20
GRID_WIDTH = 30       # 默认地图（中）
GRID_HEIGHT = 20
WINDOW_WIDTH = CELL_SIZE * GRID_WIDTH
WINDOW_HEIGHT = CELL_SIZE * GRID_HEIGHT

# 游戏
FPS = 60
INITIAL_SPEED = 150

# ── 速度档位 ─────────────────────────────────────────────────────
SPEED_LEVELS = {
    "慢速": 200,
    "正常": 150,
    "快速": 100,
    "极速": 60,
}
DEFAULT_SPEED = "正常"

# ── 地图尺寸 ─────────────────────────────────────────────────────
# 档位 → (GRID_WIDTH, GRID_HEIGHT)
MAP_SIZES = {
    "小": (20, 14),
    "中": (30, 20),
    "大": (40, 26),
}
DEFAULT_MAP = "中"

# 自定义地图
MAPS_DIR = os.path.join(os.path.dirname(__file__), "custom_maps")
SPAWN_PROTECT_RADIUS = 2  # 蛇出生点周围 5×5 保护区

# 最高分文件
HIGH_SCORE_FILE = os.path.join(os.path.dirname(__file__), "highscores.json")

# 颜色 (R, G, B)
BG_COLOR = (20, 20, 30)
GRID_COLOR = (30, 30, 40)
SNAKE_HEAD_COLOR = (100, 200, 100)
SNAKE_BODY_COLOR = (60, 160, 60)
FOOD_COLOR = (220, 60, 60)
TEXT_COLOR = (220, 220, 220)
GAME_OVER_COLOR = (255, 80, 80)

# 菜单颜色
TITLE_COLOR = (255, 255, 255)
BUTTON_BG = (50, 50, 70)
BUTTON_HOVER = (80, 80, 120)
BUTTON_BORDER = (100, 100, 150)
BUTTON_TEXT = (220, 220, 220)
BUTTON_ACTIVE = (100, 140, 200)
BUTTON_DISABLED = (40, 40, 55)
BUTTON_DISABLED_TEXT = (100, 100, 100)

# 编辑器颜色
WALL_COLOR = (100, 100, 120)
WALL_HOVER = (140, 140, 160)
PROTECT_COLOR = (40, 80, 40, 120)
EDITOR_GRID = (40, 40, 55)

# 按钮尺寸
BUTTON_W = 240
BUTTON_H = 50
BUTTON_GAP = 16
