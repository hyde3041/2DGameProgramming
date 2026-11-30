"""Illustrated workshop and regional encounters on the expedition route."""

from pico2d import get_canvas_height

from expedition_fortune import MAX_LIGHT
from map import MapType, draw_expedition_stop_glyph
from ui_drawing import draw_centered_text, draw_room_art, draw_ui_rect, rect_contains, text_width


_PORTRAIT = (24, 82, 286, 438)
_CHOICE_RECTS = ((330, 204, 446, 134), (330, 353, 446, 134))
_THREE_CHOICE_RECTS = ((330, 201, 446, 99), (330, 310, 446, 99), (330, 419, 446, 99))
_CHOICE_LAYOUTS = {2: _CHOICE_RECTS, 3: _THREE_CHOICE_RECTS}
_BACK_RECT = (24, 544, 123, 36)
_REGIONS = {"cave": "광산", "forest": "숲", "castle": "마왕성"}
_INK = (244, 235, 213)
_MUTED = (178, 190, 188)
_LINE = (61, 79, 83)
_CAMP = (235, 179, 108)
_EVENT = (195, 169, 208)


def expedition_action_at(x, y, choice_count=2):
    if rect_contains(_BACK_RECT, x, y):
        return "back"
    return next((i for i, rect in enumerate(_CHOICE_LAYOUTS[choice_count]) if rect_contains(rect, x, y)), None)


def _label(font, text, x, center_y, color):
    font.draw(x, get_canvas_height() - 1 - center_y, text, color)


def _description_lines(font, text, width):
    lines = []
    line = ""
    for word in text.split():
        combined = f"{line} {word}" if line else word
        if line and text_width(font, combined) > width:
            lines.append(line)
            line = word
        else:
            line = combined
    return (*lines, line)


def _draw_choice(rect, index, choice, reason, fonts, mouse, accent, supplies):
    _, label_font, small_font = fonts
    left, top, width, height = rect
    hovered = reason is None and rect_contains(rect, *mouse)
    edge = accent if hovered else _LINE
    fill = (49, 53, 52) if hovered else (32, 44, 50) if reason is None else (26, 35, 41)
    draw_ui_rect(rect, (*fill, 255))
    draw_ui_rect(rect, (*edge, 255), filled=False)

    text_x = left + 19
    if supplies is not None:
        size = height - 18
        draw_room_art(supplies, (left + 9, top + 9, size, size), panel=index, panels=2)
        text_x = left + size + 23
    # Number keys remain visible on both available and locked choices.
    key_x = left + width - 41
    draw_ui_rect((key_x, top + 12, 27, 23), (*edge, 255), filled=False)
    draw_centered_text(small_font, str(index + 1), key_x + 13, top + 23, accent if hovered else _MUTED)
    title_y = top + (23 if height < 100 else 49)
    _label(label_font, choice.title, text_x, title_y, _INK if reason is None else _MUTED)
    for n, line in enumerate(_description_lines(small_font, choice.description, left + width - 16 - text_x)):
        _label(small_font, line, text_x, title_y + 27 + n * 18, accent if reason is None else _MUTED)
    if reason:
        _label(small_font, reason, text_x, top + height - 15, (240, 157, 141))


def draw_expedition_node(fonts, node, reasons, *, mouse, kind, region="cave", art=None, supplies=None,
                         gold=None, hope=None, light=None):
    title_font, label_font, small_font = fonts
    camp = kind == "camp"
    accent = _CAMP if camp else _EVENT
    region_name = _REGIONS[region]
    draw_ui_rect((0, 0, 800, 600), (17, 27, 35, 255))
    _label(title_font, node.title, 24, 40, _INK)
    location = region_name if camp else f"{region_name} · 미지의 방"
    _label(label_font, location, 776 - text_width(label_font, location), 40, _MUTED)
    draw_ui_rect((24, 68, 752, 1), (*_LINE, 255))
    draw_ui_rect((24, 68, 64, 2), (*accent, 255))

    draw_ui_rect(_PORTRAIT, (*(accent if camp else _LINE), 255), filled=False)
    if art is not None:
        draw_room_art(art, (25, 83, 284, 436), panel=node.art_panel, panels=node.art_panels)
    else:
        draw_expedition_stop_glyph(MapType.CAMP if camp else MapType.EVENT, 167, 301, 3)

    _label(small_font, node.resident or "현장 기록", 330, 102, accent)
    intro = "방패를 덧댈까, 보급궤를 채울까?" if camp else node.description
    for n, line in enumerate(_description_lines(label_font, intro, 438)):
        _label(label_font, line, 330, 133 + n * 22, _INK)
    _label(small_font, "다음 전투에 쓸 보급 하나를 고르세요." if camp else "어떻게 할까요?",
           330, 183, _MUTED)
    rects = _CHOICE_LAYOUTS[len(node.choices)]
    for i, (rect, choice, reason) in enumerate(zip(rects, node.choices, reasons, strict=True)):
        _draw_choice(rect, i, choice, reason, fonts, mouse, accent, supplies)

    draw_ui_rect((24, 532, 752, 1), (*_LINE, 255))
    hovered = rect_contains(_BACK_RECT, *mouse)
    draw_ui_rect(_BACK_RECT, (48, 65, 69, 255) if hovered else (31, 45, 53, 255))
    draw_ui_rect(_BACK_RECT, (*(accent if hovered else _LINE), 255), filled=False)
    draw_centered_text(label_font, "약도로", 85, 562, _INK)
    if not camp:
        right = 776
        balances = (
            ("골드", gold, _CAMP),
            ("희망", hope, (149, 209, 199)),
            ("이동 후 등불", f"{light}/{MAX_LIGHT}" if light is not None else None, (240, 199, 131)),
        )
        for label, amount, color in reversed(balances):
            if amount is not None:
                text = f"{label} {amount}"
                right -= text_width(label_font, text)
                _label(label_font, text, right, 562, color)
                right -= 24
