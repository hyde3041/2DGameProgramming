"""Fit the original Defender animations to the healer roster's native proportions."""

from bisect import bisect_left
from pathlib import Path

from PIL import Image

from build_arcane_mage import motion_record, save_json
from build_caster_sprites import IDLE_ORDER, idle_breath
from build_defender_redraw import META, ROSTER, VIEWS
from build_defender_sprites import install, pack
from build_guard_redraw import read_json
from build_guard_sprites import GAME, GRID, PIVOT, PLAYER, ROOT, card, write_png


EDITION = "defender-healer-fit"
WORK = ROOT / ".build" / EDITION
FIT = META / "defender-healer-proportions.json"
SOCKETS = META / "attack/defender-original-sockets.json"
PIXEL_PLAYER = Path("asset/pixel/character/player")


def interpolate(value, stops):
    for (lo, start), (hi, end) in zip(stops, stops[1:]):
        if value <= hi:
            return start + (end - start) * (value - lo) / (hi - lo)
    return stops[-1][1]


def closest(values, target):
    index = bisect_left(values, target)
    if index == 0 or index == len(values):
        return min(index, len(values) - 1)
    return index if values[index] - target < target - values[index - 1] else index - 1


class PoseFit:
    """Use one native coordinate map for every pose of a facing and its VFX sockets."""

    def __init__(self, profile, view):
        i = VIEWS.index(view)
        crown, chin = profile["crown"][i], profile["chin"][i]
        new_crown, new_chin = profile["target_crown"], profile["target_chin"]
        axis = profile["axis"][i]
        # Keep the eye-to-chin band at its painted height. Take height differences
        # from the hair above the brow and blend into the collar below the jaw.
        stops = [(0, 0), (crown, new_crown), (chin - 11, new_chin - 11),
                 (chin, new_chin), (118, 118), (GRID - 1, GRID - 1)]
        self.y = [interpolate(y, stops) for y in range(GRID)]
        head, torso, boot = (profile[k] for k in ("head_width", "torso_width", "boot_width"))
        self.x = []
        for y in range(GRID):
            factor = interpolate(y, [(0, head), (chin - 4, head), (chin + 8, torso),
                                     (122, torso), (135, boot), (GRID - 1, boot)])
            # Beyond the body, translate the outer silhouette as a unit so the
            # handheld shield, mace or outstretched blade keeps its width.
            self.x.append([x + max(-23, min(23, x - axis)) * (factor - 1) for x in range(GRID)])
        self.lookup = []
        for y in range(GRID):
            sy = closest(self.y, y)
            self.lookup.extend(sy * GRID + closest(self.x[sy], x) for x in range(GRID))

    def apply(self, cel):
        pixels = list(cel.getdata())
        fitted = Image.new("RGBA", cel.size)
        fitted.putdata([pixels[i] for i in self.lookup])
        return fitted

    def socket(self, source, fitted):
        x, y = source
        px, py = self.x[y][x], self.y[y]
        # A one-pixel blade tip can fall between destination samples.
        # Attach to visible ink on the same contour in this animation frame.
        near = [(u, v) for v in range(round(py) - 2, round(py) + 3)
                for u in range(round(px) - 2, round(px) + 3)
                if 0 <= u < GRID and 0 <= v < GRID and fitted.getpixel((u, v))[3]]
        if not near:
            raise ValueError(f"Weapon socket {source} has no fitted surface at {(px, py)}")
        return min(near, key=lambda pt: (pt[0] - px) ** 2 + (pt[1] - py) ** 2)


def slim_legs(cel, tracks):
    """Bring the outside contour of each visible shin and boot inward one native dot."""
    fitted = cel.copy()
    src, dst = cel.load(), fitted.load()
    for y in range(min(track[0][0] for track in tracks), max(track[-1][0] for track in tracks) + 1):
        for leg, track in enumerate(tracks):
            if not track[0][0] <= y <= track[-1][0]:
                continue
            center = round(interpolate(y, track))
            if not src[center, y][3]:
                continue
            # Search only towards the outside. In side view the two boots can
            # share one opaque run; the seam between them belongs to both.
            outward = -1 if leg == 0 else 1
            edge = center
            while 0 <= edge + outward < GRID and src[edge + outward, y][3]:
                edge += outward
            radius = abs(edge - center)
            if not 3 <= radius <= 11:
                continue
            # Move the outline and the adjacent shadow together. The middle
            # pixel absorbs the change; the opposite contour stays in place.
            dst[edge, y] = (0, 0, 0, 0)
            for step in range(1, radius + 1):
                x = edge - outward * step
                dst[x, y] = src[x + outward, y]
    return fitted


