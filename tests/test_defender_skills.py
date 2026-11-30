import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import ATTACK_HIT_FRAMES, DEFENDER_BASE_STATS, DEPLOYMENT_COSTS, DEPLOYMENT_TILES, Player
from character_skills import character_skill
from monster import Monster, update_monsters
from player_combat import PlayerCombat
from user import User


DEFENDERS = (
    "11-field-medic", "12-bastion", "13-ember-bulwark", "14-gravity-warden",
    "15-stone-shell", "16-reprisal-guard", "17-rune-bastion",
)


def player(profile, **overrides):
    defaults = dict(attackSpeed=1, damage=10, hp=100, cost=DEPLOYMENT_COSTS[profile], deployed=True,
                    mp=100, champion_copies=3, allowedTiles=DEPLOYMENT_TILES[profile].copy())
    defaults.update(DEFENDER_BASE_STATS.get(profile, {}))
    defaults.update(overrides)
    return Player(profile=profile, **defaults)


def enemy(pos=(0, 0), *, damage=20, profile="goblin-scout"):
    return Monster(profile=profile, pos=list(pos), hp=100, damage=damage, attackSpeed=1)


def strike(enemy, target, now, allies=()):
    enemy._begin_attack(target, now - enemy.attack_hit_phase)
    enemy.update(now, allies=allies)


