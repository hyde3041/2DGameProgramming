"""Draw the seven sniper weapons from the same positions used for their hits."""

from functools import lru_cache
from math import atan2, cos, hypot, pi, sin, tau

import painted_effects
from caster_spell_art import registered_sockets
from expedition_spell_art import _ribbon, draw_pixel_stamp
from sniper_combat import BLADE_CONTACT


PALETTES = {
    "45-pinecone": ((54, 42, 42), (108, 84, 67), (169, 136, 99), (244, 184, 103), (255, 239, 190)),
    "46-april": ((51, 45, 58), (109, 65, 90), (189, 104, 146), (242, 171, 196), (255, 234, 213)),
    "47-pozemka": ((56, 43, 54), (107, 66, 79), (181, 102, 121), (236, 161, 166), (255, 231, 203)),
    "48-fiammetta": ((57, 42, 48), (125, 58, 48), (202, 79, 49), (255, 154, 66), (255, 230, 150)),
    "49-precis": ((41, 42, 63), (79, 77, 117), (141, 127, 199), (201, 208, 239), (223, 255, 242)),
    "50-rosmontis": ((33, 44, 53), (65, 80, 95), (101, 139, 155), (153, 202, 204), (230, 240, 214)),
    "51-typhon": ((58, 44, 57), (91, 66, 86), (158, 112, 154), (217, 171, 188), (255, 235, 189)),
}

SIGNATURES = dict(zip(PALETTES, ("overpressure-burst", "flexible-camouflage", "crossfire-burst",
                                "fixed-barrage", "crescent-orbit", "tactical-walls", "hunting-mark")))
PROFILES = {skill: profile for profile, skill in SIGNATURES.items()}

# Fixed board silhouettes for deployable equipment.
MOTIFS = {
    "typewriter": ("..........111...11.....", "..........131.11451....", ".........145143341.....",
                   ".....111145554341......", "...112334453321........", "..12334544431111.......",
                   ".134544343233344441....", ".1223333122222334511111", "..111111.12344444444451",
                   ".......123331111111111.", "......1233341..........", "......113431...........",
                   ".....12232221..........", "....1221.1221..........", "...1221...1231.........",
                   "..1231.....1231........", ".1231.......1231.......", ".111.........111......."),
    "tactical-wall": (".........111....", ".......123441...", ".....123455541..", "...12345544431..",
                      ".1234554443311..", ".1344444433321..", ".1233333343321..", ".1232233343321..",
                      ".1234223343321..", ".1234422343321..", ".1233442243321..", ".1233444243321..",
                      ".1233442243321..", ".1234422343321..", ".1234223343321..", ".1233333343321..",
                      ".1223333343321..", ".1223333343321..", ".1122333343321..", "..122233334321..",
                      "...1222334431...", "....11233441....", "......11231.....", "........11......"),
}
MOTIFS["typewriter-left"] = tuple(row[::-1] for row in MOTIFS["typewriter"])


@lru_cache(maxsize=7)
def sockets(profile):
    return registered_sockets(profile.partition("-")[2])


def stamp(profile, x, y, size, angle=0, opacity=1, *, motif=None):
    if motif is None:
        # The orbit renderer supplies its collision diameter in units of a 14-pixel blade.
        painted_effects.draw_cel(profile, 1, x, y, 16*size, angle=angle, opacity=opacity)
    else:
        draw_pixel_stamp(profile + ":" + motif, MOTIFS[motif], PALETTES[profile], x, y, size, angle, opacity)


def muzzle(profile, direction, foot):
    front, back, right = sockets(profile)[2]
    sx, sy = {"down":front, "up":back, "right":right, "left":(-right[0],right[1])}[direction]
    x, y, scale = foot
    return x+sx*scale, y+sy*scale


def projectile(profile, x, y, size, angle, *, heavy=False):
    _, shadow, mid, light, _ = PALETTES[profile]
    length = (28 if heavy else 16)*size
    ca, sa = cos(angle), sin(angle)
    tail = (x-ca*length, y-sa*length)
    _ribbon([tail, (x-ca*length*.4, y-sa*length*.4), (x,y)], 1.9*size, mid, .70)
    if profile == "48-fiammetta":
        _ribbon([tail,(x,y)], 3*size, shadow, .85)
        _ribbon([(x-ca*length*.65,y-sa*length*.65),(x,y)], 1.7*size, light, 1)
    painted_effects.draw_flight(profile, x, y, size, angle, awakened=heavy)


def impact(effect, age, position_on_map, monster_position):
    profile = effect.profile
    if profile == "46-april" and effect.kind == "cast" and effect.skill_slot == 2:
        x, y, size = position_on_map(effect.pos, elevated=True)
        painted_effects.draw_contact(profile, x, y+30*size, size, age/.46, awakened=True,
                                     flip="h" if effect.direction == "left" else "")
        return
    if effect.kind in ("cast", "buff", "device-placement") or effect.on_player:
        return
    duration = min(.36, effect.duration-effect.visual_delay)
    if not 0 <= age < duration:
        return
    if effect.target is None:
        x, y, size = position_on_map(effect.pos)
    else:
        x, y, size = monster_position(effect.target)
    y += 30*size
    t = age/duration
    light = PALETTES[profile][3]
    fade = (1-t)**1.25
    if profile == "45-pinecone" and effect.source_pos is not None:
        sx, sy = muzzle(profile, effect.direction, position_on_map(effect.source_pos, elevated=True))
        dx,dy = x-sx,y-sy
        length = max(1,hypot(dx,dy))
        painted_effects.draw_source(profile, sx, sy, size, age/.16, angle=atan2(dy,dx))
        for spread in (-1,0,1):
            bend = spread*4*size
            points = [(sx,sy), (sx+dx*.65-dy/length*bend,sy+dy*.65+dx/length*bend),
                      (x-dy/length*bend, y+dx/length*bend)]
            _ribbon(points,size,light,fade*.78)
    # The phoenix blooms once at the ground impact. Targets caught by the blast shed embers.
    if effect.kind == "fixed-barrage":
        painted_effects.draw_cel(profile, 5, x, y+6*t*size, 32*size, opacity=fade)
    else:
        painted_effects.draw_contact(profile, x, y, size, t, awakened=effect.skill_slot == 2,
                                     flip="h" if effect.direction == "left" else "")


