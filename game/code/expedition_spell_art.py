"""Native pixel motifs and projected spell paths for the expedition casters."""

from ctypes import create_string_buffer
from math import atan2, cos, degrees, hypot, pi, sin, tau

import pico2d

from caster_spell_art import _quad_batch, _renderer, _surface_point, registered_sockets
from painted_effects import draw_cel, draw_contact, draw_source


# Dark through light, sampled to tie the ground projection to the painted sprite.
COLORS = {
    "oracle-field": ((49, 29, 41), (104, 42, 61), (180, 80, 92), (219, 164, 94), (255, 231, 181)),
    "cinder-lane": ((50, 33, 45), (123, 45, 40), (216, 65, 41), (255, 153, 53), (255, 232, 148)),
    "tempest-chain": ((25, 44, 56), (37, 97, 102), (194, 155, 47), (255, 215, 78), (255, 249, 185)),
    "beacon-swarm": ((49, 27, 51), (111, 56, 89), (194, 72, 122), (248, 160, 185), (255, 240, 214)),
    "elegy-chorus": ((34, 25, 44), (74, 48, 90), (132, 86, 158), (203, 170, 181), (254, 231, 208)),
}
PROFILE_SKILL = dict(zip(
    ("26-oracle-mage", "27-cinder-mage", "28-tempest-mage", "29-beacon-mage", "30-elegy-mage"),
    COLORS, strict=True,
))
SKILL_PROFILE = {skill: profile for profile, skill in PROFILE_SKILL.items()}
FOCUS_SKILL = {profile.split("-")[1] + "-focus": skill for profile, skill in PROFILE_SKILL.items()}
_FORWARD = {"right": (1, 0), "left": (-1, 0), "up": (0, 1), "down": (0, -1)}

# Idle, windup and recovery from the native-grid turnaround. Hit sockets come
# from each sprite's registration; the complete side view mirrors to face left.
SOCKET_POSES = {
    "oracle-field": registered_sockets("oracle-mage"),
    "cinder-lane": registered_sockets("cinder-mage"),
    "tempest-chain": registered_sockets("tempest-mage"),
    "beacon-swarm": registered_sockets("beacon-mage"),
    "elegy-chorus": registered_sockets("elegy-mage"),
}
SOCKETS = {skill: poses[2] for skill, poses in SOCKET_POSES.items()}

_TEXTURES = {}


def release_expedition_spell_art():
    for texture in _TEXTURES.values():
        pico2d.SDL_DestroyTexture(texture)
    _TEXTURES.clear()




def draw_pixel_stamp(skill, rows, colors, x, y, size, angle=0.0, opacity=1.0):
    """Cache a small hand-drawn motif at native resolution for the active canvas."""
    if opacity <= 0 or size <= 0:
        return
    width, height = max(map(len, rows)), len(rows)
    texture = _TEXTURES.get(skill)
    if texture is None:
        palette = {str(i): (*rgb, 255) for i, rgb in enumerate(colors, 1)}
        data = bytes(n for row in rows for char in row.ljust(width, ".")
                     for n in palette.get(char, (0, 0, 0, 0)))
        texture = pico2d.SDL_CreateTexture(_renderer(), pico2d.SDL_PIXELFORMAT_RGBA32,
                                            pico2d.SDL_TEXTUREACCESS_STATIC, width, height)
        if not texture or pico2d.SDL_UpdateTexture(texture, None, create_string_buffer(data), width * 4):
            raise RuntimeError("Cannot load spell motif " + skill)
        pico2d.SDL_SetTextureBlendMode(texture, pico2d.SDL_BLENDMODE_BLEND)
        pico2d.SDL_SetTextureScaleMode(texture, pico2d.SDL_ScaleModeNearest)
        _TEXTURES[skill] = texture
    w, h = max(1, round(width * size)), max(1, round(height * size))
    rect = pico2d.SDL_Rect(round(x - w / 2), pico2d.get_canvas_height() - 1 - round(y + h / 2), w, h)
    pico2d.SDL_SetTextureAlphaMod(texture, round(255 * min(1, opacity)))
    pico2d.SDL_RenderCopyEx(_renderer(), texture, None, rect, -degrees(angle), None, pico2d.SDL_FLIP_NONE)


