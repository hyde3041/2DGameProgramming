import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import Player
from monster import BLOOM_SPROUT, SPLIT_BLOOM, SPLIT_CHILD_COUNT, Monster, split_defeated_monsters, update_monsters
from player_combat import PlayerCombat


def bloom(*, profile=SPLIT_BLOOM, hp=80):
    return Monster(profile=profile, hp=hp, attackSpeed=1, damage=3, moveSpeed=.7, lethal_attacks=False)


class MonsterSplitTests(unittest.TestCase):
    def test_children_start_at_the_exact_contact_and_continue_the_same_turns_and_teleport(self):
        parent = bloom()
        route = [(0, 0), (1, 0), (1, -2), (6, -2), (7, -2)]
        parent.assign_route(route[0], route[-1], route, 10, teleports={3})
        parent.update(12)
        self.assertEqual(parent.routeIndex, 2)
        self.assertAlmostEqual(parent.pos[1], -.4)
        parent.direction = "left"
        parent.hp = 0
        active = [parent]

        children = split_defeated_monsters(active, 12)

        self.assertEqual(len(children), SPLIT_CHILD_COUNT)
        self.assertEqual(active, [parent])
        self.assertEqual([child.split_side for child in children], [-1, 1])
        for child, speed in zip(children, (.90, 1.0), strict=True):
            self.assertEqual((child.profile, child.hp, child.maxHp), (BLOOM_SPROUT, 36, 36))
            self.assertEqual((child.pos, child.routeIndex, child.direction), (parent.pos, 2, "left"))
            self.assertFalse(child.lethal_attacks)
            self.assertIsNone(child.blockedBy)
            self.assertIsNot(child.pos, parent.pos)
            self.assertIsNot(child.route[2], parent.route[2])
            self.assertIsNot(child.teleports, parent.teleports)
            self.assertEqual(child.moveSpeed, speed)
            child.update(12)
            self.assertEqual(child.pos, parent.pos)
            child.update(13)
            self.assertAlmostEqual(child.pos[1], -.4 - speed)
            child.update(14)
            self.assertAlmostEqual(child.pos[0], 6 + 2 * speed - 1.6)
            self.assertEqual(child.pos[1], -2)
            child.update(15)
            self.assertTrue(child.reachedGoal)
            self.assertEqual(child.pos, [7, -2])
        self.assertIsNot(children[0].route[0], children[1].route[0])

    def test_escape_survivors_and_sprouts_never_spawn_more_children(self):
        escaped = bloom()
        escaped.assign_route((0, 0), (1, 0), [(0, 0), (1, 0)], 0)
        escaped.update(2)
        self.assertTrue(escaped.reachedGoal)
        escaped.hp = 0
        parent = bloom(hp=0)
        scout = bloom(profile="goblin-scout", hp=0)
        active = [escaped, bloom(), scout, parent, parent]

        children = split_defeated_monsters(active, 3)

        self.assertEqual(len(children), SPLIT_CHILD_COUNT)
        for child in children:
            child.hp = 0
        self.assertEqual(split_defeated_monsters([*active, *children], 4), [])

    def test_children_take_only_the_blocker_slots_available_in_the_following_update(self):
        for capacity in (1, 2):
            with self.subTest(capacity=capacity):
                blocker = Player(attackSpeed=1, damage=10, hp=80, cost=5, pos=[1, 0], deployed=True,
                                 canStop=capacity)
                parent = bloom()
                parent.assign_route((0, 0), (2, 0), [(0, 0), (1, 0), (2, 0)], 0)
                update_monsters([parent], [blocker], 1)
                self.assertIs(parent.blockedBy, blocker)
                parent.hp = 0

                children = split_defeated_monsters([parent], 1)

                self.assertIsNone(parent.blockedBy)
                self.assertTrue(all(child.blockedBy is None for child in children))
                update_monsters(children, [blocker], 1)
                self.assertEqual(sum(child.blockedBy is blocker for child in children), capacity)
                self.assertTrue(all(child.pos == parent.pos for child in children))

    def test_the_fatal_swing_does_not_apply_its_damage_again_to_the_sprouts(self):
        combat = PlayerCombat()
        swordsman = Player(profile="0-swordsman", attackSpeed=1, damage=50, hp=80, cost=5,
                           pos=[0, 0], direction="right", deployed=True)
        parent = bloom(hp=20)
        parent.assign_route((1, 0), (2, 0), [(1, 0), (2, 0)], 0)
        combat.update([swordsman], [parent], 0)
        strike_time = swordsman.attack_hit_phase

        combat.update([swordsman], [parent], strike_time)
        self.assertEqual(parent.hp, 0)
        children = split_defeated_monsters([parent], strike_time)
        combat.update([swordsman], children, strike_time)
        self.assertEqual([child.hp for child in children], [36, 36])

        combat.update([swordsman], children, strike_time + 1)
        self.assertEqual([child.hp for child in children], [0, 0])
        self.assertEqual(split_defeated_monsters(children, strike_time + 1), [])


if __name__ == "__main__":
    unittest.main()
