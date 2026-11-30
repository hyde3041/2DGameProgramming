import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "game/code"))

from character import Player
from character_skills import CHARACTER_SKILLS, SWORD_RAIN_INTERVAL, SWORD_RAIN_SECONDS, SWORD_RAIN_WINDUP, character_skill
from monster import Monster
from player_combat import PlayerCombat
from skill_motion import skill_cast_duration, skill_motion_style


def player(profile, **overrides):
    attributes = dict(attackSpeed=0, damage=20, hp=100, maxHp=100, cost=5, deployed=True, mp=100, champion_copies=3)
    attributes.update(overrides)
    return Player(profile=profile, **attributes)


def enemy(x, y, **overrides):
    attributes = dict(attackSpeed=1, damage=20, hp=100)
    attributes.update(overrides)
    return Monster(pos=[x, y], **attributes)


class CharacterSkillsTests(unittest.TestCase):
    def setUp(self):
        self.combat = PlayerCombat()

    def cast(self, caster, slot, enemies=(), *, allies=(), now=0):
        return self.combat.use_character_skill(caster, slot, [caster, *allies], enemies, now)

    def test_sword_rain_hits_ground_and_air_on_two_timed_waves(self):
        texas = player("19-chainbreaker")
        front, rear, diagonal, outside = enemy(0, -2), enemy(0, 2, airborne=True), enemy(1, 1), enemy(2, 1)
        targets = [front, rear, diagonal, outside]
        self.assertTrue(self.cast(texas, 2, targets))
        area, = self.combat.impact_areas
        self.assertEqual(len(area.cells), 13)
        self.assertTrue({(0, -2), (0, 2), (1, 1)} <= area.cells)
        self.assertNotIn((2, 1), area.cells)
        self.combat.update([texas], targets, SWORD_RAIN_WINDUP - .001)
        self.assertEqual([t.hp for t in targets], [100] * 4)
        self.combat.update([texas], targets, SWORD_RAIN_WINDUP)
        self.assertEqual([t.hp for t in targets], [79, 79, 79, 100])
        self.assertTrue(rear.is_stunned(.3))
        self.assertFalse(outside.is_stunned(.3))
        outside.pos = [0, 1]
        second = SWORD_RAIN_WINDUP + SWORD_RAIN_INTERVAL
        self.combat.update([texas], targets, second)
        self.assertEqual([t.hp for t in targets], [58, 58, 58, 79])
        self.assertTrue(outside.is_stunned(second + 1.99))
        self.assertFalse(outside.is_stunned(second + 2.01))
        self.assertEqual([e.started_at for e in self.combat.effects if e.kind == "sword-rain-wave"],
                         [SWORD_RAIN_WINDUP, second])

    def test_sword_rain_refunds_cost_once_even_on_an_empty_field(self):
        from user import User
        user = User()
        user.cost = 94
        combat = PlayerCombat(gain_deployment_cost=user.gain_deployment_cost)
        texas = player("19-chainbreaker")
        self.assertTrue(combat.use_character_skill(texas, 2, [texas], [], 0))
        self.assertEqual((user.cost, texas.mp), (99, 72))
        user.cost = 0
        self.assertFalse(combat.use_character_skill(texas, 2, [texas], [], .1))
        self.assertEqual((user.cost, texas.mp), (0, 72))
        combat.update([texas], [], 1)
        self.assertTrue(combat.use_character_skill(texas, 2, [texas], [], 2))
        self.assertEqual(user.cost, 9)

    def test_sword_rain_lands_on_its_tile_in_both_halves_of_the_screen(self):
        import skill_vfx
        cells = [(0, 0), (0, 1)]
        def tile_polygon(cell):
            top = 100 + cell[1] * 300
            return ((20, top), (60, top), (60, top + 30), (20, top + 30))

        with patch.object(skill_vfx.pico2d, "get_canvas_height", return_value=600), \
                patch.object(skill_vfx, "draw_pixel_stamp") as stamp:
            skill_vfx._draw_sword_rain(cells, SWORD_RAIN_WINDUP / SWORD_RAIN_SECONDS, tile_polygon)
        self.assertEqual(stamp.call_count, 2)
        for call, target_y in zip(stamp.call_args_list, (115, 415)):
            _, _, _, _, y, size, _, _ = call.args
            self.assertAlmostEqual(599 - (y - 8 * size), target_y)

    def test_dawn_cleave_sweeps_once_per_strike_and_marks_each_enemy(self):
        sword = player("22-dawnblade", attackSpeed=1, direction="right")
        targets = [enemy(1, 0), enemy(2, 1, hp=1), enemy(-2, 0)]
        self.combat.update([sword], [], 0)
        self.combat.update([sword], [], 6)
        self.assertEqual(self.combat.skill_auras([sword], 6)[0].stacks, 6)
        self.assertTrue(self.cast(sword, 2, targets, now=6))
        self.combat.update([sword], targets, 6)
        strike = 6 + sword.attack_hit_phase
        self.combat.update([sword], targets, strike - .01)
        self.assertGreater(self.combat.skill_auras([sword], strike - .01)[0].windup, 0)
        self.assertFalse(any(effect.kind == "dawn-sweep" for effect in self.combat.effects))
        self.assertFalse(self.combat.impact_areas)
        cells, added = sword.extended_attack_range()
        self.assertEqual(cells, sword.attack_cells())
        self.assertEqual(added, cells - sword.attack_cells(base=True))
        self.assertIn((3, 1), added)
        self.combat.update([sword], targets, strike)
        self.combat.update([sword], targets, strike)
        sweep, = [effect for effect in self.combat.effects if effect.kind == "dawn-sweep"]
        self.assertEqual((sweep.pos, sweep.direction, sweep.started_at), (tuple(sword.pos), "right", strike))
        self.assertEqual({e.pos for e in self.combat.effects if e.kind == "dawn-cleave"}, {(1, 0), (2, 1)})
        impact, = self.combat.impact_areas
        self.assertEqual((impact.cells, impact.direction, impact.started_at), (cells, "right", strike))
        self.assertEqual({id(effect.target): effect.damage for effect in self.combat.effects if effect.damage},
                         {id(targets[0]): 59, id(targets[1]): 1})
        self.assertEqual([target.hp for target in targets], [41, 0, 100])
        aura, = self.combat.skill_auras([sword], strike)
        self.assertEqual((aura.kinds, aura.stacks, aura.windup), (("dawn-cleave",), 5, 0))
        self.combat.update([sword], [], 15)
        self.assertFalse(self.combat.skill_auras([sword], 15))
        self.assertFalse(self.combat.impact_areas)
        self.assertEqual(sword.extended_attack_range(), (set(), set()))

    def test_all_authored_skill_slots_match_the_runtime_specs(self):
        metadata = json.loads((ROOT / "metadata/character/skills.json").read_text(encoding="utf-8"))
        definitions = {entry["id"]: entry["skills"] for entry in metadata["characters"]}
        self.assertEqual(sum(map(len, CHARACTER_SKILLS.values())), 101)
        self.assertEqual(metadata["skill_count"], sum(map(len, CHARACTER_SKILLS.values())))
        self.assertEqual(set(definitions), {profile.split("-", 1)[1] for profile in CHARACTER_SKILLS})
        for profile, specs in CHARACTER_SKILLS.items():
            entries = definitions[profile.split("-", 1)[1]]
            self.assertEqual(len(entries), len(specs))
            for slot, entry in enumerate(entries, 1):
                skill = character_skill(profile, slot)
                self.assertEqual(skill.id, entry["id"])
                self.assertGreater(skill.mp_cost, 0)
                self.assertTrue(skill.detail)

    def test_arcane_mage_second_slot_stays_unavailable_at_two_stars(self):
        mage = player("10-arcane-mage", champion_copies=1)
        self.assertEqual(mage.star_level, 1)
        self.assertTrue(mage.is_skill_unlocked(1))
        self.assertFalse(mage.is_skill_unlocked(2))
        self.assertTrue(self.cast(mage, 1))
        self.assertEqual(mage.mp, 86)
        mage.champion_copies = 3
        self.assertEqual(mage.star_level, 2)
        self.assertIsNone(character_skill(mage.profile, 2))
        self.assertFalse(mage.is_skill_unlocked(2))
        self.assertFalse(self.cast(mage, 2))
        self.assertEqual(mage.mp, 86)

    def test_unavailable_skills_or_no_effect_do_not_spend_mp(self):
        sword = player("0-swordsman", champion_copies=1, mp=13)
        target = enemy(0, -1)
        self.assertFalse(self.cast(sword, 1, [target]))
        sword.mp = 100
        self.assertFalse(self.cast(sword, 2, [target]))
        self.assertFalse(self.cast(sword, True, [target]))
        cleric = player("4-cleric")
        self.assertFalse(self.cast(cleric, 1))
        self.assertEqual(cleric.mp, 100)
        self.assertFalse(self.combat.use_character_skill(sword, 1, [], [target], 0))
        sword.deployed = False
        self.assertFalse(self.cast(sword, 1, [target]))
        sword.deployed, sword.hp = True, 0
        self.assertFalse(self.cast(sword, 1, [target]))
        self.assertEqual((sword.mp, target.hp, self.combat.effects), (100, 100, []))

    def test_new_first_slots_boost_regular_attacks_for_their_duration(self):
        cases = (
            ("0-swordsman", 14, 6, 30, 1.0),
            ("3-crossbowman", 14, 5, 50, 1.0),
            ("6-frost-mage", 14, 7, 0, 1.35),
            ("7-shadow-thief", 14, 6, 0, 1.55),
            ("9-whitehair", 16, 7, 40, 1.0),
            ("10-arcane-mage", 14, 6, 30, 1.0),
        )
        for profile, cost, duration, damage_bonus, speed in cases:
            with self.subTest(profile=profile):
                self.combat = PlayerCombat()
                champion = player(profile, attackSpeed=1)
                target = enemy(0, -1)
                self.assertTrue(self.cast(champion, 1))
                self.assertEqual((champion.mp, self.combat.projectiles), (100 - cost, []))
                self.assertEqual([effect.kind for effect in self.combat.effects], ["buff"])
                self.assertEqual(champion.skill_damage_bonus(duration - 0.01), damage_bonus)
                self.assertEqual(champion.skill_damage_bonus(duration), 0)

                self.combat.update([champion], [target], 0)
                hit_at = champion.attack_hit_phase / speed
                self.combat.update([champion], [target], hit_at - 0.01)
                self.assertEqual((target.hp, self.combat.projectiles), (100, []))
                self.combat.update([champion], [target], hit_at)
                self.combat.update([champion], [target], hit_at + 0.2)
                self.assertEqual(target.hp, 100 - 20 * (100 + damage_bonus) // 100)
                self.assertAlmostEqual(champion.attack_cycles(1), speed)
                self.assertAlmostEqual(champion.attack_cycles(duration + 1) - champion.attack_cycles(duration), 1)

    def test_sword_dance_damage_and_speed_apply_to_normal_attack_then_expire(self):
        sword = player("0-swordsman", attackSpeed=1)
        target = enemy(0, -1, hp=500)
        self.assertTrue(self.cast(sword, 2))
        self.assertEqual((sword.mp, sword.skill_damage_bonus(0), self.combat.effects[-1].kind), (72, 35, "buff"))
        self.combat.update([sword], [target], 0)
        self.combat.update([sword], [target], 0.43)
        self.assertEqual(target.hp, 500)
        self.combat.update([sword], [target], 0.46)
        self.assertEqual(target.hp, 473)
        self.combat.update([sword], [target], 9)
        self.assertEqual((target.hp, sword.skill_damage_bonus(9), sword.damage, sword.attackSpeed), (453, 0, 20, 1))

    def test_guardian_reduces_received_damage_and_can_bash_only_its_blocked_enemy(self):
        guard = player("1-guardian")
        adjacent, blocked = enemy(0, -1, direction="up"), enemy(0, 0)
        self.assertTrue(self.cast(guard, 1))
        self.assertTrue(adjacent.try_attack([guard], now=0))
        adjacent.update(0.5)
        self.assertEqual(guard.hp, 89)
        self.assertFalse(self.cast(guard, 2, [adjacent, blocked], now=1))
        blocked.blockedBy = guard
        self.assertTrue(self.cast(guard, 2, [adjacent, blocked], now=1))
        self.assertEqual((adjacent.hp, blocked.hp, guard.mp), (100, 68, 62))
        self.assertTrue(blocked.is_stunned(3.49))
        self.assertFalse(blocked.is_stunned(3.5))
        self.assertEqual([effect.kind for effect in self.combat.effects[-2:]], ["stun", "cast"])

    def test_archer_haste_and_split_shots_resolve_at_locked_targets(self):
        archer = player("2-archer", attackSpeed=1)
        self.assertTrue(self.cast(archer, 1))
        archer.update_state([enemy(0, -1)], now=0)
        self.assertAlmostEqual(archer.attack_cycles(1), 1.65)
        archer.attackSpeed = 0
        targets = [enemy(x, y) for x, y in [(0, -1), (-1, -1), (1, -1), (0, -2), (0, -3)]]
        self.assertTrue(self.cast(archer, 2, targets))
        self.assertEqual((len(self.combat.projectiles), archer.mp), (4, 58))
        self.assertTrue(all(shot.skill_slot == 2 for shot in self.combat.projectiles))
        self.assertEqual(self.combat.effects[-1].kind, "cast")
        self.combat.update([archer], targets, 0.5)
        self.assertEqual([target.hp for target in targets], [70, 70, 70, 70, 100])
        self.assertEqual([effect.skill_slot for effect in self.combat.effects if effect.kind == "skill"], [2] * 4)

    def test_skill_projectile_does_not_travel_before_its_cast_frame(self):
        archer = player("2-archer")
        target = enemy(0, -1)
        self.combat.update([archer], [target], 0)
        self.assertTrue(self.cast(archer, 2, [target], now=1))
        self.combat.update([archer], [target], 1)
        self.assertEqual((target.hp, self.combat.projectiles[0].pos), (100, (0, 0)))
        self.combat.update([archer], [target], 1.2)
        self.assertEqual(target.hp, 70)

    def test_crossbow_snipe_hits_one_nearest_target(self):
        crossbow = player("3-crossbowman", direction="right", attackRange=[(0, -1), (0, -3), (1, -1)])
        near, far, side = enemy(1, 0), enemy(3, 0), enemy(1, 1)
        targets = [far, side, near]
        self.assertTrue(self.cast(crossbow, 2, targets))
        self.assertEqual(len(self.combat.projectiles), 1)
        self.assertIs(self.combat.projectiles[0].target, near)
        self.assertEqual(self.combat.effects[-1].kind, "cast")
        self.combat.update([crossbow], targets, 0.1)
        self.assertEqual((near.hp, far.hp, side.hp, crossbow.mp), (44, 100, 100, 72))
        self.assertEqual(len(self.combat.projectiles), 0)

    def test_cleric_chooses_the_wounded_ally_in_range_then_heals_the_group(self):
        cleric = player("4-cleric")
        low, high = player("0-swordsman", pos=[0, -1], hp=20), player("1-guardian", pos=[1, -1], hp=85)
        out = player("7-shadow-thief", pos=[3, 0], hp=5)
        dead = player("2-archer", pos=[0, -2], hp=0)
        party = [low, high, out, dead]
        self.assertTrue(self.cast(cleric, 1, allies=party))
        self.assertEqual((low.hp, high.hp), (55, 85))
        self.assertTrue(self.cast(cleric, 2, allies=party))
        self.assertEqual((low.hp, high.hp, out.hp, dead.hp, cleric.mp), (85, 100, 5, 0, 58))
        self.assertEqual([effect.kind for effect in self.combat.effects], ["heal", "cast", "heal", "heal", "cast"])
        self.assertEqual([effect.skill_slot for effect in self.combat.effects], [1, 1, 2, 2, 2])
        self.assertEqual(self.combat.effects[-1].pos, tuple(cleric.pos))
        releases = [effect for effect in self.combat.effects if effect.source_pos is not None]
        self.assertEqual([(effect.source_pos, effect.pos) for effect in releases],
                         [(tuple(cleric.pos), tuple(ally.pos)) for ally in (low, low, high)])

    def test_herbalist_recovers_hp_on_battle_ticks_and_cancels_on_retreat(self):
        herbalist = player("5-herbalist")
        ally = player("0-swordsman", pos=[0, -1], hp=10)
        self.assertTrue(self.cast(herbalist, 1, allies=[ally]))
        self.assertEqual(ally.hp, 42)
        self.assertTrue(self.cast(herbalist, 2, allies=[ally]))
        for now, expected in ((0.9, 42), (1.0, 48), (3.75, 60), (3.75, 60), (8, 90), (9, 90)):
            self.combat.update([herbalist, ally], [], now)
            self.assertEqual(ally.hp, expected)
        self.assertTrue(self.cast(herbalist, 2, allies=[ally], now=9))
        self.combat.forget_character_skills(herbalist)
        self.combat.update([herbalist, ally], [], 10)
        self.assertEqual((ally.hp, herbalist.mp), (90, 36))

    def test_frost_controls_every_enemy_in_range_and_rejects_same_time_recast(self):
        mage = player("6-frost-mage")
        targets = [enemy(-1, -1), enemy(1, -2), enemy(0, -3)]
        self.assertTrue(self.cast(mage, 2, targets, now=1))
        self.assertFalse(self.cast(mage, 2, targets, now=1))
        self.assertEqual((mage.mp, [effect.kind for effect in self.combat.effects]), (70, ["stun", "stun", "cast"]))
        self.assertEqual([target.is_stunned(2) for target in targets], [True, True, False])
        self.assertEqual({id(effect.target) for effect in self.combat.effects if effect.source_pos == tuple(mage.pos)},
                         {id(targets[0]), id(targets[1])})
        self.assertFalse(any(target.is_stunned(4) for target in targets))

    def test_thief_stuns_one_target(self):
        thief = player("7-shadow-thief")
        close, side, farther = enemy(0, -1), enemy(-1, -1), enemy(0, -2)
        targets = [farther, side, close]
        self.assertTrue(self.cast(thief, 2, targets))
        self.assertEqual([target.is_stunned(2) for target in targets], [False, False, True])

    def test_whitehair_second_slot_delivers_ten_timed_hits_and_final_stun(self):
        whitehair = player("9-whitehair")
        target = enemy(0, -1, hp=300)
        self.assertFalse(self.cast(whitehair, 2))
        self.assertEqual(whitehair.mp, 100)
        self.assertTrue(self.cast(whitehair, 2, [target]))
        self.assertEqual((whitehair.mp, target.hp), (70, 292))
        for tick in range(1, 10):
            self.combat.update([whitehair], [target], tick / 10)
            self.assertEqual(target.hp, 300 - 8 * (tick + 1))
        self.assertTrue(target.is_stunned(1))
        self.assertFalse(target.is_stunned(3))

    def test_second_skill_motion_starts_only_on_success_and_ends_on_retreat(self):
        archer = player("2-archer")
        self.assertTrue(self.cast(archer, 1))
        self.assertIsNone(self.combat.skill_motion(archer, 0))
        self.assertFalse(self.cast(archer, 2))
        self.assertIsNone(self.combat.skill_motion(archer, 0))
        self.assertTrue(self.cast(archer, 2, [enemy(0, -1)], now=1))
        cast = self.combat.skill_motion(archer, 1)
        self.assertEqual((cast.skill_id, cast.mode, cast.progress), ("split-arrows", "cast", 0))
        self.combat.forget_character_skills(archer)
        self.assertIsNone(self.combat.skill_motion(archer, 1))

    def test_sword_dance_moves_from_cast_to_enhanced_attack_until_it_expires(self):
        sword = player("0-swordsman", attackSpeed=1)
        self.assertTrue(self.cast(sword, 2))
        self.assertEqual(self.combat.skill_motion(sword, 0).mode, "cast")
        now = skill_cast_duration(skill_motion_style("sword-dance")) + .1
        target = enemy(0, -1, hp=1000)
        self.combat.update([sword], [target], now)
        self.assertEqual(self.combat.skill_motion(sword, now).mode, "attack")
        self.assertEqual(sword.pos, [0, 0])
        self.combat.update([sword], [target], 8)
        self.assertIsNone(self.combat.skill_motion(sword, 8))

    def test_white_storm_motion_follows_each_hit_and_stops_if_target_dies(self):
        sword = player("9-whitehair")
        target = enemy(0, -1, hp=16)
        self.assertTrue(self.cast(sword, 2, [target]))
        first = self.combat.skill_motion(sword, 0)
        self.assertEqual((first.mode, first.progress, first.alternate), ("attack", 0, False))
        self.combat.update([sword], [target], .1)
        second = self.combat.skill_motion(sword, .1)
        self.assertEqual((target.hp, second.mode, second.progress, second.alternate), (0, "attack", 0, True))
        self.combat.update([sword], [target], .22)
        self.assertIsNone(self.combat.skill_motion(sword, .22))

    def test_thunder_forms_uses_the_double_cast_pose_only_after_mastery(self):
        fist = player("23-thunder-fist", maxMp=150, mp=150)
        target = enemy(0, -1, hp=1000)
        for now in range(5):
            self.assertTrue(self.cast(fist, 2, [target], now=now))
            self.assertFalse(self.combat.skill_motion(fist, now).alternate)
        before = target.hp
        self.combat.update([fist], [target], 5)  # Mastered forms now cast automatically.
        pose = self.combat.skill_motion(fist, 5)
        self.assertEqual((pose.skill_id, pose.mode, pose.alternate), ("thunder-forms", "cast", True))
        strikes = [effect for effect in self.combat.effects if effect.kind == "thunder-forms" and effect.started_at == 5]
        self.assertEqual([effect.skill_slot for effect in strikes], [2, 2])
        self.assertEqual(target.hp, before - 68)
        self.assertEqual([effect.follow_up for effect in strikes], [False, True])
        self.assertLess(0, strikes[0].visual_delay)
        self.assertLess(strikes[0].visual_delay, strikes[1].visual_delay)
        areas = [area for area in self.combat.impact_areas if area.started_at >= 5]
        self.assertEqual([area.started_at for area in areas],
                         [strike.started_at + strike.visual_delay for strike in strikes])
        radius = character_skill(fist.profile, 2).radius
        self.assertTrue(all((area.center, area.radius) == (tuple(target.pos), radius) for area in areas))


if __name__ == "__main__":
    unittest.main()
