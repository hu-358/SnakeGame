import sys
from enum import Enum, auto

import pygame
import pygame.gfxdraw

from game import Direction, Food, Snake, spawn_protected_zone
from mapdata import MapManager
from menu import Button, HighScoreManager, selected_map, selected_map_size
from menu import selected_speed
from settings import (
    BG_COLOR,
    BUTTON_DISABLED,
    BUTTON_DISABLED_TEXT,
    BUTTON_GAP,
    BUTTON_H,
    BUTTON_W,
    EDITOR_GRID,
    FOOD_COLOR,
    FPS,
    GAME_OVER_COLOR,
    GRID_COLOR,
    MAP_SIZES,
    PROTECT_COLOR,
    SNAKE_BODY_COLOR,
    SNAKE_HEAD_COLOR,
    SPAWN_PROTECT_RADIUS,
    SPEED_LEVELS,
    TEXT_COLOR,
    TITLE_COLOR,
    WALL_COLOR,
    WALL_HOVER,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    get_font,
)


class GameState(Enum):
    MAIN_MENU = auto()
    SETTINGS = auto()
    SETTINGS_SPEED = auto()
    SETTINGS_SIZE = auto()
    SETTINGS_CUSTOM_MAP = auto()
    HIGH_SCORES = auto()
    PLAYING = auto()
    EXIT_CONFIRM = auto()
    MAP_CREATOR_SIZE = auto()
    MAP_CREATOR_NAME = auto()
    MAP_CREATOR_EDIT = auto()


# ── 动态窗口尺寸 ──────────────────────────────────────────────────
win_w = WINDOW_WIDTH
win_h = WINDOW_HEIGHT
fullscreen = False


def apply_window_size():
    global win_w, win_h, fullscreen
    flags = pygame.FULLSCREEN if fullscreen else pygame.RESIZABLE
    if fullscreen:
        surface = pygame.display.set_mode((0, 0), flags)
        win_w, win_h = surface.get_size()
    else:
        surface = pygame.display.set_mode((win_w, win_h), flags)
    return surface


def toggle_fullscreen():
    global fullscreen
    fullscreen = not fullscreen
    return apply_window_size()


