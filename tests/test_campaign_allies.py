import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import ALLY_BASE_STATS, DEPLOYMENT_COSTS, HEALER_PROFILES, campaign_player
from monster import Monster
from player_combat import PlayerCombat


class CampaignAlliesTests(unittest.TestCase):
    def test_catalog_keeps_roles_distinct_without_shared_mutable_fields(self):
        self.assertEqual(set(ALLY_BASE_STATS), set(DEPLOYMENT_COSTS))
        self.assertEqual(len(ALLY_BASE_STATS), 51)
        self.assertEqual({profile for profile in ALLY_BASE_STATS if campaign_player(profile).basicHeal},
                         HEALER_PROFILES - {"44-reed-flame"})
        guardian = campaign_player("1-guardian")
        swordsman = campaign_player("0-swordsman")
        archer = campaign_player("2-archer")
        crossbow = campaign_player("3-crossbowman")
        self.assertGreater(guardian.maxHp, swordsman.maxHp)
        self.assertGreater(guardian.canStop, swordsman.canStop)
        self.assertGreater(swordsman.damage, guardian.damage)
        self.assertGreater(archer.attackSpeed, crossbow.attackSpeed)
        self.assertGreater(crossbow.damage, archer.damage)
        self.assertLess(crossbow.attackSpeed, campaign_player("23-thunder-fist").attackSpeed)
        guardian.allowedTiles.clear()
        guardian.attackRange.clear()
        later_guardian = campaign_player("1-guardian")
        self.assertTrue(later_guardian.allowedTiles)
        self.assertTrue(later_guardian.attackRange)

    def test_heal_hits_on_the_basic_attack_frame_in_range_and_uses_direct_heal_relic(self):
        cleric = campaign_player("4-cleric")
        cleric.deployed = True
        ally = campaign_player("0-swordsman")
        ally.deployed = True
        ally.pos = [0, -1]
        ally.hp = 21
        outside = campaign_player("7-shadow-thief")
        outside.deployed = True
        outside.pos = [0, -3]
        outside.hp = 1
        cleric.apply_relics((2,))
        combat = PlayerCombat()
        roster = [cleric, ally, outside]
        impact_at = cleric.attack_hit_phase / cleric.attackSpeed
        combat.update(roster, [], 0)
        combat.update(roster, [], impact_at - .01)
        self.assertEqual(ally.hp, 21)
        combat.update(roster, [], impact_at)
        self.assertEqual(ally.hp, 21 + round(cleric.basicHeal * 1.2))
        self.assertEqual(outside.hp, 1)
        effect, = combat.effects
        self.assertEqual((effect.kind, effect.pos, effect.skill_slot), ("heal", (0, -1), None))

    def test_herbalist_keeps_projectile_damage_without_a_wounded_beneficiary(self):
        herbalist = campaign_player("5-herbalist")
        herbalist.deployed = True
        stone = campaign_player("15-stone-shell")
        stone.deployed = True
        stone.pos = [0, -1]
        stone.hp = 5
        stone.attackSpeed = 0
        enemy = Monster(pos=[0, -2], hp=100, attackSpeed=0, damage=0)
        combat = PlayerCombat()
        combat.update([herbalist, stone], [enemy], 0)
        launch_at = herbalist.attack_hit_phase / herbalist.attackSpeed
        combat.update([herbalist, stone], [enemy], launch_at)
        self.assertEqual(len(combat.projectiles), 1)
        combat.update([herbalist, stone], [enemy], launch_at + .5)
        self.assertEqual(enemy.hp, 100 - herbalist.damage)
        self.assertEqual(stone.hp, 5)