def _ribbon(points, width, color, opacity):
    """Connect the actual screen-space launch and impact points with a tapered stroke."""
    bottom = pico2d.get_canvas_height() - 1
    quads = []
    for i, (a, b) in enumerate(zip(points, points[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = hypot(dx, dy)
        if length < .01:
            continue
        t = i / (len(points) - 1)
        nx, ny = -dy / length, dx / length
        w = width * (.38 + .62 * sin(pi * (.12 + .80 * t))) * .5
        quads.append((((a[0] - nx*w, bottom - a[1] + ny*w), (b[0] - nx*w, bottom - b[1] + ny*w),
                       (b[0] + nx*w, bottom - b[1] - ny*w), (a[0] + nx*w, bottom - a[1] - ny*w)),
                      color, round(255 * opacity)))
    _quad_batch(quads)


def draw_spell_flight(profile, x, y, scale, angle, progress, now, *, awakened=False, focused=False):
    diameter = (37 if awakened else 28) * scale
    if profile == "29-beacon-mage":
        angle += .09 * sin(now * 18)
    draw_cel(profile, 1, x, y, diameter, angle=angle)


def draw_spell_contact(skill, x, y, scale, progress, *, basic=False, dispel=False):
    if not 0 <= progress < 1:
        return
    profile = SKILL_PROFILE[skill]
    if dispel:
        # A caught enemy shot folds inward while the surrounding chorus keeps playing.
        draw_cel(profile, 4, x, y + 27 * scale, (49 - 32 * progress) * scale,
                 angle=-.7 * progress, opacity=(1 - progress) ** .8)
    else:
        draw_contact(profile, x, y + 30 * scale, scale, progress, awakened=not basic)


def draw_spell_socket(skill, x, y, scale, phase):
    """Attach the folded card, pilot flame, coil, drone lens, or quill to its native socket."""
    draw_source(SKILL_PROFILE[skill], x, y, scale, phase)


def draw_spell_focus(skill, x, y, scale, now):
    """A quiet pair of motes follows the caster's own implement while focus lasts."""
    for i in (0, 1):
        phase = (now * .74 + i * .5) % 1
        sway = 3 * sin(phase * tau)
        if skill in ("oracle-field", "beacon-swarm"):
            dx, dy = 32 * cos(phase * tau), 12 + 7 * sin(phase * tau)
            turn = .3 + .26 * sway
        elif skill == "cinder-lane":
            dx, dy, turn = (1 - 2*i) * (19 + sway), 11 + 28 * phase, 1.34
        elif skill == "tempest-chain":
            dx, dy, turn = (1 - 2*i) * (24 + sway), 17 + 17 * phase, .84
        else:
            dx, dy, turn = (1 - 2*i) * (24 - 4*phase), 19 + 9*sway/3, .34 + .8*phase
        draw_cel(SKILL_PROFILE[skill], 0, x + dx*scale, y + dy*scale,
                 16*scale, angle=turn, opacity=.69*sin(pi*phase))


def draw_spell_link(skill, start, end, scale, phase, *, bounce=False):
    if not 0 <= phase < 1:
        return
    if skill == "beacon-swarm":
        return  # Its moths have real flight times and positions.
    sx, sy = start
    dx, dy = end[0]-sx, end[1]-sy
    length = hypot(dx, dy)
    if length < 2:
        return
    color = COLORS[skill]
    nx, ny = -dy/length, dx/length
    points = []
    for i in range(11):
        t = i / 10
        envelope = sin(pi*t)
        if skill == "tempest-chain":
            bend = (sin(i*2.17 + int(phase*4)*.8)*8 + sin(i*1.15)*4) * (.65 if bounce else 1)
        elif skill == "oracle-field":
            bend = 16 - 6*sin(t*tau)
        elif skill == "cinder-lane":
            bend = 3*sin(9*t - 4*phase)
        else:
            bend = 11*sin(t*tau+.55+phase)
        points.append((sx+dx*t+nx*bend*scale*envelope, sy+dy*t+ny*bend*scale*envelope))
    fade = (1-phase)**1.6
    thick = {"tempest-chain": 4.6, "cinder-lane": 5.5, "oracle-field": 2.3, "elegy-chorus": 4.2}[skill]
    _ribbon(points, thick*scale, color[2], .79*fade)
    _ribbon(points, 1.50*scale, color[-1], .96*fade)
    if skill == "tempest-chain":
        bx, by = points[5]
        _ribbon([points[3], (bx+nx*5*scale, by+ny*5*scale),
                 (bx+nx*14*scale+dx*.07, by+ny*14*scale+dy*.07)], 2.2*scale, color[3], .72*fade)
    elif skill == "elegy-chorus":
        draw_cel(SKILL_PROFILE[skill], 1, *points[7], 19*scale, angle=atan2(dy,dx), opacity=fade)


def _ink_strokes(index):
    """Four hand-inked signs, with short brush lifts between individual strokes."""
    return (
        (((-.26,-.16), (-.12,.04), (.09,.19), (.25,.21)), ((-.08,.08), (.16,-.15), (.24,-.11))),
        (((-.24,.13), (.09,.12), (.16,.20)), ((-.18,-.16), (.07,.0), (.12,.14)),
         ((-.07,-.06), (.08,-.17), (.22,-.13))),
        (((-.25,-.09), (-.09,.13), (.15,.19)), ((-.13,-.14), (.05,.07), (.22,.10)),
         ((.03,.01), (.12,-.16))),
        (((-.23,.14), (-.03,.10), (.10,.20)), ((-.15,.03), (.07,-.11), (.22,-.08)),
         ((-.19,-.14), (.08,.13))),
    )[index]


def draw_spell_ground(skill, cells, direction, progress, tile_polygon):
    """Project the footprint and keep its painted accents inside the resolved tiles."""
    if not cells or not 0 <= progress < 1:
        return
    dx, dy = _FORWARD[direction]
    color = COLORS[skill]
    fade = (1-progress)**1.5
    bands, accents = [], []
    bottom = pico2d.get_canvas_height() - 1
    for x, y in cells:
        quad = tile_polygon((x, y))
        if quad is None:
            continue
        orientation = x*dx + y*dy
        phase = orientation*2.65 - progress*5.8
        def at(u, v):
            return _surface_point(quad, u, v, dx, dy)
        if skill == "cinder-lane":
            for j, center in enumerate((-.27, 0, .24)):
                for k in range(8):
                    a, b = -.5 + k/8, -.5 + (k+1)/8
                    def tongue(u):
                        wave = phase + u*2.65 + j*2.55
                        flicker = sin(wave) + .36*sin(wave*2)
                        middle = center + .085*flicker
                        w = .027 + .091*(.5+.5*sin(wave+.64))**2
                        return middle-w, middle, middle+w
                    l,m,r = tongue(a)
                    ll,mm,rr = tongue(b)
                    bands.extend((((at(a,l),at(b,ll),at(b,rr),at(a,r)),color[2],round(177*fade)),
                                  ((at(a,l),at(b,ll),at(b,mm),at(a,m)),color[3+j%2],round(211*fade))))
            accents.append((quad, 2, .76, 0))
        elif skill == "oracle-field":
            a = .23*sin(x*2.3+y+.4)
            b = .25*sin(y*2.7-x+.3)
            paths = [(-.50,0,a,b), (a,b,.50,0)]
            if (x + y) % 3 != 1:
                paths.append((a,b,.0,.50 if (x+y)%2 else -.5))
            for u0,v0,u1,v1 in paths:
                bands.append(((at(u0,v0-.012),at(u1,v1-.012),at(u1,v1+.012),at(u0,v0+.012)),
                              color[3],round(122*fade)))
            accents.append((quad, 0, .67, .24*sin(phase)))
        else:
            for stroke in _ink_strokes((x + 3*y) % 4):
                for j, ((u,v),(a,b)) in enumerate(zip(stroke,stroke[1:])):
                    w0 = .042 if j else .012
                    w1 = .007 if j == len(stroke)-2 else .042
                    bands.append(((at(u,v-w0),at(a,b-w1),at(a,b+w1),at(u,v+w0)),
                                  color[3],round(190*fade)))
                    bands.append(((at(u,v-w0),at(a,b-w1),at(a,b),at(u,v)),
                                  color[2],round(172*fade)))
    _quad_batch(bands)
    for quad, cel, strength, tilt in accents:
        px, py = _surface_point(quad, 0, 0, dx, dy)
        # A square sprite stays inside a convex tile when its circumradius is smaller
        # than the distance from its center to every edge (also true after rotation).
        clearance = min(abs((bx-ax)*(py-ay) - (by-ay)*(px-ax)) / max(1, hypot(bx-ax, by-ay))
                        for (ax,ay),(bx,by) in zip(quad, (*quad[1:],quad[0])))
        draw_cel(SKILL_PROFILE[skill], cel, px, bottom-py, 1.40*clearance, angle=tilt, opacity=strength*fade)


def draw_tempest_radius(center, radius, progress, ground_position):
    """Two broken rotating storm fronts inside the spell's target-selection radius."""
    if not 0 <= progress < 1 or radius <= 0:
        return
    palette = COLORS["tempest-chain"]
    fade = (1-progress)**1.35
    for side in (0, pi):
        points = []
        for i in range(16):
            t = i/15
            angle = side + .62*progress + 2.05*t
            r = radius*(.70+.21*t)
            x, y, *_ = ground_position((center[0]+r*cos(angle), center[1]+r*sin(angle)))
            points.append((x,y))
        _ribbon(points, 3.0, palette[2], .74*fade)
        _ribbon(points[4:], 1.1, palette[4], .82*fade)
    # The lightning cloud belongs to the resolved storm center; its ring above follows actual radius.
    center_x, center_y, scale = ground_position(center)
    draw_cel(SKILL_PROFILE["tempest-chain"], 4 if progress < .48 else 5,
             center_x, center_y + 46 * scale, (44 + 9 * progress) * scale, opacity=.85 * fade)