# ── 游戏区域计算 ──────────────────────────────────────────────────
def get_game_cell_and_offset(gw, gh):
    cs = min(win_w // gw, win_h // gh)
    cs = max(cs, 8)
    ox = (win_w - cs * gw) // 2
    oy = (win_h - cs * gh) // 2
    return cs, ox, oy


# ── 地图管理器 ────────────────────────────────────────────────────
map_mgr = MapManager()


# ── 地图创作临时数据 ──────────────────────────────────────────────
creator_size = None        # "小" / "中" / "大"
creator_name = ""          # 输入的名称
creator_walls = set()      # {(x, y), ...}
creator_grid_w = 0
creator_grid_h = 0
creator_protected = set()  # 出生保护区坐标
creator_spawn = (0, 0)     # 出生点
creator_message = ""       # 提示信息（如名称重复）
creator_msg_timer = 0


# ── drawing helpers ──────────────────────────────────────────────
def draw_grid(surface, cs, ox, oy, gw, gh):
    for col in range(gw + 1):
        x = ox + col * cs
        pygame.draw.line(surface, GRID_COLOR, (x, oy), (x, oy + gh * cs))
    for row in range(gh + 1):
        y = oy + row * cs
        pygame.draw.line(surface, GRID_COLOR, (ox, y), (ox + gw * cs, y))


def draw_snake(surface, snake, cs, ox, oy, progress):
    interp = snake.interpolated_body(progress)
    if not interp:
        return

    body_r = max(1, cs // 2 - 1)
    head_r = max(1, cs // 2)

    # 身体：逐段画抗锯齿圆，重叠形成圆滑管道
    for x, y in interp:
        cx = int(ox + x * cs + cs // 2)
        cy = int(oy + y * cs + cs // 2)
        pygame.gfxdraw.filled_circle(surface, cx, cy, body_r, SNAKE_BODY_COLOR)
        pygame.gfxdraw.aacircle(surface, cx, cy, body_r, SNAKE_BODY_COLOR)

    # 头圆
    hx, hy = interp[0]
    hc_x = int(ox + hx * cs + cs // 2)
    hc_y = int(oy + hy * cs + cs // 2)
    pygame.gfxdraw.filled_circle(surface, hc_x, hc_y, head_r, SNAKE_HEAD_COLOR)
    pygame.gfxdraw.aacircle(surface, hc_x, hc_y, head_r, SNAKE_HEAD_COLOR)

    # 眼睛
    eye_r = max(1, cs // 6)
    dx, dy = snake.direction.value
    eye_offset_x = dy * cs // 4
    eye_offset_y = dx * cs // 4
    for sign in (-1, 1):
        ex = int(hc_x + dx * cs // 4 + sign * eye_offset_x)
        ey = int(hc_y + dy * cs // 4 + sign * eye_offset_y)
        pygame.draw.circle(surface, (20, 20, 30), (ex, ey), eye_r)


def draw_food(surface, food, cs, ox, oy):
    fx, fy = food.position
    cx = int(ox + fx * cs + cs // 2)
    cy = int(oy + fy * cs + cs // 2)
    radius = max(2, cs // 2 - 2)
    pygame.gfxdraw.filled_circle(surface, cx, cy, radius, FOOD_COLOR)
    pygame.gfxdraw.aacircle(surface, cx, cy, radius, FOOD_COLOR)


def draw_score(surface, score):
    font = get_font(24)
    text = font.render(f"Score: {score}", True, TEXT_COLOR)
    surface.blit(text, (10, 10))


def draw_title(surface, text):
    font = get_font(max(28, win_h // 10))
    surf = font.render(text, True, TITLE_COLOR)
    rect = surf.get_rect(center=(win_w // 2, int(win_h * 0.14)))
    surface.blit(surf, rect)


def draw_centered_text(surface, text, y, size=28, color=TEXT_COLOR):
    font = get_font(size)
    surf = font.render(text, True, color)
    rect = surf.get_rect(center=(win_w // 2, y))
    surface.blit(surf, rect)


def draw_text_at_x(surface, text, x, y, size=22, color=TEXT_COLOR):
    font = get_font(size)
    surf = font.render(text, True, color)
    rect = surf.get_rect(center=(x, y))
    surface.blit(surf, rect)


# ── 按钮布局 ─────────────────────────────────────────────────────
def calc_start_y(num_buttons, gap=BUTTON_GAP, reserved_top=0):
    total = num_buttons * BUTTON_H + (num_buttons - 1) * gap
    return max(reserved_top, (win_h - total) // 2)


# ── callbacks ────────────────────────────────────────────────────
def on_start_game():
    global state
    init_game()
    state = GameState.PLAYING


def on_settings():
    global state
    state = GameState.SETTINGS


def on_settings_speed():
    global state
    state = GameState.SETTINGS_SPEED


def on_settings_size():
    global state
    state = GameState.SETTINGS_SIZE


def on_settings_custom_map():
    global state
    state = GameState.SETTINGS_CUSTOM_MAP


def on_high_scores():
    global state
    state = GameState.HIGH_SCORES


def on_map_creator():
    global state, creator_size, creator_name, creator_walls, creator_message
    creator_size = None
    creator_name = ""
    creator_walls = set()
    creator_message = ""
    state = GameState.MAP_CREATOR_SIZE


def on_exit_click():
    global state
    state = GameState.EXIT_CONFIRM


def on_back_to_menu():
    global state
    state = GameState.MAIN_MENU


def on_back_to_settings():
    global state
    state = GameState.SETTINGS


def on_confirm_exit():
    pygame.quit()
    sys.exit()


def _boundary_walls(gw, gh):
    """返回网格四周边界的墙壁坐标集合"""
    walls = set()
    for x in range(gw):
        walls.add((x, 0))
        walls.add((x, gh - 1))
    for y in range(1, gh - 1):
        walls.add((0, y))
        walls.add((gw - 1, y))
    return walls


def init_game():
    global snake, food, score, game_over, move_progress, paused, blocks

    if selected_map is not None:
        data = map_mgr.load_map(selected_map)
        if data:
            gw = data["grid_w"]
            gh = data["grid_h"]
            blocks = set(tuple(w) for w in data["walls"])
        else:
            gw, gh = MAP_SIZES[selected_map_size]
            blocks = set()
    else:
        gw, gh = MAP_SIZES[selected_map_size]
        blocks = set()

    # 添加边界墙壁
    blocks.update(_boundary_walls(gw, gh))

    snake = Snake(gw, gh)
    food = Food()
    food.spawn(snake.body, gw, gh, blocks)
    score = 0
    game_over = False
    paused = False
    move_progress = 0.0


# ── 主菜单按钮 ────────────────────────────────────────────────────
def build_main_menu():
    labels = ["开始游戏", "游戏设置", "历史最高分记录", "地图创作", "退出游戏"]
    callbacks = [on_start_game, on_settings, on_high_scores,
                 on_map_creator, on_exit_click]
    start_y = calc_start_y(5, reserved_top=80)
    x = (win_w - BUTTON_W) // 2
    btns = []
    for i, (label, cb) in enumerate(zip(labels, callbacks)):
        y = start_y + i * (BUTTON_H + BUTTON_GAP)
        btns.append(Button((x, y, BUTTON_W, BUTTON_H), label, cb))
    return btns


# ── 设置子菜单 builders ──────────────────────────────────────────

def _settings_back_btn(btns, start_y, count, to_menu=False):
    y = start_y + count * (BUTTON_H + BUTTON_GAP) + 10
    x = (win_w - BUTTON_W) // 2
    cb = on_back_to_menu if to_menu else on_back_to_settings
    btns.append(Button((x, y, BUTTON_W, BUTTON_H), "返回", cb))


def build_settings_main_buttons():
    labels = ["移动速度", "地图大小", "创意地图选择"]
    callbacks = [on_settings_speed, on_settings_size, on_settings_custom_map]
    start_y = calc_start_y(len(labels) + 1, reserved_top=80)
    x = (win_w - BUTTON_W) // 2
    btns = []
    for i, (label, cb) in enumerate(zip(labels, callbacks)):
        y = start_y + i * (BUTTON_H + BUTTON_GAP)
        btns.append(Button((x, y, BUTTON_W, BUTTON_H), label, cb))
    _settings_back_btn(btns, start_y, len(labels), to_menu=True)
    return btns


def build_settings_speed_buttons():
    names = list(SPEED_LEVELS.keys())
    start_y = calc_start_y(len(names) + 1, reserved_top=80)
    x = (win_w - BUTTON_W) // 2

    def make_cb(name):
        def cb():
            global selected_speed
            selected_speed = name
        return cb

    btns = []
    for i, name in enumerate(names):
        y = start_y + i * (BUTTON_H + BUTTON_GAP)
        btn = Button((x, y, BUTTON_W, BUTTON_H), name, make_cb(name))
        btn.highlight = (name == selected_speed)
        btns.append(btn)
    _settings_back_btn(btns, start_y, len(names))
    return btns


def build_settings_size_buttons():
    names = list(MAP_SIZES.keys())
    start_y = calc_start_y(len(names) + 1, reserved_top=80)
    x = (win_w - BUTTON_W) // 2

    def make_cb(name):
        def cb():
            global selected_map_size
            selected_map_size = name
        return cb

    btns = []
    for i, name in enumerate(names):
        y = start_y + i * (BUTTON_H + BUTTON_GAP)
        btn = Button((x, y, BUTTON_W, BUTTON_H), name, make_cb(name))
        btn.disabled = (selected_map is not None)
        btn.highlight = (name == selected_map_size)
        btns.append(btn)
    _settings_back_btn(btns, start_y, len(names))
    return btns


def build_settings_custom_map_buttons():
    custom_maps = map_mgr.list_maps()
    count = 1 + len(custom_maps)  # 默认地图 + N个自定义
    start_y = calc_start_y(count + 1, reserved_top=80)
    x = (win_w - BUTTON_W) // 2

    def make_default_cb():
        def cb():
            global selected_map
            selected_map = None
        return cb

    def make_cb(name):
        def cb():
            global selected_map
            selected_map = name
        return cb

    btns = []
    btn = Button((x, start_y, BUTTON_W, BUTTON_H), "默认地图", make_default_cb())
    btn.highlight = (selected_map is None)
    btns.append(btn)

    for i, cm in enumerate(custom_maps):
        y = start_y + (i + 1) * (BUTTON_H + BUTTON_GAP)
        btn = Button((x, y, BUTTON_W, BUTTON_H), cm["name"], make_cb(cm["name"]))
        btn.highlight = (selected_map == cm["name"])
        btns.append(btn)

    _settings_back_btn(btns, start_y, count)
    return btns


# ── 确认框按钮 ────────────────────────────────────────────────────
def build_exit_confirm_buttons():
    box_cy = win_h // 2 - 20
    y = box_cy + 45
    btn_w = 140
    gap = 20
    x_center = win_w // 2
    btn_yes = Button((x_center - btn_w - gap // 2, y, btn_w, BUTTON_H),
                     "确认退出", on_confirm_exit)
    btn_no = Button((x_center + gap // 2, y, btn_w, BUTTON_H),
                    "取消", on_back_to_menu)
    return [btn_yes, btn_no]


# ── 窗口调整 ──────────────────────────────────────────────────────
def rebuild_all_buttons(current_state):
    global main_menu_btns, settings_btns, settings_speed_btns
    global settings_size_btns, settings_custom_map_btns
    global high_score_btns, exit_confirm_btns
    global creator_size_btns, creator_name_btns, creator_editor_btns
    main_menu_btns = build_main_menu()
    settings_btns = []
    settings_speed_btns = []
    settings_size_btns = []
    settings_custom_map_btns = []
    high_score_btns = []
    exit_confirm_btns = []
    creator_size_btns = []
    creator_name_btns = []
    creator_editor_btns = []

    if current_state == GameState.SETTINGS:
        settings_btns = build_settings_main_buttons()
    elif current_state == GameState.SETTINGS_SPEED:
        settings_speed_btns = build_settings_speed_buttons()
    elif current_state == GameState.SETTINGS_SIZE:
        settings_size_btns = build_settings_size_buttons()
    elif current_state == GameState.SETTINGS_CUSTOM_MAP:
        settings_custom_map_btns = build_settings_custom_map_buttons()
    elif current_state == GameState.HIGH_SCORES:
        y = int(win_h * 0.28) + len(SPEED_LEVELS) * 55 + 20
        x = (win_w - BUTTON_W) // 2
        high_score_btns.append(Button((x, y, BUTTON_W, BUTTON_H), "返回", on_back_to_menu))
    elif current_state == GameState.EXIT_CONFIRM:
        exit_confirm_btns = build_exit_confirm_buttons()
    elif current_state == GameState.MAP_CREATOR_SIZE:
        creator_size_btns = build_creator_size_buttons()
    elif current_state == GameState.MAP_CREATOR_NAME:
        creator_name_btns = build_creator_name_buttons()
    elif current_state == GameState.MAP_CREATOR_EDIT:
        creator_editor_btns = build_creator_editor_buttons()


# ── 地图创作 - 尺寸选择 ──────────────────────────────────────────
def build_creator_size_buttons():
    labels = list(MAP_SIZES.keys())
    start_y = calc_start_y(len(labels) + 1, reserved_top=80)
    x = (win_w - BUTTON_W) // 2

    def make_cb(name):
        def cb():
            global state, creator_size, creator_grid_w, creator_grid_h
            global creator_protected, creator_spawn
            creator_size = name
            creator_grid_w, creator_grid_h = MAP_SIZES[name]
            creator_spawn_x, creator_spawn_y, creator_protected = \
                spawn_protected_zone(creator_grid_w, creator_grid_h,
                                     SPAWN_PROTECT_RADIUS)
            creator_spawn = (creator_spawn_x, creator_spawn_y)
            state = GameState.MAP_CREATOR_NAME
        return cb

    btns = []
    for i, name in enumerate(labels):
        y = start_y + i * (BUTTON_H + BUTTON_GAP)
        desc = f"{name}（{MAP_SIZES[name][0]}×{MAP_SIZES[name][1]}）"
        btns.append(Button((x, y, BUTTON_W, BUTTON_H), desc, make_cb(name)))

    back_y = start_y + len(labels) * (BUTTON_H + BUTTON_GAP) + 10
    btns.append(Button((x, back_y, BUTTON_W, BUTTON_H), "返回", on_back_to_menu))
    return btns


def build_creator_name_buttons():
    y = win_h // 2 + 50
    x = (win_w - BUTTON_W) // 2

    def confirm():
        global state, creator_name, creator_message
        if not creator_name.strip():
            creator_message = "名称不能为空"
            creator_msg_timer_reset()
            return
        # 名称重复检查
        existing = map_mgr.list_maps()
        if any(m["name"] == creator_name.strip() for m in existing):
            creator_message = "该名称已存在，请换一个"
            creator_msg_timer_reset()
            return
        creator_name = creator_name.strip()
        creator_walls.clear()
        creator_message = ""
        state = GameState.MAP_CREATOR_EDIT

    btn_ok = Button((x - BUTTON_W // 2 - 10, y, BUTTON_W // 2 - 10, BUTTON_H),
                    "确认", confirm)
    btn_cancel = Button((x + 12, y, BUTTON_W // 2 - 10, BUTTON_H),
                        "返回", lambda: set_state(GameState.MAP_CREATOR_SIZE))
    return [btn_ok, btn_cancel]


def build_creator_editor_buttons():
    y = win_h - 70
    btn_w = min(150, (win_w - 60) // 2)
    x_left = win_w // 2 - btn_w - 10
    x_right = win_w // 2 + 10

    def save():
        global state, creator_message
        ok = map_mgr.save_map(creator_name, creator_size,
                              creator_grid_w, creator_grid_h,
                              creator_walls)
        if ok:
            state = GameState.MAIN_MENU
        else:
            creator_message = "保存失败"
            creator_msg_timer_reset()

    btn_save = Button((x_left, y, btn_w, BUTTON_H), "保存地图", save)
    btn_cancel = Button((x_right, y, btn_w, BUTTON_H), "取消", on_back_to_menu)
    return [btn_save, btn_cancel]


def creator_msg_timer_reset():
    global creator_msg_timer
    creator_msg_timer = 120  # 约 2 秒


def set_state(new_state):
    global state
    state = new_state


# ── main ─────────────────────────────────────────────────────────
def main():
    global state, snake, food, score, game_over, paused, move_progress, blocks
    global win_w, win_h, fullscreen
    global main_menu_btns, settings_btns, settings_speed_btns
    global settings_size_btns, settings_custom_map_btns
    global high_score_btns, exit_confirm_btns
    global creator_size_btns, creator_name_btns, creator_editor_btns
    global creator_name, creator_walls, creator_message, creator_msg_timer

    pygame.init()
    screen = apply_window_size()
    pygame.display.set_caption("贪吃蛇")
    clock = pygame.time.Clock()

    high_score_mgr = HighScoreManager()
    state = GameState.MAIN_MENU

    main_menu_btns = build_main_menu()
    settings_btns = []
    settings_speed_btns = []
    settings_size_btns = []
    settings_custom_map_btns = []
    high_score_btns = []
    exit_confirm_btns = []
    creator_size_btns = []
    creator_name_btns = []
    creator_editor_btns = []

    blocks = set()
    init_game()

    btn_font = get_font(22)
    input_cursor_timer = 0

    while True:
        dt = clock.tick(FPS)
        events = pygame.event.get()
        input_cursor_timer += dt

        # ── 事件处理 ──────────────────────────────────────────
        for event in events:
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.VIDEORESIZE:
                win_w, win_h = event.w, event.h
                win_w = max(win_w, 320)
                win_h = max(win_h, 200)
                screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)
                rebuild_all_buttons(state)

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_F11:
                    screen = toggle_fullscreen()
                    rebuild_all_buttons(state)
                    continue

                # 命名界面文字输入
                if state == GameState.MAP_CREATOR_NAME:
                    if event.key == pygame.K_ESCAPE:
                        state = GameState.MAP_CREATOR_SIZE
                    elif event.key == pygame.K_RETURN:
                        if creator_name.strip():
                            existing = map_mgr.list_maps()
                            if any(m["name"] == creator_name.strip()
                                   for m in existing):
                                creator_message = "该名称已存在，请换一个"
                                creator_msg_timer_reset()
                            else:
                                creator_name = creator_name.strip()
                                creator_walls.clear()
                                creator_message = ""
                                state = GameState.MAP_CREATOR_EDIT
                        else:
                            creator_message = "名称不能为空"
                            creator_msg_timer_reset()
                    elif event.key == pygame.K_BACKSPACE:
                        creator_name = creator_name[:-1]
                    continue

                if event.key == pygame.K_ESCAPE:
                    if state in (GameState.SETTINGS_SPEED,
                                 GameState.SETTINGS_SIZE,
                                 GameState.SETTINGS_CUSTOM_MAP):
                        state = GameState.SETTINGS
                    elif state in (GameState.SETTINGS, GameState.HIGH_SCORES,
                                   GameState.EXIT_CONFIRM,
                                   GameState.MAP_CREATOR_SIZE):
                        state = GameState.MAIN_MENU
                    elif state == GameState.PLAYING:
                        state = GameState.MAIN_MENU
                    elif state == GameState.MAP_CREATOR_EDIT:
                        state = GameState.MAP_CREATOR_NAME

            if event.type == pygame.TEXTINPUT:
                if state == GameState.MAP_CREATOR_NAME:
                    creator_name += event.text

            # 按状态分发
            if state == GameState.MAIN_MENU:
                for btn in main_menu_btns:
                    btn.handle_event(event)

            elif state == GameState.SETTINGS:
                for btn in settings_btns:
                    btn.handle_event(event)

            elif state == GameState.SETTINGS_SPEED:
                for btn in settings_speed_btns:
                    btn.handle_event(event)

            elif state == GameState.SETTINGS_SIZE:
                for btn in settings_size_btns:
                    btn.handle_event(event)

            elif state == GameState.SETTINGS_CUSTOM_MAP:
                for btn in settings_custom_map_btns:
                    btn.handle_event(event)

            elif state == GameState.HIGH_SCORES:
                for btn in high_score_btns:
                    btn.handle_event(event)

            elif state == GameState.EXIT_CONFIRM:
                for btn in exit_confirm_btns:
                    btn.handle_event(event)

            elif state == GameState.MAP_CREATOR_SIZE:
                for btn in creator_size_btns:
                    btn.handle_event(event)

            elif state == GameState.MAP_CREATOR_NAME:
                for btn in creator_name_btns:
                    btn.handle_event(event)

            elif state == GameState.MAP_CREATOR_EDIT:
                for btn in creator_editor_btns:
                    btn.handle_event(event)
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    mx, my = pygame.mouse.get_pos()
                    cs, ox, oy = _editor_cell_info()
                    if cs > 0:
                        gx = (mx - ox) // cs
                        gy = (my - oy) // cs
                        is_boundary = (gx == 0 or gx == creator_grid_w - 1 or
                                       gy == 0 or gy == creator_grid_h - 1)
                        if (0 <= gx < creator_grid_w and
                                0 <= gy < creator_grid_h and
                                (gx, gy) not in creator_protected and
                                not is_boundary):
                            if (gx, gy) in creator_walls:
                                creator_walls.discard((gx, gy))
                            else:
                                creator_walls.add((gx, gy))

            elif state == GameState.PLAYING:
                if event.type == pygame.KEYDOWN:
                    if game_over:
                        if event.key in (pygame.K_SPACE, pygame.K_RETURN,
                                         pygame.K_ESCAPE):
                            state = GameState.MAIN_MENU
                        continue
                    if event.key == pygame.K_SPACE:
                        paused = not paused
                    elif event.key in (pygame.K_UP, pygame.K_w):
                        snake.turn(Direction.UP)
                    elif event.key in (pygame.K_DOWN, pygame.K_s):
                        snake.turn(Direction.DOWN)
                    elif event.key in (pygame.K_LEFT, pygame.K_a):
                        snake.turn(Direction.LEFT)
                    elif event.key in (pygame.K_RIGHT, pygame.K_d):
                        snake.turn(Direction.RIGHT)

        # ── 状态更新 ──────────────────────────────────────────
        if state == GameState.PLAYING and not game_over and not paused:
            move_progress += dt / SPEED_LEVELS[selected_speed]
            gw, gh = MAP_SIZES[selected_map_size]
            if selected_map is not None:
                data = map_mgr.load_map(selected_map)
                if data:
                    gw, gh = data["grid_w"], data["grid_h"]
            while move_progress >= 1.0:
                move_progress -= 1.0
                snake.move()
                if snake.head == food.position:
                    snake.grow()
                    food.spawn(snake.body, gw, gh, blocks)
                    score += 1
                if (snake.check_wall_collision() or
                        snake.check_self_collision() or
                        snake.check_block_collision(blocks)):
                    game_over = True
                    high_score_mgr.update_if_higher(selected_speed, score)
                    move_progress = 0.0
                    break

        # 首次进入子界面时构建按钮
        if state == GameState.SETTINGS and not settings_btns:
            settings_btns = build_settings_main_buttons()
        elif state == GameState.SETTINGS_SPEED and not settings_speed_btns:
            settings_speed_btns = build_settings_speed_buttons()
        elif state == GameState.SETTINGS_SIZE and not settings_size_btns:
            settings_size_btns = build_settings_size_buttons()
        elif state == GameState.SETTINGS_CUSTOM_MAP and not settings_custom_map_btns:
            settings_custom_map_btns = build_settings_custom_map_buttons()
        elif state == GameState.HIGH_SCORES and not high_score_btns:
            y = int(win_h * 0.28) + len(SPEED_LEVELS) * 55 + 20
            x = (win_w - BUTTON_W) // 2
            high_score_btns.append(Button((x, y, BUTTON_W, BUTTON_H), "返回", on_back_to_menu))
        elif state == GameState.EXIT_CONFIRM and not exit_confirm_btns:
            exit_confirm_btns = build_exit_confirm_buttons()
        elif state == GameState.MAP_CREATOR_SIZE and not creator_size_btns:
            creator_size_btns = build_creator_size_buttons()
        elif state == GameState.MAP_CREATOR_NAME and not creator_name_btns:
            creator_name_btns = build_creator_name_buttons()
        elif state == GameState.MAP_CREATOR_EDIT and not creator_editor_btns:
            creator_editor_btns = build_creator_editor_buttons()

        # 提示计时
        if creator_msg_timer > 0:
            creator_msg_timer -= 1

        # ── 渲染 ──────────────────────────────────────────────
        screen.fill(BG_COLOR)

        if state == GameState.MAIN_MENU:
            draw_title(screen, "贪 吃 蛇")
            for btn in main_menu_btns:
                btn.draw(screen, btn_font)

        elif state == GameState.SETTINGS:
            draw_title(screen, "游戏设置")
            for btn in settings_btns:
                btn.draw(screen, btn_font)

        elif state == GameState.SETTINGS_SPEED:
            draw_title(screen, "移动速度")
            for btn in settings_speed_btns:
                speed_names = set(SPEED_LEVELS.keys())
                if btn.text in speed_names:
                    btn.highlight = (btn.text == selected_speed)
                btn.draw(screen, btn_font)

        elif state == GameState.SETTINGS_SIZE:
            draw_title(screen, "地图大小")
            for btn in settings_size_btns:
                size_names = set(MAP_SIZES.keys())
                if btn.text in size_names:
                    btn.disabled = (selected_map is not None)
                    btn.highlight = (btn.text == selected_map_size)
                btn.draw(screen, btn_font)

        elif state == GameState.SETTINGS_CUSTOM_MAP:
            draw_title(screen, "创意地图选择")
            for btn in settings_custom_map_btns:
                if btn.text == "默认地图":
                    btn.highlight = (selected_map is None)
                elif btn.text not in ("返回",):
                    btn.highlight = (selected_map == btn.text)
                btn.draw(screen, btn_font)

        elif state == GameState.HIGH_SCORES:
            draw_title(screen, "历史最高分记录")
            all_scores = high_score_mgr.all_scores()
            speed_names = list(SPEED_LEVELS.keys())
            text_start_y = int(win_h * 0.28)
            for i, name in enumerate(speed_names):
                y = text_start_y + i * 55
                text = f"{name}：{all_scores.get(name, 0)} 分"
                color = (100, 200, 100) if name == selected_speed else TEXT_COLOR
                draw_centered_text(screen, text, y, size=26, color=color)
            for btn in high_score_btns:
                btn.draw(screen, btn_font)

        elif state == GameState.MAP_CREATOR_SIZE:
            draw_title(screen, "地图创作")
            draw_centered_text(screen, "选择地图尺寸", int(win_h * 0.24), size=22)
            for btn in creator_size_btns:
                btn.draw(screen, btn_font)

        elif state == GameState.MAP_CREATOR_NAME:
            # 全屏遮罩
            overlay = pygame.Surface((win_w, win_h))
            overlay.set_alpha(220)
            overlay.fill((0, 0, 0))
            screen.blit(overlay, (0, 0))

            draw_centered_text(screen, "为地图命名", win_h // 2 - 80, size=40)

            # 输入框
            box_w = max(300, int(win_w * 0.5))
            box_h = 50
            box_rect = pygame.Rect((win_w - box_w) // 2, win_h // 2 - 25,
                                   box_w, box_h)
            pygame.draw.rect(screen, (30, 30, 50), box_rect, border_radius=8)
            border_c = (120, 180, 120)
            pygame.draw.rect(screen, border_c, box_rect, 2, border_radius=8)

            font_input = get_font(28)
            display_text = creator_name
            text_surf = font_input.render(display_text, True, TEXT_COLOR)
            text_rect = text_surf.get_rect(
                midleft=(box_rect.left + 12, box_rect.centery))
            screen.blit(text_surf, text_rect)

            # 光标
            if (input_cursor_timer // 500) % 2 == 0:
                cursor_x = text_rect.right + 2
                cursor_y1 = box_rect.centery - 14
                cursor_y2 = box_rect.centery + 14
                pygame.draw.line(screen, (200, 200, 200),
                                 (cursor_x, cursor_y1), (cursor_x, cursor_y2), 2)

            hint = "输入名称后按回车确认，ESC 返回"
            draw_centered_text(screen, hint, win_h // 2 + 30, size=20,
                               color=(140, 140, 140))

            # 错误提示
            if creator_msg_timer > 0 and creator_message:
                draw_centered_text(screen, creator_message,
                                   win_h // 2 + 60, size=22,
                                   color=(255, 100, 100))

            for btn in creator_name_btns:
                btn.draw(screen, btn_font)

        elif state == GameState.MAP_CREATOR_EDIT:
            _draw_map_editor(screen)

        elif state == GameState.PLAYING:
            gw, gh = MAP_SIZES[selected_map_size]
            if selected_map is not None:
                data = map_mgr.load_map(selected_map)
                if data:
                    gw, gh = data["grid_w"], data["grid_h"]
            cs, ox, oy = get_game_cell_and_offset(gw, gh)

            # 画墙壁
            for (wx, wy) in blocks:
                rect = (ox + wx * cs, oy + wy * cs, cs, cs)
                pygame.draw.rect(screen, WALL_COLOR, rect)
                pygame.draw.rect(screen, (60, 60, 75), rect, 1)

            draw_grid(screen, cs, ox, oy, gw, gh)
            draw_food(screen, food, cs, ox, oy)
            draw_snake(screen, snake, cs, ox, oy, move_progress)
            draw_score(screen, score)

            if paused:
                overlay = pygame.Surface((win_w, win_h))
                overlay.set_alpha(150)
                overlay.fill((0, 0, 0))
                screen.blit(overlay, (0, 0))
                font_pause = get_font(max(36, win_h // 10))
                text = font_pause.render("暂 停", True, (255, 255, 255))
                tr = text.get_rect(center=(win_w // 2, win_h // 2))
                screen.blit(text, tr)
                hint = get_font(max(16, win_h // 24)).render(
                    "按空格继续", True, TEXT_COLOR)
                hr = hint.get_rect(
                    center=(win_w // 2, win_h // 2 + int(win_h * 0.08)))
                screen.blit(hint, hr)
            else:
                font_hint = get_font(max(14, win_h // 28))
                hint = font_hint.render(
                    "方向键/WASD 移动  |  空格键 暂停", True,
                    (120, 120, 120))
                hint_rect = hint.get_rect(bottomleft=(10, win_h - 6))
                screen.blit(hint, hint_rect)

            if game_over:
                overlay = pygame.Surface((win_w, win_h))
                overlay.set_alpha(180)
                overlay.fill((0, 0, 0))
                screen.blit(overlay, (0, 0))
                is_new = high_score_mgr.get(selected_speed) <= score
                font_large = get_font(max(36, win_h // 10))
                font_small = get_font(max(18, win_h // 20))
                go_text = font_large.render("GAME OVER", True, GAME_OVER_COLOR)
                go_rect = go_text.get_rect(
                    center=(win_w // 2, win_h // 2 - int(win_h * 0.1)))
                screen.blit(go_text, go_rect)
                score_text = font_small.render(
                    f"最终得分：{score}", True, TEXT_COLOR)
                st_rect = score_text.get_rect(
                    center=(win_w // 2, win_h // 2))
                screen.blit(score_text, st_rect)
                if is_new:
                    new_text = font_small.render(
                        "★ 新纪录！", True, (255, 200, 50))
                    nt_rect = new_text.get_rect(
                        center=(win_w // 2, win_h // 2 + int(win_h * 0.07)))
                    screen.blit(new_text, nt_rect)
                hint_text = font_small.render(
                    "按 空格/回车 返回主菜单", True, TEXT_COLOR)
                ht_rect = hint_text.get_rect(
                    center=(win_w // 2, win_h // 2 + int(win_h * 0.16)))
                screen.blit(hint_text, ht_rect)

        elif state == GameState.EXIT_CONFIRM:
            draw_title(screen, "贪 吃 蛇")
            for btn in main_menu_btns:
                btn.draw(screen, btn_font)
            overlay = pygame.Surface((win_w, win_h))
            overlay.set_alpha(200)
            overlay.fill((0, 0, 0))
            screen.blit(overlay, (0, 0))
            box_w = min(340, int(win_w * 0.7))
            box_h = min(160, int(win_h * 0.45))
            box_rect = pygame.Rect(
                (win_w - box_w) // 2, (win_h - box_h) // 2 - int(win_h * 0.05),
                box_w, box_h)
            pygame.draw.rect(screen, (30, 30, 45), box_rect, border_radius=12)
            pygame.draw.rect(screen, (100, 100, 150), box_rect, 2, border_radius=12)
            draw_centered_text(screen, "确认退出游戏？",
                               box_rect.centery - int(box_h * 0.2), size=28)
            for btn in exit_confirm_btns:
                btn.draw(screen, btn_font)

        # 离开子界面时清空按钮缓存
        if state != GameState.SETTINGS:
            settings_btns = []
        if state != GameState.SETTINGS_SPEED:
            settings_speed_btns = []
        if state != GameState.SETTINGS_SIZE:
            settings_size_btns = []
        if state != GameState.SETTINGS_CUSTOM_MAP:
            settings_custom_map_btns = []
        if state != GameState.HIGH_SCORES:
            high_score_btns = []
        if state != GameState.EXIT_CONFIRM:
            exit_confirm_btns = []
        if state != GameState.MAP_CREATOR_SIZE:
            creator_size_btns = []
        if state != GameState.MAP_CREATOR_NAME:
            creator_name_btns = []
        if state != GameState.MAP_CREATOR_EDIT:
            creator_editor_btns = []

        pygame.display.flip()


# ── 编辑器渲染辅助 ────────────────────────────────────────────────

def _editor_cell_info():
    """返回编辑器网格的 (cell_size, offset_x, offset_y)"""
    top_h = int(win_h * 0.10)
    bottom_h = 80
    avail_w = win_w - 20
    avail_h = win_h - top_h - bottom_h
    cs = min(avail_w // creator_grid_w, avail_h // creator_grid_h)
    cs = max(cs, 6)
    ox = (win_w - cs * creator_grid_w) // 2
    oy = top_h + (avail_h - cs * creator_grid_h) // 2
    return cs, ox, oy


def _draw_map_editor(surface):
    cs, ox, oy = _editor_cell_info()

    # 标题栏
    title = get_font(28).render(
        f"编辑：{creator_name}（{creator_size} {creator_grid_w}×{creator_grid_h}）",
        True, TITLE_COLOR)
    title_rect = title.get_rect(center=(win_w // 2, int(win_h * 0.05)))
    surface.blit(title, title_rect)

    wall_count = len(creator_walls)
    info = get_font(20).render(
        f"墙壁数量：{wall_count}  |  点击方格放置/移除墙壁  |  绿色区域禁止放墙",
        True, (160, 160, 160))
    info_rect = info.get_rect(center=(win_w // 2, int(win_h * 0.09)))
    surface.blit(info, info_rect)

    # 棋盘底色
    grid_pixel_w = cs * creator_grid_w
    grid_pixel_h = cs * creator_grid_h
    pygame.draw.rect(surface, (15, 15, 25),
                     (ox, oy, grid_pixel_w, grid_pixel_h))

    # 保护区
    for (px, py) in creator_protected:
        rect = (ox + px * cs, oy + py * cs, cs, cs)
        s = pygame.Surface((cs, cs), pygame.SRCALPHA)
        s.fill(PROTECT_COLOR)
        surface.blit(s, rect[:2])

    # 边界墙壁（不可编辑，暗色显示）
    boundary = _boundary_walls(creator_grid_w, creator_grid_h)
    for (wx, wy) in boundary:
        rect = (ox + wx * cs, oy + wy * cs, cs, cs)
        pygame.draw.rect(surface, (55, 55, 65), rect)
        pygame.draw.rect(surface, (40, 40, 50), rect, 1)

    # 用户放置的墙壁
    mouse_pos = pygame.mouse.get_pos()
    mx, my = mouse_pos
    hover_gx = (mx - ox) // cs if cs > 0 else -1
    hover_gy = (my - oy) // cs if cs > 0 else -1

    for (wx, wy) in creator_walls:
        rect = (ox + wx * cs, oy + wy * cs, cs, cs)
        color = WALL_HOVER if (wx == hover_gx and wy == hover_gy) else WALL_COLOR
        pygame.draw.rect(surface, color, rect)
        pygame.draw.rect(surface, (50, 50, 65), rect, 1)

    # 鼠标悬停预览（排除边界和保护区）
    is_boundary = (hover_gx == 0 or hover_gx == creator_grid_w - 1 or
                   hover_gy == 0 or hover_gy == creator_grid_h - 1)
    if (0 <= hover_gx < creator_grid_w and 0 <= hover_gy < creator_grid_h
            and (hover_gx, hover_gy) not in creator_protected
            and not is_boundary
            and (hover_gx, hover_gy) not in creator_walls):
        rect = (ox + hover_gx * cs, oy + hover_gy * cs, cs, cs)
        s = pygame.Surface((cs, cs), pygame.SRCALPHA)
        s.fill((80, 80, 100, 80))
        surface.blit(s, rect[:2])

    # 出生点标记
    spawn_x, spawn_y = creator_spawn
    sp_center = (ox + spawn_x * cs + cs // 2, oy + spawn_y * cs + cs // 2)
    pygame.draw.circle(surface, (200, 200, 100), sp_center, max(3, cs // 3))

    # 网格线
    for col in range(creator_grid_w + 1):
        x = ox + col * cs
        pygame.draw.line(surface, EDITOR_GRID, (x, oy), (x, oy + grid_pixel_h))
    for row in range(creator_grid_h + 1):
        y = oy + row * cs
        pygame.draw.line(surface, EDITOR_GRID, (ox, y), (ox + grid_pixel_w, y))

    # 错误提示
    if creator_msg_timer > 0 and creator_message:
        draw_centered_text(surface, creator_message, win_h - 45, size=22,
                           color=(255, 100, 100))

    # 按钮
    for btn in creator_editor_btns:
        btn.draw(surface, get_font(22))


if __name__ == "__main__":
    state = None
    snake = None
    food = None
    score = 0
    game_over = False
    paused = False
    move_progress = 0.0
    blocks = set()
    main_menu_btns = []
    settings_btns = []
    settings_speed_btns = []
    settings_size_btns = []
    settings_custom_map_btns = []
    high_score_btns = []
    exit_confirm_btns = []
    creator_size_btns = []
    creator_name_btns = []
    creator_editor_btns = []
    main()