def draw_device(device, now, foot):
    x,y,size = foot
    if device.sprite == "typewriter":
        dx = device.facing
        kick = max(0,1-(now-device.last_attack)/.17)
        stamp("47-pozemka",x-2*dx*size*kick,y+12*size,1.45*size,
              motif="typewriter" if dx>=0 else "typewriter-left")
    else:
        land = min(1,max(0,(now-device.created)/.14))
        stamp("50-rosmontis",x,y+(22+(1-land)**2*32)*size,1.82*size, .06*device.facing,
              motif="tactical-wall")
        # Each deployed wall strikes its own tile, even if there is no enemy there.
        painted_effects.draw_contact("50-rosmontis", x, y+12*size, .84*size,
                                     (now-device.created-.14)/.36, awakened=True)


def _arc(x,y,rx,ry,start,sweep):
    return [(x+rx*cos(start+sweep*i/12), y+ry*sin(start+sweep*i/12)) for i in range(13)]


def barrage_blast(center, radius, phase, ground_position):
    if not 0 <= phase < 1:
        return
    profile = "48-fiammetta"
    x, y, size = ground_position(center)
    fade = (1-phase)**.74
    painted_effects.draw_contact(profile, x, y+16*size, 1.25*size, phase, awakened=True)
    for i in range(9):
        angle = tau*(i+.3)/9
        r = radius*(.32+.60*phase)*(1-.14*(i%2))
        u,v,scale = ground_position((center[0]+r*cos(angle),center[1]+r*sin(angle)))
        painted_effects.draw_cel(profile, 5, u, v+(4+phase*7)*scale, (22-5*phase)*scale,
                                angle=angle*.18, opacity=fade*(.76 if i%2 else .90))


def _mark(monster, now, monster_position):
    x,y,size = monster_position(monster)
    ink, _, mid, light, _ = PALETTES["51-typhon"]
    y += 46*size
    radius = (10+sin(now*4)*1.4)*size
    for k in range(3):
        arc = _arc(x,y,radius,radius*.64,tau*k/3+now*.6,1.22)
        _ribbon(arc,2.3*size,ink,.84)
        _ribbon(arc[2:],1.3*size,light,.96)
    for side in (-1,1):
        _ribbon([(x+side*radius*.50,y+7*size),(x+side*radius*.88,y+12*size),
                 (x+side*radius*.72,y+15*size)],1.5*size,mid,.9)


def _veil(foot, now):
    x,y,size = foot
    for side in (-1,1):
        sway = sin(now*3.9+side)*2*size
        _ribbon([(x+side*15*size+sway,y+6*size),(x+side*19*size,y+21*size),
                 (x+side*15*size+sway,y+31*size)],size,(227,175,204),.54)
        drift = (now*.68 + (0 if side < 0 else .5)) % 1
        painted_effects.draw_cel("46-april", 5, x+side*(13+4*drift)*size, y+(31-23*drift)*size,
                                (14+4*drift)*size, angle=side*drift*.65, opacity=.62*sin(pi*drift))


def draw_sniper_field(combat, characters, now, *, ground_position, position_on_map, monster_position):
    for caster in characters:
        if not caster.deployed or caster.hp <= 0:
            continue
        if caster.profile == "46-april" and caster.camouflaged(now):
            _veil(position_on_map(caster.pos,elevated=True),now)
        elif caster.profile == "51-typhon":
            target = combat.snipers.marked(caster)
            if target is not None:
                _mark(target,now,monster_position)
        elif caster.profile == "49-precis":
            # Each blade sits above its own collision point, including on slopes.
            cx,cy,_ = ground_position(caster.pos)
            for blade in combat.snipers.blades(caster,now):
                x,y,size = ground_position(blade)
                bx,by,_ = ground_position((blade[0]+BLADE_CONTACT,blade[1]))
                blade_scale = max(.6, hypot(bx-x,by-y)/7)
                angle = atan2(y-cy,x-cx)
                _ribbon([(x-3*size,y),(x+3*size,y)],1.1*size,(38,38,55),.76)
                y += 19*size
                for step in (2,1,0):
                    a = angle-step*.19
                    stamp(caster.profile,x+step*sin(a)*4*size,y-step*cos(a)*3*size,
                          blade_scale*(1-step*.09),a+.25,1 if step==0 else .24/step)

    for salvo in combat.snipers.salvos:
        if not salvo.started <= now < salvo.lands:
            continue
        t = (now-salvo.started)/(salvo.lands-salvo.started)
        profile = salvo.owner.profile
        sx,sy = muzzle(profile,salvo.owner.direction,position_on_map(salvo.origin,elevated=True))
        if salvo.target is not None:
            tx,ty,size = monster_position(salvo.target)
            ty += 32*size
        else:
            tx,ty,size = ground_position(salvo.aim)
        lift = (82 if profile=="51-typhon" else 49)*size
        dx,dy = tx-sx,ty-sy
        angle = atan2(dy+4*lift*(1-2*t),dx)
        if t < .30:
            painted_effects.draw_source(profile, sx, sy, size, t/.30, angle=angle)
        projectile(profile,sx+dx*t,sy+dy*t+4*lift*t*(1-t),size,angle,heavy=True)
