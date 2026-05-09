import random
from collections import deque
from enum import Enum


def spawn_protected_zone(grid_width, grid_height, radius):
    """返回 (spawn_x, spawn_y, protected_positions_set)"""
    cx, cy = grid_width // 2, grid_height // 2
    protected = set()
    for dx in range(-radius, radius + 1):
        for dy in range(-radius, radius + 1):
            px, py = cx + dx, cy + dy
            if 0 <= px < grid_width and 0 <= py < grid_height:
                protected.add((px, py))
    return cx, cy, protected


class Direction(Enum):
    UP = (0, -1)
    DOWN = (0, 1)
    LEFT = (-1, 0)
    RIGHT = (1, 0)


class Snake:
    def __init__(self, grid_width, grid_height):
        self.grid_width = grid_width
        self.grid_height = grid_height
        cx, cy = grid_width // 2, grid_height // 2
        self.body = deque([
            (cx, cy),
            (cx - 1, cy),
            (cx - 2, cy),
        ])
        self.direction = Direction.RIGHT
        self.last_move_dir = Direction.RIGHT
        self.growing = False
        self.prev_body = list(self.body)

    @property
    def head(self):
        return self.body[0]

    def turn(self, direction):
        if (direction.value[0] + self.last_move_dir.value[0] == 0 and
                direction.value[1] + self.last_move_dir.value[1] == 0):
            return
        self.direction = direction

    def move(self):
        self.prev_body = list(self.body)
        hx, hy = self.head
        dx, dy = self.direction.value
        new_head = (hx + dx, hy + dy)
        self.body.appendleft(new_head)
        self.last_move_dir = self.direction
        if self.growing:
            self.growing = False
        else:
            self.body.pop()

    def grow(self):
        self.growing = True

    def interpolated_body(self, t):
        """t: 0..1，返回插值后的身体坐标列表"""
        result = []
        for i, (cx, cy) in enumerate(self.body):
            if i < len(self.prev_body):
                px, py = self.prev_body[i]
            else:
                px, py = cx, cy
            result.append((px + (cx - px) * t, py + (cy - py) * t))
        return result

    def check_wall_collision(self):
        hx, hy = self.head
        return (hx < 0 or hx >= self.grid_width or
                hy < 0 or hy >= self.grid_height)

    def check_block_collision(self, blocks):
        if not blocks:
            return False
        return self.head in blocks

    def check_self_collision(self):
        return self.head in list(self.body)[1:]


class Food:
    def __init__(self):
        self.position = (0, 0)

    def spawn(self, snake_body, grid_width, grid_height, blocks=None):
        if blocks is None:
            blocks = set()
        blocked = set(snake_body) | set(blocks)
        available = [
            (x, y)
            for x in range(grid_width)
            for y in range(grid_height)
            if (x, y) not in blocked
        ]
        self.position = random.choice(available)
