import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

from character import PURE_MEDICS, campaign_player
from character_skills import MEDIC_SIGNATURES, character_skill
from castle_boss_patterns import _strike as castle_strike
from map import AIRBORNE_STATS, CASTLE_EYE, CAVE_WISP, FOREST_FIREFLY
from monster import Monster
from player_combat import PlayerCombat


def deployed(profile, pos=(0, 0), hp=None):
    unit = campaign_player(profile)
    unit.pos = list(pos)
    unit.deployed = True
    unit.champion_copies = 2
    unit.mp = 100
    if hp is not None:
        unit.hp = hp
    return unit


def enemy(pos=(0, -1), hp=100, **options):
    return Monster(hp=hp, attackSpeed=1, damage=20, pos=list(pos), **options)


class MedicCombatTests(unittest.TestCase):
    def setUp(self):
        self.combat = PlayerCombat()

    def cast(self, caster, allies=(), monsters=(), now=0):
        return self.combat.use_character_skill(caster, 2, (caster, *allies), monsters, now)

    def test_unlock_haste_and_mp_cost_for_all_new_medics(self):
        for profile in MEDIC_SIGNATURES:
            with self.subTest(profile=profile):
                caster = deployed(profile)
                caster.champion_copies = 1
                self.assertFalse(self.cast(caster))
                self.assertTrue(self.combat.use_character_skill(caster, 1, [caster], [], 0))
                self.assertEqual(caster.mp, 100 - character_skill(profile, 1).mp_cost)
                self.assertIn("haste", caster.skill_buff_kinds(5, first_skill_only=True))
                self.assertNotIn("haste", caster.skill_buff_kinds(6))

    def test_pure_medics_idle_near_enemy_and_heal_correct_number_at_basic_impact(self):
        for profile in PURE_MEDICS:
            with self.subTest(profile=profile):
                self.combat.clear()
                caster = deployed(profile)
                mob = enemy()
                self.combat.update([caster], [mob], 0)
                self.assertEqual(caster.state, "idle")
                patients = [deployed("0-swordsman", (x, -1), 5) for x in (-1, 0, 1)]
                for patient in patients:
                    patient.attackSpeed = 0
                self.combat.update([caster, *patients], [mob], 1)
                self.combat.update([caster, *patients], [mob], 1 + caster.attack_hit_phase / caster.attackSpeed)
                count = 3 if profile in {"38-perfumer", "39-ptilopsis", "43-nightingale"} else 1
                self.assertEqual(sum(p.hp > 5 for p in patients), count)
                self.assertEqual((mob.hp, self.combat.projectiles), (100, []))

    def test_perfumer_global_regen_and_local_treatment_respect_healing_restrictions(self):
        caster = deployed("38-perfumer")
        near = deployed("0-swordsman", (1, -1), 10)
        far = deployed("0-swordsman", (7, 0), 10)
        shell = deployed("15-stone-shell", (-1, 0), 10)
        down = deployed("0-swordsman", (0, 0), 0)
        allies = [caster, near, far, shell, down]
        self.assertTrue(self.cast(caster, allies[1:]))
        self.combat.update(allies, [], .24)
        self.assertEqual([a.hp for a in allies[1:]], [10, 10, 10, 0])
        self.combat.update(allies, [], .25)
        self.assertEqual([a.hp for a in allies[1:]], [25, 13, 10, 0])
        self.combat.update(allies, [], 5.25)
        self.assertEqual(far.hp, 28)
        self.assertIn(tuple(far.pos), [e.pos for e in self.combat.effects if e.kind == "medic-heal"])

    def test_ptilopsis_eight_fast_pulses_and_scout_lens_stack_then_expire(self):
        caster = deployed("39-ptilopsis")
        caster.direction = "right"
        caster.apply_relics([4])
        base = caster.attack_cells()
        x = max(x for x, y in base) + 1
        patient = deployed("0-swordsman", (x, 0), 1)
        patient.maxHp = 300
        self.assertTrue(self.cast(caster, [patient]))
        self.assertIn((x, 0), caster.attack_cells())
        self.assertNotIn((x, 0), base)
        self.combat.update([caster, patient], [], 4.46)
        self.assertEqual(patient.hp, 1 + 8 * 14)
        self.combat.update([caster, patient], [], 4.8)
        self.assertEqual(caster.attack_cells(), base)

    def test_plasma_selects_one_attacker_drains_safely_and_ends_on_withdrawal(self):
        caster = deployed("40-warfarin", hp=1)
        weak = deployed("2-archer", (-1, -1))
        strong = deployed("0-swordsman", (1, -1), 1)
        strong.damage, weak.damage = 50, 5
        self.assertFalse(self.cast(caster))
        self.assertEqual(caster.mp, 100)
        self.assertTrue(self.cast(caster, [weak, strong]))
        self.assertEqual((weak.skill_damage_bonus(0), strong.skill_damage_bonus(0)), (0, 60))
        self.combat.update([caster, weak, strong], [], 1)
        self.assertEqual((caster.hp, strong.hp), (1, 1))
        self.combat.forget_character_skills(caster)
        self.assertEqual(strong.skill_damage_bonus(1), 0)
        self.assertTrue(self.cast(caster, [weak, strong], now=2))
        strong.deployed = False
        self.combat.update([caster, strong, weak], [], 3)
        self.assertEqual(strong.skill_damage_bonus(3), 0)

    def test_physical_and_arts_wards_apply_to_matching_real_hits_only(self):
        for profile, physical, arts in (("41-shining", 12, 20), ("43-nightingale", 20, 10)):
            with self.subTest(profile=profile):
                caster = deployed(profile)
                ally = deployed("0-swordsman", (1, -1))
                self.assertTrue(self.cast(caster, [ally]))
                hit = enemy()
                hit.hit_player(ally, [caster, ally], .1)
                self.assertEqual(ally.hp, ally.maxHp - physical)
                hit.damage_type = "arts"
                hit.hit_player(ally, [caster, ally], .2)
                self.assertEqual(ally.hp, ally.maxHp - physical - arts)
                ally.pos = [8, 7]
                hit.hit_player(ally, [caster, ally], 1)
                self.assertEqual(ally.hp, ally.maxHp - physical - arts - 20)
                self.combat.clear()
                self.assertIsNone(caster._medic_ward)

    def test_sanctuary_reduces_hostile_projectiles_and_castle_hazards(self):
        caster = deployed("43-nightingale")
        patient = deployed("0-swordsman", (1, -1))
        self.assertTrue(self.cast(caster, [patient]))
        for profile in (CAVE_WISP, FOREST_FIREFLY, CASTLE_EYE):
            self.assertEqual(AIRBORNE_STATS[profile]["damage_type"], "arts")
        wisp = enemy((2, -1), projectile_speed=4, damage_type=AIRBORNE_STATS[CAVE_WISP]["damage_type"])
        self.combat.launch_hostile(wisp, patient, 0)
        self.combat._advance_hostile_projectiles([caster, patient], .3, .3)
        self.assertEqual(patient.hp, patient.maxHp - 10)
        castle_strike(wisp, patient, [patient, caster], 2, .4, .4)
        self.assertEqual(patient.hp, patient.maxHp - 30)

    def test_plasma_damage_is_applied_to_an_actual_allied_attack_then_wears_off(self):
        caster, ally = deployed("40-warfarin"), deployed("0-swordsman", (0, -1))
        ally.damage = 10
        mob = enemy((0, -2), hp=500)
        self.assertTrue(self.cast(caster, [ally]))
        self.combat.update([caster, ally], [mob], 0)
        self.combat.update([caster, ally], [mob], ally.attack_hit_phase / ally.attackSpeed)
        self.assertEqual(mob.hp, 484)
        self.assertEqual(ally.skill_damage_bonus(6), 0)

    def test_reed_burn_and_blast_timing_and_chain_after_an_ally_kill(self):
        caster = deployed("44-reed-flame")
        marked, neighbor, next_mob = enemy((0, -1)), enemy((1, -1), 8), enemy((2, -1), 75)
        self.cast(caster, monsters=[marked])
        self.combat.update([caster], [marked], .25)
        self.assertEqual(marked.hp, 87)
        self.combat.update([caster], [marked], 1.25)
        self.assertTrue(any(e.kind == "life-burn" and e.source_pos is None for e in self.combat.effects))
        marked.hp = 0
        self.combat.update([caster], [marked, neighbor, next_mob], 1.3)
        self.assertEqual(neighbor.hp, 0)
        self.assertEqual(next_mob.hp, 55)
        self.assertEqual(len([a for a in self.combat.impact_areas if a.radius]), 2)
        self.combat.update([caster], [marked, neighbor, next_mob], 1.31)
        self.assertEqual(next_mob.hp, 55)

    def test_lumen_prioritizes_slowed_full_health_ally_and_resists_spore_refresh(self):
        caster = deployed("42-lumen")
        sick = deployed("0-swordsman", (0, -1))
        wounded = deployed("2-archer", (1, -1), 1)
        self.assertTrue(sick.apply_attack_slow(0, 6, .7))
        self.assertTrue(self.cast(caster, [sick, wounded]))
        self.combat.update([caster, sick, wounded], [], .25)
        self.assertFalse(sick.has_attack_slow(.25))
        self.assertFalse(sick.apply_attack_slow(.26, 6, .7))
        self.assertEqual(wounded.hp, 1)
        self.combat.update([caster, sick, wounded], [], 1.25)
        self.assertEqual(wounded.hp, 26)
        self.assertTrue(sick.apply_attack_slow(1.5, 6, .7))

    def test_reed_basic_heals_only_hp_damage_at_projectile_impact(self):
        caster = deployed("44-reed-flame")
        patient = deployed("0-swordsman", (1, -1), 1)
        patient.attackSpeed = 0
        target = enemy(airborne=True, hit_armor=1)
        group = [caster, patient]
        self.combat.update(group, [target], 0)
        impact = caster.attack_hit_phase / caster.attackSpeed
        self.combat.update(group, [target], impact)
        self.assertEqual(len(self.combat.projectiles), 1)
        self.assertEqual(patient.hp, 1)
        self.combat.update(group, [target], impact + .3)
        self.assertEqual((target.hp, target.hit_armor, patient.hp), (100, 0, 1))
        self.combat.update(group, [target], impact + 1 / caster.attackSpeed)
        self.combat.update(group, [target], impact + 1 / caster.attackSpeed + .3)
        self.assertEqual(patient.hp - 1, (100 - target.hp) // 2)
        self.assertGreater(patient.hp, 1)

    def test_reed_marks_spread_from_actual_deaths_and_stop_after_retreat(self):
        caster = deployed("44-reed-flame")
        ally = deployed("0-swordsman", (0, -1), 1)
        ally.attackSpeed = 0
        a, b, c = (enemy((0, y), hp) for y, hp in ((-1, 80), (-2, 10), (-3, 100)))
        allies, mobs = [caster, ally], [a, b, c]
        self.assertTrue(self.cast(caster, [ally], mobs))
        self.combat.update(allies, mobs, .25)
        self.assertEqual(b.hp, 0)
        self.assertGreater(ally.hp, 1)
        self.assertLess(c.hp, 100)
        self.assertTrue(any(e.kind == "life-burst" and e.source_monster is b for e in self.combat.effects))
        first = c.hp
        self.combat.update(allies, mobs, 1.25)
        self.assertLess(c.hp, first)
        self.combat.forget_character_skills(caster)
        caster.deployed = False
        a.hp = 0
        first = c.hp
        self.combat.update(allies, mobs, 2.25)
        self.assertEqual(c.hp, first)

    def test_blast_refreshing_a_burning_neighbor_does_not_replay_its_due_tick(self):
        caster = deployed("44-reed-flame")
        dying, neighbor = enemy((0, -1), hp=14), enemy((1, -1), hp=250)
        mobs = [dying, neighbor]
        self.assertTrue(self.cast(caster, monsters=mobs))
        self.combat.update([caster], mobs, .25)
        self.combat.update([caster], mobs, 1.25)
        self.assertEqual(dying.hp, 0)
        after_tick = neighbor.hp
        self.combat.update([caster], mobs, 1.26)
        self.assertEqual(neighbor.hp, after_tick)
