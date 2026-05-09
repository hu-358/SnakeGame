import json
import os

import pygame

from settings import (
    BUTTON_ACTIVE,
    BUTTON_BG,
    BUTTON_BORDER,
    BUTTON_DISABLED,
    BUTTON_DISABLED_TEXT,
    BUTTON_HOVER,
    BUTTON_TEXT,
    DEFAULT_MAP,
    HIGH_SCORE_FILE,
    MAP_SIZES,
    SPEED_LEVELS,
)

selected_speed = "正常"
selected_map_size = DEFAULT_MAP
selected_map = None  # None = 使用默认地图；字符串 = 自定义地图名称


class HighScoreManager:
    def __init__(self):
        self.filepath = HIGH_SCORE_FILE
        self._scores = self._load()

    def _load(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return {name: 0 for name in SPEED_LEVELS}

    def _save(self):
        try:
            with open(self.filepath, "w") as f:
                json.dump(self._scores, f)
        except IOError:
            pass

    def get(self, speed_name):
        return self._scores.get(speed_name, 0)

    def update_if_higher(self, speed_name, score):
        if score > self._scores.get(speed_name, 0):
            self._scores[speed_name] = score
            self._save()
            return True
        return False

    def all_scores(self):
        return self._scores.copy()


class Button:
    def __init__(self, rect, text, on_click=None):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.on_click = on_click
        self.hovered = False
        self.highlight = False
        self.disabled = False

    def handle_event(self, event):
        if self.disabled:
            return
        if event.type == pygame.MOUSEMOTION:
            self.hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.hovered and self.on_click:
                self.on_click()

    def draw(self, surface, font):
        if self.disabled:
            bg = BUTTON_DISABLED
            border = BUTTON_DISABLED
            text_color = BUTTON_DISABLED_TEXT
        elif self.highlight:
            bg = BUTTON_ACTIVE
            border = BUTTON_BORDER
            text_color = BUTTON_TEXT
        elif self.hovered:
            bg = BUTTON_HOVER
            border = BUTTON_BORDER
            text_color = BUTTON_TEXT
        else:
            bg = BUTTON_BG
            border = BUTTON_BORDER
            text_color = BUTTON_TEXT

        pygame.draw.rect(surface, bg, self.rect, border_radius=8)
        pygame.draw.rect(surface, border, self.rect, 2, border_radius=8)
        text_surf = font.render(self.text, True, text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)
