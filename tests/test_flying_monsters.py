import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import ANTI_AIR_PROFILES, DEPLOYMENT_COSTS, Player
from monster import Monster, update_monsters
from player_combat import PlayerCombat
from synergy import SYNERGIES


def champion(profile, **attributes):
    defaults = dict(attackSpeed=1, damage=20, hp=100, cost=5, deployed=True, mp=100, champion_copies=3)
    return Player(profile=profile, **(defaults | attributes))


def monster(pos, *, airborne=False, **attributes):
    defaults = dict(attackSpeed=0, damage=4, hp=100, moveSpeed=1.0)
    return Monster(pos=list(pos), airborne=airborne, **(defaults | attributes))


class FlyingMonstersTests(unittest.TestCase):
    def test_flight_follows_the_turn_through_a_ground_blocker(self):
        route = [(0, 0), (1, 0), (1, -1), (2, -1)]
        flying, walking = monster(route[0], airborne=True), monster(route[0])
        for enemy in (flying, walking):
            enemy.assign_route(route[0], route[-1], route, 0)
        flying.blockedBy = blocker = champion("1-guardian", pos=[1, 0], canStop=1)

        update_monsters([flying, walking], [blocker], .75)
        self.assertIsNone(flying.blockedBy)
        self.assertIs(walking.blockedBy, blocker)
        self.assertEqual(flying.pos, [.75, 0])
        update_monsters([flying, walking], [blocker], 1.5)
        self.assertEqual(flying.pos, [1, -.5])
        self.assertEqual(flying.routeIndex, 2)
        update_monsters([flying, walking], [blocker], 3)
        self.assertEqual(flying.pos, [2, -1])
        self.assertTrue(flying.reachedGoal)
        self.assertIs(walking.blockedBy, blocker)

    def test_flight_uses_the_same_route_portal_without_being_blocked_at_the_exit(self):
        route = [(0, 0), (1, 0), (3, -2), (4, -2)]
        flying = monster(route[0], airborne=True)
        flying.assign_route(route[0], route[-1], route, 0, teleports={2})
        blocker = champion("1-guardian", pos=[3, -2])

        flying.update(1, blockers=[blocker])
        self.assertEqual(flying.pos, [3, -2])
        self.assertEqual(flying.routeIndex, 3)
        self.assertIsNone(flying.blockedBy)
        flying.update(2)
        self.assertTrue(flying.reachedGoal)

    def test_flying_monster_can_use_an_unblocked_attack_with_normal_hit_timing(self):
        flying = monster((0, 0), airborne=True, attackSpeed=1)
        defender = champion("1-guardian", pos=[1, 0])
        flying.assign_route((0, 0), (1, 0), [(0, 0), (1, 0)], 0)

        update_monsters([flying], [defender], 0)
        self.assertEqual(flying.state, "attack")
        self.assertIsNone(flying.blockedBy)
        update_monsters([flying], [defender], .49)
        self.assertEqual(defender.hp, 100)
        update_monsters([flying], [defender], .5)
        self.assertEqual(defender.hp, 96)

    def test_only_ranged_damage_and_magic_profiles_can_target_flight(self):
        flying, walking = monster((0, -1), airborne=True), monster((0, -1))
        old_fixture = SimpleNamespace(race="monster", pos=[0, -1])
        for profile in DEPLOYMENT_COSTS:
            with self.subTest(profile=profile):
                unit = champion(profile)
                targets = unit.targets_in_range([walking, flying, old_fixture])
                expected = [walking, flying, old_fixture] if profile in ANTI_AIR_PROFILES else [walking, old_fixture]
                self.assertEqual(targets, expected)

    def test_ground_swings_ignore_air_in_the_same_tile(self):
        combat = PlayerCombat()
        fighter = champion("0-swordsman")
        flying, walking = monster((0, -1), airborne=True), monster((0, -1))
        combat.update([fighter], [flying, walking], 0)
        combat.update([fighter], [flying, walking], fighter.attack_hit_phase)
        self.assertEqual((flying.hp, walking.hp), (100, 80))
        impact, = combat.effects
        self.assertIs(impact.target, walking)

    def test_air_projectiles_and_stuns_keep_their_normal_rules(self):
        combat = PlayerCombat()
        archer = champion("2-archer")
        mage = champion("6-frost-mage")
        flying = monster((0, -1), airborne=True)
        outside = monster((0, -4), airborne=True)
        targets = [flying, outside]

        combat.update([archer], targets, 0)
        launch = archer.attack_hit_phase
        combat.update([archer], targets, launch)
        projectile, = combat.projectiles
        self.assertIs(projectile.target, flying)
        combat.update([archer], targets, launch + .1)
        self.assertEqual(flying.hp, 100)
        combat.update([archer], targets, launch + .12)
        self.assertEqual((flying.hp, outside.hp), (80, 100))
        self.assertTrue(combat.use_character_skill(mage, 2, [mage], targets, 1))
        self.assertTrue(flying.is_stunned(2))
        self.assertFalse(outside.is_stunned(2))

    def test_ground_pulls_and_area_damage_ignore_air(self):
        combat = PlayerCombat()
        warden = champion("14-gravity-warden", pos=[1, 0])
        ember = champion("13-ember-bulwark", pos=[1, 0])
        flying, walking = monster((0, 0), airborne=True), monster((0, 0))
        for enemy in (flying, walking):
            enemy.assign_route((0, 0), (3, 0), [(0, 0), (1, 0), (2, 0), (3, 0)], 0)
        ground = {(0, 0), (1, 0), (2, 0), (3, 0)}
        self.assertFalse(combat.use_character_skill(warden, 2, [warden], [flying], 0, ground_cells=ground))
        self.assertFalse(flying.pull_toward(warden.pos, 0, distance=1, ground_cells=ground))
        self.assertTrue(combat.use_character_skill(warden, 2, [warden], [flying, walking], 0, ground_cells=ground))
        self.assertEqual((flying.pos, walking.pos), ([0, 0], [1, 0]))
        self.assertFalse(combat.use_character_skill(ember, 2, [ember], [flying], 0))
        self.assertTrue(combat.use_character_skill(ember, 2, [ember], [flying, walking], 0))
        self.assertEqual((flying.hp, walking.hp), (100, 60))

    def test_guard_splash_excludes_air_even_next_to_the_primary(self):
        combat = PlayerCombat()
        guard = champion("23-thunder-fist")
        flying = monster((0, -1), airborne=True)
        primary, neighbor = monster((0, -1)), monster((.5, -1))
        self.assertFalse(combat.use_character_skill(guard, 2, [guard], [flying], 0))
        self.assertTrue(combat.use_character_skill(guard, 2, [guard], [flying, primary, neighbor], 0))
        self.assertEqual(flying.hp, 100)
        self.assertLess(primary.hp, 100)
        self.assertLess(neighbor.hp, 100)
        self.assertEqual({id(effect.target) for effect in combat.effects if effect.damage},
                         {id(primary), id(neighbor)})

    def test_air_harassment_preserves_ground_counter_charges(self):
        combat = PlayerCombat()
        guard = champion("16-reprisal-guard", attackSpeed=0)
        flying, walking = monster((0, -1), airborne=True), monster((0, -1))
        self.assertTrue(combat.use_character_skill(guard, 2, [guard], [flying, walking], 0))
        for time in (1, 2, 3, 4):
            guard.receive_attack(1, time, attacker=flying)
            combat.update([guard], [flying, walking], time)
        self.assertEqual(guard.defender_aura(4)[2], 0)
        self.assertEqual(flying.hp, 100)

        for time in (5, 6, 7, 8):
            guard.receive_attack(1, time, attacker=walking)
            combat.update([guard], [flying, walking], time)
        self.assertEqual((flying.hp, walking.hp), (100, 25))

    def test_targeted_synergy_requires_eligible_members_and_tactics_can_hit_air(self):
        combat = PlayerCombat()
        ground_party = [champion(profile) for profile in
                        ("0-swordsman", "1-guardian", "7-shadow-thief", "9-whitehair", "18-sun-hammer")]
        tactics_party = [champion(profile) for profile in sorted(SYNERGIES["tactics"].profiles)]
        flying = monster((0, -1), airborne=True)
        self.assertFalse(combat.use_synergy_skill("attack", ground_party, [flying], 0))
        self.assertEqual(flying.hp, 100)
        self.assertTrue(combat.use_synergy_skill("tactics", tactics_party, [flying], 0))
        self.assertEqual(flying.hp, 80)


if __name__ == "__main__":
    unittest.main()