class DefenderSkillTests(unittest.TestCase):
    def setUp(self):
        self.combat = PlayerCombat()

    def cast(self, caster, allies=(), monsters=(), now=0.0, *, slot=2, ground_cells=None):
        return self.combat.use_character_skill(caster, slot, [caster, *allies], monsters, now,
                                               ground_cells=ground_cells)

    def test_defenders_gain_manual_second_skills_at_two_stars(self):
        self.assertEqual(DEFENDER_BASE_STATS["1-guardian"]["canStop"], 2)
        for profile in DEFENDERS:
            with self.subTest(profile=profile):
                unit = player(profile, champion_copies=1)
                self.assertEqual((unit.allowedTiles, ATTACK_HIT_FRAMES[profile]), ([1], 7))
                self.assertGreaterEqual(unit.canStop, 2)
                self.assertTrue(unit.is_skill_unlocked(1))
                self.assertFalse(unit.is_skill_unlocked(2))
                self.assertFalse(self.cast(unit))
                self.assertEqual(unit.mp, 100)
                self.assertTrue(self.cast(unit, slot=1))
                self.assertEqual(unit.mitigate_damage(20, 2), 14)
                self.assertEqual(unit.mitigate_damage(20, 6), 20)
                unit.champion_copies = 3
                self.assertTrue(unit.is_skill_unlocked(2))

    def test_field_aid_heals_self_and_nearby_eligible_allies_and_costs_mp_only_if_needed(self):
        medic = player("11-field-medic", hp=70, maxHp=125)
        neighbor = player("0-swordsman", hp=90, maxHp=100, pos=[1, -1])
        distant = player("4-cleric", hp=40, maxHp=100, pos=[2, 0])
        stone = player("15-stone-shell", hp=60, maxHp=158, pos=[-1, 0])
        self.assertTrue(self.cast(medic, [neighbor, distant, stone]))
        self.assertEqual((medic.hp, neighbor.hp, distant.hp, stone.hp, medic.mp), (95, 100, 40, 60, 78))
        self.assertEqual([effect.pos for effect in self.combat.effects if effect.kind == "field-aid"],
                         [(0, 0), (1, -1)])
        medic.hp = medic.maxHp
        self.assertFalse(self.cast(medic, [neighbor, distant, stone], now=1))
        self.assertEqual(medic.mp, 78)

    def test_bastion_gain_suspend_attack_and_return_to_base_on_expiry(self):
        bastion = player("12-bastion", hp=95, maxHp=145)
        target = enemy()
        self.combat.update([bastion], [target], 0)
        self.assertTrue(self.cast(bastion, monsters=[target], now=0.25))
        self.assertEqual((bastion.hp, bastion.maxHp, bastion.canStop, bastion.mp), (145, 195, 4, 72))
        self.assertFalse(self.cast(bastion, monsters=[target], now=0.5))
        self.assertEqual(bastion.mp, 72)
        self.combat.update([bastion], [target], 7.9)
        self.assertEqual((bastion.state, target.hp), ("idle", 100))
        self.combat.update([bastion], [target], 8.25)
        self.assertEqual((bastion.hp, bastion.maxHp, bastion.canStop), (95, 145, 2))
        self.assertEqual(self.combat.skill_auras([bastion], 8.25), [])
        self.combat.update([bastion], [target], 8.25 + bastion.attack_hit_phase / bastion.attackSpeed)
        self.assertEqual((bastion.state, target.hp), ("attack", 100 - bastion.damage))

    def test_bastion_temporary_extra_blocks_and_retreat_cleanup(self):
        bastion = player("12-bastion")
        base_hp = bastion.maxHp
        user = User()
        user.character = [bastion]
        user.begin_battle(3, 0)
        self.assertTrue(user.deploy_character(bastion, [0, 0], 0))
        bastion.mp = 100
        self.assertTrue(self.cast(bastion))
        monsters = [enemy() for _ in range(4)]
        for monster in monsters:
            monster.assign_route((0, 0), (1, 0), [(0, 0), (1, 0)], now=0)
        update_monsters(monsters, [bastion], 0)
        self.assertTrue(all(monster.blockedBy is bastion for monster in monsters))
        self.assertTrue(user.withdraw_character(bastion, 0.1))
        update_monsters(monsters, [bastion], 0.1)
        self.assertTrue(all(monster.blockedBy is None for monster in monsters))
        self.assertEqual((bastion.hp, bastion.maxHp, bastion.canStop), (base_hp, base_hp, 2))

    def test_ember_burst_pays_health_only_for_living_nearby_targets(self):
        ember = player("13-ember-bulwark", hp=21)
        near, diagonal, out = enemy(), enemy((1, -1)), enemy((2, 0))
        self.assertFalse(self.cast(ember, monsters=[out]))
        self.assertEqual((ember.hp, ember.mp), (21, 100))
        self.assertTrue(self.cast(ember, monsters=[near, diagonal, near, out]))
        self.assertEqual((ember.hp, ember.mp, near.hp, diagonal.hp, out.hp), (1, 74, 60, 60, 100))
        self.assertFalse(self.cast(ember, monsters=[near], now=1))
        self.assertEqual((ember.hp, ember.mp, near.hp), (1, 74, 60))

    def test_gravity_releases_block_and_pulls_along_the_same_ground_route(self):
        warden = player("14-gravity-warden", pos=[1, 0])
        blocker = player("1-guardian", pos=[3, 0])
        route = [(i, 0) for i in range(6)]
        walking = enemy()
        walking.assign_route(route[0], route[-1], route, now=0)
        walking.pos, walking.routeIndex, walking.blockedBy = [3.4, 0], 4, blocker
        elevated = enemy((1, -1))
        elevated.assign_route((1, -1), (3, -1), [(1, -1), (2, -1), (3, -1)], now=0)
        elevated.pos, elevated.routeIndex = [2, -1], 2
        self.assertTrue(self.cast(warden, [blocker], [walking, elevated], now=1, ground_cells=set(route)))
        self.assertAlmostEqual(walking.pos[0], 1.9)
        self.assertEqual((walking.pos[1], walking.routeIndex, walking.blockedBy), (0, 2, None))
        self.assertEqual((walking.route, walking.goalPos, walking.reachedGoal), ([list(p) for p in route], [5, 0], False))
        self.assertEqual((elevated.pos, warden.mp), ([2, -1], 70))
        walking.update(2)
        self.assertAlmostEqual(walking.pos[0], 2.5)

    def test_gravity_rejects_teleport_shortcuts_and_no_pull_leaves_mp(self):
        warden = player("14-gravity-warden", pos=[3, 0])
        rival = enemy()
        route = [(0, 0), (1, 0), (5, 0), (6, 0)]
        rival.assign_route(route[0], route[-1], route, now=0, teleports=(2,))
        rival.pos, rival.routeIndex = [1, 0], 2
        self.assertFalse(self.cast(warden, monsters=[rival], ground_cells=set(route)))
        self.assertEqual((rival.pos, rival.routeIndex, warden.mp), ([1, 0], 2, 100))

    def test_stone_shell_rejects_external_recovery_and_heals_when_heavy_hit_breaks_it(self):
        stone = player("15-stone-shell", hp=60, maxHp=158)
        healer = player("4-cleric")
        herbalist = player("5-herbalist")
        self.assertFalse(self.cast(healer, [stone], slot=1))
        self.assertFalse(self.cast(herbalist, [stone]))
        support = [healer, herbalist, *[player(p) for p in ("1-guardian", "6-frost-mage", "7-shadow-thief")]]
        self.combat.update([stone, *support], [], 0)
        self.combat.update([stone, *support], [], 1)
        self.assertFalse(self.combat.use_synergy_skill("support", [stone, *support], [], 1))
        self.assertEqual(stone.hp, 60)

        self.assertTrue(self.cast(stone, now=1.1))
        strike(enemy(damage=10), stone, 2)
        self.assertEqual(stone.hp, 50)
        self.assertEqual(stone.defender_aura(2)[0], "stone-shell")
        boss = enemy(damage=1, profile="ancient-guardian")
        strike(boss, stone, 3)
        self.combat.update([stone], [boss], 3)
        self.assertEqual((stone.hp, stone.defender_aura(3), self.combat.effects[-1].kind), (80, None, "stone-break"))
        strike(boss, stone, 4)
        self.assertEqual(stone.hp, 79)
        self.assertTrue(self.cast(stone, now=4.5))
        strike(enemy(damage=12), stone, 5)
        self.assertEqual((stone.hp, stone.defender_aura(5)), (109, None))

    def test_reprisal_counts_connected_strikes_and_only_hits_fourth_attacker_once(self):
        guard = player("16-reprisal-guard", attackSpeed=0)
        starting_hp = guard.hp
        first, fourth = enemy(damage=1), enemy(damage=1)
        self.assertTrue(self.cast(guard, slot=1))
        self.assertTrue(self.cast(guard))
        for number in range(1, 4):
            strike(first, guard, number)
            self.combat.update([guard], [first, fourth], number)
            aura, = self.combat.skill_auras([guard], number)
            self.assertEqual((aura.stacks, first.hp, fourth.hp), (number, 100, 100))
        strike(fourth, guard, 4)
        self.combat.update([guard], [first, fourth], 4)
        self.combat.update([guard], [first, fourth], 4)
        self.assertEqual((first.hp, fourth.hp, guard.hp), (100, 25, starting_hp))
        self.assertTrue(all("thunder-reprisal" not in aura.kinds for aura in self.combat.skill_auras([guard], 4)))

    def test_rune_ward_aura_follows_source_and_mitigates_real_incoming_hits_only_inside(self):
        warder = player("17-rune-bastion")
        close = player("4-cleric", pos=[2, -1])
        far = player("0-swordsman", pos=[3, 0])
        self.assertTrue(self.cast(warder))
        aura, = self.combat.skill_auras([warder, close, far], 1)
        self.assertEqual((aura.pos, aura.radius, aura.kinds), ((0, 0), 2.5, ("rune-ward",)))
        strike(enemy(close.pos), close, 1, [warder, close, far])
        strike(enemy(far.pos), far, 1, [warder, close, far])
        self.assertEqual((close.hp, far.hp), (87, 80))
        warder.pos = [3, 0]
        self.assertEqual(self.combat.skill_auras([warder], 2)[0].pos, (3, 0))
        strike(enemy(far.pos), far, 2, [warder, far])
        self.assertEqual(far.hp, 67)
        warder.deployed = False
        strike(enemy(far.pos), far, 3, [warder, far])
        self.assertEqual(far.hp, 47)
        self.assertEqual(self.combat.skill_auras([warder], 3), [])


if __name__ == "__main__":
    unittest.main()
