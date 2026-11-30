"""Animate the first-clear rewards on the UI clock."""

from dataclasses import dataclass, field

import pico2d

from display_font import DisplayFont
from ui_drawing import draw_ui_rect, rect_contains
from user import CHAMPION_CLEAR_GOLD


PICKUP_SECONDS = .24
_ENTER_SECONDS = .30
_PANEL = (72, 124, 656, 286)
_CARD_SIZE = 170
_CARD_GAP = 14
_CARD_DELAYS = {"gold": .09, "voucher": .15, "relic": .21}
_GOLD = (243, 199, 115)
_MINT = (145, 231, 207)
_CREAM = (244, 235, 217)
_VIOLET = (204, 172, 237)
_ICONS = {
    "gold": (
        ("......ddddddd.....", "....ddllllllhdd...", "...dlhhhhhhhmddd..",
         "...dlhmmmmmmhmd...", "...dlhmlllmmhmd...", "...dlhmldlmmhmd...",
         "...dmmhllllmmdd...", "...dsmhhhhhhmdd...", "...ddssmmmdddd....",
         "..ddlddddddhhddd..", ".dlhllllllllhhmdd.", ".dshhhhhhhhhhmddd.",
         ".dslhlmmmmllmdd...", "..dsssmmmmdddd....", "....ddddddd......."),
        {"d": (82, 53, 44), "s": (166, 92, 48), "m": (207, 133, 56),
         "h": (246, 189, 84), "l": (255, 224, 142)},
    ),
    "voucher": (
        ("............dddd..", "........ddddhhldd.", "....ddddhhllllhdd.",
         "..ddhlllhhmmmhld..", ".dhlhhhhhmmmhhmdd.", "ddllhhhmmbmhhdhhdd",
         "dmmhhhmmbbbhmddd..", ".ddmhmmmbmbmhmmd..", "..dmmhmhhmhhhddd..",
         ".ddmhhlllmmdd.....", "..dmmhhmddd.......", "...dddddd........."),
        {"d": (29, 79, 94), "m": (56, 136, 142), "h": (111, 209, 186),
         "l": (173, 239, 210), "b": (255, 230, 153)},
    ),
    "relic": (
        ("........dd........", "......ddhhdd......", ".....dhhllhmd.....",
         "....dhhllllhmd....", "...dhhmllllhmmd...", "..dhhhmhllhmmmmd..",
         "..dhhhmhhlhmmmsd..", "...dhhmhhlhmmsd...", "....dhmhhlhmsd....",
         ".....dmhhhmdd.....", "......dmmmd.......", ".....ddsmmdd......",
         "....dmmmmmmmd.....", "....ddddddddd....."),
        {"d": (57, 40, 79), "s": (102, 62, 132), "m": (151, 103, 186),
         "h": (198, 150, 228), "l": (247, 218, 255)},
    ),
}


def _progress(value):
    return min(1, max(0, value))


def _enter_ease(elapsed):
    return 1 - (1 - _progress(elapsed / _ENTER_SECONDS)) ** 3


@dataclass
class RewardPresentation:
    started_at: float
    has_relic: bool
    picked_at: dict[str, float] = field(default_factory=dict)
    relic_choices: int = 1
    gold_gained: int = CHAMPION_CLEAR_GOLD
    xp_gained: int = 0
    recruitment_role: str | None = "동료"
    grade: str = "일반전"
    notice: str = ""
    hope_gained: int = 0

    @property
    def card_keys(self):
        return tuple(key for key, visible in (
            ("gold", True), ("voucher", self.recruitment_role is not None), ("relic", self.has_relic),
        ) if visible)

    @property
    def continue_rect(self):
        return (552, 368, 152, 32)

    def card_rect(self, key):
        keys = self.card_keys
        count = len(keys)
        row_width = count * _CARD_SIZE + (count - 1) * _CARD_GAP
        left = _PANEL[0] + (_PANEL[2] - row_width) // 2
        index = keys.index(key) if key in keys else count
        return left + index * (_CARD_SIZE + _CARD_GAP), 184, _CARD_SIZE, _CARD_SIZE

    def card_ready(self, key, now):
        return (key in self.card_keys and key not in self.picked_at
                and now >= self.started_at + _CARD_DELAYS[key] + _ENTER_SECONDS)

    def action_at(self, x, y, now):
        if now >= self.started_at + _ENTER_SECONDS and rect_contains(self.continue_rect, x, y):
            return "route"
        for key in self.card_keys:
            if self.card_ready(key, now) and rect_contains(self.card_rect(key), x, y):
                return key
        return None


