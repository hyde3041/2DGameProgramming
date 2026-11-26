import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from monster import Monster
from player_combat import ATTACK_HIT_FRAMES, PlayerCombat, SkillAura


def player(profile, **overrides):
    values = dict(attackSpeed=1, damage=10, hp=100, cost=5, deployed=True)
    values.update(overrides)
    return Player(profile=profile, **values)


def enemy(x, y, hp=100):
    return Monster(attackSpeed=1, damage=10, hp=hp, pos=[x, y])


def hit_time(character):
    return ATTACK_HIT_FRAMES[character.profile] / (16 * character.attackSpeed)


class PlayerCombatTests(unittest.TestCase):
    def setUp(self):
        self.combat = PlayerCombat()

    def test_melee_hits_every_live_in_range_enemy_once_on_the_strike(self):
        swordswoman = player("9-whitehair", direction="left")
        left, right = enemy(-1, 1), enemy(-1, -1)
        out_of_range = enemy(-2, 0)
        defeated = enemy(-1, 0, hp=0)
        escaped = enemy(0, 0)
        escaped.reachedGoal = True
        monsters = [left, right, out_of_range, defeated, escaped]
        impact = hit_time(swordswoman)

        self.combat.update([swordswoman], monsters, 0)
        self.combat.update([swordswoman], monsters, impact - 0.01)
        self.assertEqual([m.hp for m in monsters], [100, 100, 100, 0, 100])
        self.combat.update([swordswoman], monsters, impact)
        self.combat.update([swordswoman], monsters, impact)
        self.assertEqual([m.hp for m in monsters], [90, 90, 100, 0, 100])
        self.assertFalse(self.combat.projectiles)
        self.assertEqual({effect.pos for effect in self.combat.effects}, {(-1, 1), (-1, -1)})

        self.combat.update([swordswoman], monsters, impact + 3)
        self.assertEqual([left.hp, right.hp], [80, 80])
        self.assertEqual(len(self.combat.effects), 2)

    def test_projectile_hits_one_locked_target_on_arrival(self):
        archer = player("2-archer")
        farther = enemy(0, -2)
        target = enemy(0, -1)
        monsters = [farther, target]
        release = hit_time(archer)

        self.combat.update([archer], monsters, 0)
        self.combat.update([archer], monsters, release)
        self.combat.update([archer], monsters, release)
        shot, = self.combat.projectiles
        self.assertIs(shot.target, target)
        self.assertEqual(shot.pos, (0, 0))
        self.assertEqual([farther.hp, target.hp], [100, 100])
        self.assertFalse(self.combat.effects)

        farther.pos = [0, -0.5]  # On the flight path, but not the selected target.
        target.pos = [0, -1.5]
        self.combat.update([archer], monsters, release + 0.05)
        self.assertAlmostEqual(shot.pos[1], -0.45)
        self.assertEqual([farther.hp, target.hp], [100, 100])
        self.combat.update([archer], monsters, release + 0.20)
        self.assertEqual([farther.hp, target.hp], [100, 90])
        self.assertFalse(self.combat.projectiles)
        self.assertEqual([effect.pos for effect in self.combat.effects], [(0, -1.5)])

    def test_arcane_bolt_releases_at_frame_seven_and_hits_only_the_nearest_enemy(self):
        mage = player("10-arcane-mage", pos=[4, -4], direction="right")
        self.assertEqual(mage.attack_cells(), {(4, -4), (5, -4), (6, -5), (6, -4), (6, -3), (7, -4)})
        near, far, flank = enemy(5, -4), enemy(7, -4), enemy(6, -3)
        monsters = [far, flank, near]
        release = 7 / 16
        self.combat.update([mage], monsters, 0)
        self.combat.update([mage], monsters, release - 0.001)
        self.assertEqual(self.combat.projectiles, [])
        self.combat.update([mage], monsters, release)
        self.combat.update([mage], monsters, release)
        self.assertEqual(mage.sprite_frame(16, 16, 16), ("attack", 7))
        bolt, = self.combat.projectiles
        self.assertEqual((bolt.profile, bolt.pos, bolt.speed), (mage.profile, (4, -4), 6.0))
        self.assertIs(bolt.target, near)
        self.combat.update([mage], monsters, release + 0.1)
        self.assertAlmostEqual(bolt.pos[0], 4.6)
        self.assertEqual([target.hp for target in monsters], [100, 100, 100])
        self.combat.update([mage], monsters, release + 0.17)
        self.assertEqual([target.hp for target in monsters], [100, 100, 90])
        self.assertEqual(self.combat.projectiles, [])
        self.assertEqual(self.combat.effects[-1].profile, mage.profile)

    def test_attack_opens_from_current_idle_and_finishes_movement_after_a_kill(self):
        sword = player("0-swordsman", direction="left")
        target = enemy(-1, 0, hp=10)
        self.combat.update([sword], [], 0)
        self.combat.update([sword], [], 0.5)
        self.assertEqual(sword.sprite_frame(16, 16, 16), ("idle", 8))
        self.combat.update([sword], [target], 0.5)
        self.assertEqual(sword.sprite_frame(16, 16, 16), ("idle", 8))

        impact = 0.5 + hit_time(sword)
        self.combat.update([sword], [target], impact)
        self.assertEqual((target.hp, sword.sprite_frame(16, 16, 16)), (0, ("attack", 10)))
        self.combat.update([sword], [], impact + 0.025)
        self.assertEqual(sword.state, "idle")
        self.assertEqual(sword.sprite_frame(16, 16, 16), ("attack", 10))
        self.combat.update([sword], [], impact + 0.125)
        self.assertEqual(sword.sprite_frame(16, 16, 16), ("attack", 12))
        self.combat.update([sword], [], impact + 0.275)
        self.assertEqual(sword.sprite_frame(16, 16, 16), ("idle", 0))

    def test_unreleased_windup_returns_in_reverse_without_launching(self):
        archer = player("2-archer")
        target = enemy(0, -1)
        self.combat.update([archer], [target], 0)
        self.combat.update([archer], [target], 0.25)
        self.assertEqual(archer.sprite_frame(16, 16, 16), ("attack", 4))
        target.pos = [0, -5]
        self.combat.update([archer], [target], 0.275)
        self.combat.update([archer], [target], 0.325)
        self.assertEqual(archer.sprite_frame(16, 16, 16), ("attack", 2))
        self.combat.update([archer], [target], 0.45)
        self.assertEqual(archer.sprite_frame(16, 16, 16), ("idle", 0))
        self.assertFalse(self.combat.projectiles)
        self.assertEqual(target.hp, 100)

    def test_lost_target_cancels_projectile_without_retargeting(self):
        for loss in ("defeated", "goal", "removed"):
            with self.subTest(loss=loss):
                combat = PlayerCombat()
                crossbowman = player("3-crossbowman")
                target = enemy(0, -1)
                replacement = enemy(0, -2)
                monsters = [target, replacement]
                release = hit_time(crossbowman)
                combat.update([crossbowman], monsters, 0)
                combat.update([crossbowman], monsters, release)
                self.assertEqual(len(combat.projectiles), 1)
                if loss == "defeated":
                    target.hp = 0
                elif loss == "goal":
                    target.reachedGoal = True
                else:
                    monsters.remove(target)
                combat.update([crossbowman], monsters, release + 0.20)
                self.assertEqual(replacement.hp, 100)
                self.assertFalse(combat.projectiles)
                self.assertFalse(combat.effects)

    def test_animation_reset_allows_a_new_strike_after_redeploy(self):
        guardian = player("1-guardian", attackSpeed=2)
        target = enemy(0, -1, hp=15)
        impact = hit_time(guardian)
        self.combat.update([guardian], [target], 0)
        self.combat.update([guardian], [target], impact)
        self.assertEqual(target.hp, 5)

        guardian.reset_animation(1.0)  # Reset from a withdraw and redeploy between updates.
        self.combat.update([guardian], [target], 1.0)
        self.combat.update([guardian], [target], 1.0 + impact - 0.01)
        self.assertEqual(target.hp, 5)
        self.combat.update([guardian], [target], 1.0 + impact)
        self.assertEqual(target.hp, 0)

    def test_projectile_can_land_after_the_shooter_withdraws(self):
        archer = player("2-archer")
        target = enemy(0, -1)
        release = hit_time(archer)
        self.combat.update([archer], [target], 0)
        self.combat.update([archer], [target], release)
        archer.deployed = False
        self.combat.update([archer], [target], release + 0.20)
        self.assertEqual(target.hp, 90)
        self.combat.clear()
        self.assertFalse(self.combat.projectiles)
        self.assertFalse(self.combat.effects)

    def test_aura_outlives_cast_flash_and_tracks_refresh_and_expiration(self):
        archer = player("2-archer", mp=100, pos=[2, -1])
        self.assertTrue(self.combat.use_character_skill(archer, 1, [archer], [], 0))
        aura = SkillAura("2-archer", (2, -1), ("haste",), ("haste",))
        self.assertEqual(self.combat.skill_auras([archer], 0), [aura])
        self.combat.update([archer], [], 1)
        self.assertFalse(self.combat.effects)
        self.assertEqual(self.combat.skill_auras([archer], 1), [aura])
        self.assertTrue(self.combat.use_character_skill(archer, 1, [archer], [], 2))
        self.assertEqual(self.combat.skill_auras([archer], 8), [aura])
        self.assertEqual(self.combat.skill_auras([archer], 10), [])

    def test_first_skill_highlight_expires_during_overlapping_second_skill(self):
        sword = player("0-swordsman", mp=100, champion_copies=3)
        self.assertTrue(self.combat.use_character_skill(sword, 1, [sword], [], 0))
        self.assertTrue(self.combat.use_character_skill(sword, 2, [sword], [], 1))
        (overlap,) = self.combat.skill_auras([sword], 5.9)
        self.assertEqual(overlap.kinds, ("power", "haste"))
        self.assertEqual(overlap.first_skill_kinds, ("power",))
        (second_only,) = self.combat.skill_auras([sword], 6)
        self.assertEqual(second_only.kinds, ("power", "haste"))
        self.assertFalse(second_only.first_skill_kinds)
        self.assertEqual(sword.skill_damage_bonus(6), 35)
        self.assertEqual(self.combat.skill_auras([sword], 9), [])

    def test_regeneration_aura_marks_recipient_and_is_removed_when_caster_leaves(self):
        herbalist = player("5-herbalist", mp=100, champion_copies=3)
        ally = player("0-swordsman", hp=20, maxHp=100, pos=[0, -1])
        roster = [herbalist, ally]
        self.assertTrue(self.combat.use_character_skill(herbalist, 1, roster, [], 0))
        self.assertEqual([(effect.kind, effect.pos) for effect in self.combat.effects],
                         [("heal", (0, -1)), ("cast", (0, 0))])
        self.assertEqual(self.combat.skill_auras(roster, 0), [])

        self.assertTrue(self.combat.use_character_skill(herbalist, 2, roster, [], 1))
        self.assertEqual(self.combat.skill_auras(roster, 1), [SkillAura("0-swordsman", (0, -1), ("regen",))])
        self.assertEqual(self.combat.skill_auras(roster, 9), [])
        self.combat.forget_character_skills(herbalist)
        self.assertEqual(self.combat.skill_auras(roster, 2), [])
        self.combat.update(roster, [], 2)
        self.assertEqual(ally.hp, 52)


if __name__ == "__main__":
    unittest.main()