def fitted_frames(path, fit, state, leg_tracks):
    with Image.open(GAME / path) as sheet:
        if sheet.size != (8 * GRID, 8 * GRID):
            raise ValueError(f"Unexpected source frame layout: {path}")
        native = sheet.convert("RGBA").resize((4 * GRID, 4 * GRID), Image.Resampling.NEAREST)
    frames, cache = [], {}
    for i in range(16):
        x, y = i % 4 * GRID, i // 4 * GRID
        cel = native.crop((x, y, x + GRID, y + GRID))
        key = cel.tobytes()
        if key not in cache:
            tracks = leg_tracks.get(str(i), leg_tracks["0"]) if state == "attack" else leg_tracks["0"]
            cache[key] = slim_legs(fit.apply(cel), tracks)
        frames.append(cache[key])
    if state == "idle" and len(cache) == 1:
        poses = (frames[0], idle_breath(frames[0]))
        frames = [poses[i] for i in IDLE_ORDER]
    return frames


def stage(slug, profile, guides, leg_guides):
    unit, accent = ROSTER[slug]
    stage_dir = WORK / "staged"
    runtime = PLAYER / "main" / unit / EDITION
    source = PIXEL_PLAYER / "main" / unit
    suffix = "fine" if slug == "guardian" else "redrawn"
    edition_id = f"{slug}-{EDITION}"
    rig_path = META / "layers" / f"{edition_id}.json"
    attack_path = META / "sprites" / f"{slug}.json"
    attack = read_json(ROOT / attack_path)
    shared = dict(id=slug, name=attack["name"], fps=16, frames_per_direction=16,
                  cell_size=[2 * GRID, 2 * GRID], pivot=[2 * n for n in PIVOT],
                  layer_rig=rig_path.as_posix())
    idle = dict(shared, cycle_ms=1000, animations={})
    deploy = runtime / "deployment-square.png"
    attack.update(shared, idle_animation_id=edition_id, side_facing="right", native_pixel_art=True,
                  native_fine_art=True, deployment_card=deploy.as_posix(), direction_aliases={"right": "side"},
                  directional_attack_sheets={}, weapon_socket_frames={}, release_points={})
    rig = dict(id=slug, authoring_tool="tools/build_defender_healer_fit.py", native_cell=[GRID, GRID],
               native_pivot=list(PIVOT), proportions=FIT.as_posix(), source_sockets=SOCKETS.as_posix(), views={})
    files = []
    for view in VIEWS:
        fit = PoseFit(profile, view)
        sources = rig["views"][view] = {}
        for state, motions in (("idle", idle["animations"]), ("attack", attack["directional_attack_sheets"])):
            original = source / view / f"{state}-sheet-{suffix}.png"
            sources[state] = original.as_posix()
            frames = fitted_frames(original, fit, state, leg_guides[view][slug])
            path = runtime / view / f"{state}-sheet.png"
            files.append(write_png(stage_dir / "game" / path, pack([(cel,) for cel in frames])))
            motions[view] = motion_record(path, loop=state == "idle")
            if state == "idle" and view == "front":
                files.append(write_png(stage_dir / "game" / deploy, card(frames[0], accent, deployment=True)))
            if state == "attack":
                for key in (view, f"shield_bash_{view}"):
                    if key not in guides:
                        continue
                    pairs = [[fit.socket(point, cel) for point in pair]
                             for pair, cel in zip(guides[key], frames, strict=True)]
                    attack["weapon_socket_frames"][key] = pairs
                tip = attack["weapon_socket_frames"][view][attack["hit_frame"]][1]
                attack["release_points"][view] = [2 * n for n in tip]
    if "native_pixel_source" in attack:
        attack["native_pixel_source"] = {"cell_size": [GRID, GRID], "pivot": list(PIVOT),
                                         "proportions": FIT.as_posix(), "views": rig["views"]}
    for path, data in ((rig_path, rig), (META / "idle" / f"{edition_id}.json", idle), (attack_path, attack)):
        save_json(stage_dir / path, data)
        files.append(stage_dir / path)
    return files


def build(slugs, apply=False):
    fits, sockets = read_json(ROOT / FIT), read_json(ROOT / SOCKETS)
    leg_guides = {view: read_json(ROOT / META / f"defender-leg-fit-{view}.json") for view in VIEWS}
    files = [path for slug in dict.fromkeys(slugs) for path in stage(slug, fits[slug], sockets[slug], leg_guides)]
    if apply:
        changed = [path for path in files if not (target := ROOT / path.relative_to(WORK / "staged")).is_file()
                   or target.read_bytes() != path.read_bytes()]
        if changed:
            install(changed, WORK)
    print(f"Staged {len(files)} fitted Defender outputs in {WORK / 'staged'}")