def _label(renderer, font, text, x, y, color, alpha, *, centered=False):
    if isinstance(font, DisplayFont):
        font.draw_label(renderer, text, x, y, color, alpha, centered=centered)
        return
    surface = pico2d.TTF_RenderUTF8_Blended(font.font, text.encode("utf-8"), pico2d.SDL_Color(*color))
    if not surface:
        return
    width, height = surface.contents.w, surface.contents.h
    texture = pico2d.SDL_CreateTextureFromSurface(renderer, surface)
    pico2d.SDL_FreeSurface(surface)
    if not texture:
        return
    pico2d.SDL_SetTextureAlphaMod(texture, alpha)
    dest = pico2d.SDL_Rect(x - width // 2 if centered else x, y - height // 2, width, height)
    pico2d.SDL_RenderCopy(renderer, texture, None, dest)
    pico2d.SDL_DestroyTexture(texture)


def _icon(renderer, key, center_x, center_y, alpha):
    sprite, palette = _ICONS[key]
    x = center_x - max(map(len, sprite)) * 2
    y = center_y - len(sprite) * 2
    for symbol, color in palette.items():
        tiles = [pico2d.SDL_Rect(x + column * 4, y + row * 4, 4, 4)
                 for row, line in enumerate(sprite)
                 for column, pixel in enumerate(line) if pixel == symbol]
        pico2d.SDL_SetRenderDrawColor(renderer, *color, alpha)
        pico2d.SDL_RenderFillRects(renderer, (pico2d.SDL_Rect * len(tiles))(*tiles), len(tiles))


def _sparkles(x, y, elapsed, color):
    fade = round(225 * (1 - elapsed))
    for dx, dy, size in ((-25, -23, 2), (-16, 4, 2), (-6, -32, 3),
                         (10, -24, 2), (16, -4, 3), (28, -13, 2)):
        position = (round(x + dx * elapsed), round(y + dy * elapsed - 14 * elapsed))
        draw_ui_rect((*position, size, size), (*color, fade))


def _draw_card(renderer, fonts, view, key, now, mouse, panel_offset):
    rect = view.card_rect(key)
    enter = _enter_ease(now - view.started_at - _CARD_DELAYS[key])
    picked_at = view.picked_at.get(key)
    exit_progress = 0 if picked_at is None else _progress((now - picked_at) / PICKUP_SECONDS)
    if enter <= 0 or exit_progress >= 1:
        return
    alpha = round(255 * enter * (1 - exit_progress) ** 2)
    x, y, width, height = rect
    x += panel_offset + round(56 * (1 - enter))
    y -= round(27 * exit_progress)
    color, fill, label, subtitle = {
        "gold": (_GOLD, (46, 38, 37), f"+{view.gold_gained} 골드",
                 f"경험치 +{view.xp_gained}" if view.xp_gained else ""),
        "voucher": (_MINT, (25, 52, 62), "직군 모집권", f"{view.recruitment_role} · 1명"),
        "relic": (_VIOLET, (47, 38, 61), "유물 보상", f"{max(1, view.relic_choices)}개 선택"),
    }[key]
    hovered = view.card_ready(key, now) and rect_contains(rect, *mouse)
    draw_ui_rect((x, y, width, height), (*(tuple(value + 11 for value in fill) if hovered else fill), alpha))
    draw_ui_rect((x, y, width, height), (*color, alpha if hovered else round(alpha * .62)), filled=False)
    _, label_font, card_font = fonts
    center_x = x + width // 2
    _icon(renderer, key, center_x, y + 54, alpha)
    _label(renderer, card_font, label, center_x, y + 113, _CREAM, alpha, centered=True)
    if key == "gold" and view.hope_gained:
        if subtitle:
            _label(renderer, label_font, subtitle, center_x, y + 135, color, alpha, centered=True)
        _label(renderer, label_font, f"희망 +{view.hope_gained}", center_x, y + (154 if subtitle else 143),
               _MINT, alpha, centered=True)
    else:
        _label(renderer, label_font, subtitle or "클릭해서 받기", center_x, y + 143, color, alpha, centered=True)
    if picked_at is not None:
        _sparkles(center_x, y + 54, exit_progress, color)


def draw_battle_rewards(renderer, user, fonts, view, now, *, mouse):
    enter = _enter_ease(now - view.started_at)
    alpha = round(255 * enter)
    if alpha <= 0:
        return
    title_font, label_font, _ = fonts
    width, height = pico2d.get_canvas_width(), pico2d.get_canvas_height()
    panel_offset = round(160 * (1 - enter))
    left, top, panel_width, panel_height = _PANEL
    left += panel_offset
    draw_ui_rect((0, 0, width, height), (7, 12, 22, round(174 * enter)))
    draw_ui_rect((left + 4, top + 6, panel_width, panel_height), (4, 8, 16, round(155 * enter)))
    panel = left, top, panel_width, panel_height
    draw_ui_rect(panel, (18, 29, 45, alpha))
    draw_ui_rect(panel, (134, 112, 80, alpha), filled=False)
    draw_ui_rect((left, top, round(panel_width * enter), 3), (*_GOLD, alpha))
    _label(renderer, title_font, "스테이지 클리어", left + 24, top + 32, _CREAM, alpha)
    _label(renderer, label_font, f"보유 {user.money} 골드", 644 + panel_offset, top + 32, _GOLD, alpha,
           centered=True)
    _label(renderer, label_font, f"희망 {user.hope}", 522 + panel_offset, top + 32, _MINT, alpha, centered=True)
    _label(renderer, label_font, view.grade, 396 + panel_offset, top + 32, _MINT, alpha, centered=True)
    for key in view.card_keys:
        _draw_card(renderer, fonts, view, key, now, mouse, panel_offset)

    x, y, w, h = view.continue_rect
    x += panel_offset
    hover = view.action_at(*mouse, now) == "route"
    fill = (98, 74, 47) if hover else (35, 47, 61)
    draw_ui_rect((x, y, w, h), (*fill, alpha))
    draw_ui_rect((x, y, w, h), (*_GOLD, alpha), filled=False)
    next_label = "동전 교환" if user.expedition.offers else "약도로"
    _label(renderer, label_font, next_label, x + w // 2, y + h // 2, _GOLD, alpha, centered=True)
    if view.notice:
        _label(renderer, label_font, view.notice, left + 24, y + h // 2, _MINT, alpha)
