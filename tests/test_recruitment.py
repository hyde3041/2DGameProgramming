import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "game/code"))

from character import ANTI_AIR_PROFILES, DEPLOYMENT_COSTS, HEALER_PROFILES, MAGE_PROFILES, SPECIAL_PROFILES, campaign_player
from recruitment import recruitment_price, roll_recruitment
from recruitment_ui import recruitment_action_at, recruitment_candidate_rect
from user import User, champion_tier


class RecruitmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        metadata = json.loads((ROOT / "metadata/character/skills.json").read_text(encoding="utf-8"))
        cls.definitions = {member["id"]: member for member in metadata["characters"]}

    def test_ticket_uses_a_real_class_and_prioritizes_anti_air_when_missing(self):
        user = User()
        user.character.append(campaign_player("1-guardian"))
        catalog = tuple(campaign_player(profile) for profile in DEPLOYMENT_COSTS)
        with patch("recruitment.choice", side_effect=lambda roles: roles[0]) as choose:
            ticket = roll_recruitment(user, catalog, self.definitions)

        eligible_roles, = choose.call_args.args
        self.assertEqual(set(eligible_roles), {"원거리", "마법사", "특수", "힐러"})
        self.assertTrue(any(member.profile in ANTI_AIR_PROFILES for member in ticket.candidates))
        self.assertTrue(all(self.definitions[member.profile.split("-", 1)[1]]["class"] == ticket.role
                            for member in ticket.candidates))
        prices = [recruitment_price(member, owned=user.owns_champion(member)) for member in ticket.candidates]
        self.assertEqual(prices, sorted(prices))

    def test_only_a_successful_choice_consumes_the_ticket(self):
        user = User(money=99)
        free = campaign_player("0-swordsman")
        elite = campaign_player("9-whitehair")
        ticket = roll_recruitment(user, (elite, free), self.definitions)
        self.assertEqual(ticket.candidates, (free, elite))
        self.assertEqual((recruitment_price(free), recruitment_price(elite)), (0, 3))

        self.assertIsNone(ticket.recruit(user, True))
        self.assertIsNone(ticket.recruit(user, 1))
        self.assertIsNone(ticket.recruited)
        self.assertEqual((user.money, user.hope, user.character), (99, 2, []))
        user.hope = 3
        self.assertIs(ticket.recruit(user, 1), elite)
        self.assertIs(ticket.recruited, elite)
        self.assertIsNone(ticket.recruit(user, 0))
        self.assertEqual((user.money, user.hope, user.character), (99, 0, [elite]))

    def test_new_casters_recruit_and_awaken_through_caster_vouchers(self):
        for profile in ("24-ripple-mage", "25-dream-mage"):
            with self.subTest(profile=profile):
                user = User(scene=0, hp=3)
                caster = campaign_player(profile)
                starters = tuple(campaign_player(starter) for starter in (
                    "0-swordsman", "1-guardian", "2-archer",
                ))
                self.assertTrue(user.begin_starter_selection((*starters, caster)))
                self.assertEqual(user.starter_candidates, starters)
                self.assertFalse(user.toggle_starter(caster))
                for starter in starters:
                    self.assertTrue(user.toggle_starter(starter))
                self.assertTrue(user.confirm_starters())

                ticket = roll_recruitment(user, (caster,), self.definitions)
                self.assertEqual(ticket.role, "마법사")
                self.assertIn(profile, ANTI_AIR_PROFILES)
                self.assertEqual(recruitment_price(caster), 2)
                self.assertIs(ticket.recruit(user, 0), caster)
                self.assertEqual(user.hope, 0)
                self.assertFalse(caster.is_skill_unlocked(2))

                user.begin_battle(1, 0.0)
                self.assertTrue(user.finish_battle(cleared=True))
                second_ticket = roll_recruitment(user, (caster,), self.definitions)
                self.assertIs(second_ticket.recruit(user, 0), caster)
                self.assertEqual(user.hope, 1)
                self.assertTrue(caster.is_skill_unlocked(2))

    def test_owned_candidate_upgrades_in_place_and_keeps_star_relic(self):
        user = User()
        user.item.append(16)
        owned = campaign_player("9-whitehair")
        user.character.append(owned)
        another_instance = campaign_player(owned.profile)
        ticket = roll_recruitment(user, (another_instance,), self.definitions)

        self.assertEqual(recruitment_price(owned), 3)
        self.assertEqual(recruitment_price(owned, owned=True), 2)
        self.assertFalse(owned.is_skill_unlocked(2))
        self.assertIs(ticket.recruit(user, 0), owned)
        self.assertEqual(user.character, [owned])
        self.assertEqual((user.money, user.hope, owned.champion_copies), (0, 0, 2))
        self.assertEqual(owned.star_level, 2)
        self.assertTrue(owned.is_skill_unlocked(2))
        self.assertIsNone(roll_recruitment(user, (another_instance,), self.definitions))
        user.begin_battle(1, 0.0)
        self.assertEqual(owned.relic_damage_bonus(skill_damage=False, boss=False), 20)

    def test_specialist_mages_have_the_authored_costs_and_fit_the_ticket(self):
        catalog = [campaign_player(profile) for profile in DEPLOYMENT_COSTS if profile in MAGE_PROFILES]
        expected = {"10-arcane-mage": 1, "26-oracle-mage": 2, "24-ripple-mage": 3,
                    "25-dream-mage": 3, "27-cinder-mage": 4, "28-tempest-mage": 4,
                    "29-beacon-mage": 5, "30-elegy-mage": 5}
        user = User()
        ticket = roll_recruitment(user, catalog, self.definitions)
        self.assertEqual(ticket.role, "마법사")
        self.assertEqual({caster.profile: champion_tier(caster) for caster in ticket.candidates}, expected)

        for index, caster in enumerate(ticket.candidates):
            with self.subTest(profile=caster.profile):
                tier = expected[caster.profile]
                self.assertEqual((caster.allowedTiles, caster.profile in ANTI_AIR_PROFILES), ([2], True))
                x, y, width, height = recruitment_candidate_rect(index, len(ticket.candidates))
                self.assertEqual(recruitment_action_at(x + width // 2, y + height // 2,
                                                       len(ticket.candidates)), index)
                user = User()
                user.hope = tier - 1
                recruit = roll_recruitment(user, [caster], self.definitions)
                self.assertIs(recruit.recruit(user, 0), caster)
                self.assertEqual(user.hope, 0)
                user.hope = max(0, tier - 2)
                awaken = roll_recruitment(user, [caster], self.definitions)
                self.assertIs(awaken.recruit(user, 0), caster)
                self.assertEqual((user.hope, caster.star_level), (0, 2))
                self.assertEqual(caster.is_skill_unlocked(2), tier != 1)

    def test_all_nine_ranged_candidates_can_be_selected_and_recruited(self):
        expected = {"2-archer": 1, "3-crossbowman": 1, "45-pinecone": 2, "46-april": 3,
                    "47-pozemka": 3, "48-fiammetta": 4, "49-precis": 4, "50-rosmontis": 5, "51-typhon": 5}
        catalog = [campaign_player(profile) for profile in DEPLOYMENT_COSTS]
        with patch("recruitment.choice", side_effect=lambda roles: next(role for role in roles if role == "원거리")):
            for profile, tier in expected.items():
                with self.subTest(profile=profile):
                    user = User()
                    user.hope = tier - 1
                    ticket = roll_recruitment(user, catalog, self.definitions)
                    self.assertEqual({member.profile for member in ticket.candidates}, set(expected))
                    index, member = next((i, m) for i, m in enumerate(ticket.candidates) if m.profile == profile)
                    x, y, w, h = recruitment_candidate_rect(index, len(ticket.candidates))
                    selected = recruitment_action_at(x + w // 2, y + h // 2, len(ticket.candidates))
                    self.assertIs(ticket.recruit(user, selected), member)
                    self.assertEqual((member.allowedTiles, user.hope), ([2], 0))

    def test_specialist_voucher_includes_supporters_and_all_eight_can_awaken(self):
        expected = {"7-shadow-thief": 1, "31-shamare": 2, "32-ascalon": 3, "33-gladiia": 3,
                    "34-weedy": 4, "35-angelina": 4, "36-dorothy": 5, "37-ling": 5}
        catalog = [campaign_player(profile) for profile in DEPLOYMENT_COSTS if profile in SPECIAL_PROFILES]
        ticket = roll_recruitment(User(), catalog, self.definitions)
        self.assertEqual(ticket.role, "특수")
        self.assertEqual({member.profile: champion_tier(member) for member in ticket.candidates}, expected)
        for index, member in enumerate(ticket.candidates):
            with self.subTest(profile=member.profile):
                x, y, width, height = recruitment_candidate_rect(index)
                self.assertEqual(recruitment_action_at(x + width // 2, y + height // 2, 8), index)
                user = User()
                user.hope = expected[member.profile] - 1
                self.assertIs(roll_recruitment(user, [member], self.definitions).recruit(user, 0), member)
                self.assertEqual(user.hope, 0)
                self.assertFalse(member.is_skill_unlocked(2))
                user.hope = max(0, expected[member.profile] - 2)
                self.assertIs(roll_recruitment(user, [member], self.definitions).recruit(user, 0), member)
                self.assertEqual((user.hope, member.is_skill_unlocked(2)), (0, True))

    def test_healer_ticket_supports_both_starters_and_seven_signature_medics(self):
        expected = {"4-cleric": 1, "5-herbalist": 1, "38-perfumer": 2, "39-ptilopsis": 3,
                    "40-warfarin": 3, "41-shining": 4, "42-lumen": 4, "43-nightingale": 5,
                    "44-reed-flame": 5}
        catalog = [campaign_player(profile) for profile in DEPLOYMENT_COSTS if profile in HEALER_PROFILES]
        ticket = roll_recruitment(User(), catalog, self.definitions)
        self.assertEqual(ticket.role, "힐러")
        self.assertEqual({unit.profile: champion_tier(unit) for unit in ticket.candidates}, expected)
        for index, member in enumerate(ticket.candidates):
            with self.subTest(profile=member.profile):
                count = len(ticket.candidates)
                x, y, width, height = recruitment_candidate_rect(index, count)
                self.assertEqual(recruitment_action_at(x + width // 2, y + height // 2, count), index)
                user = User()
                user.hope = expected[member.profile] - 1
                self.assertIs(roll_recruitment(user, [member], self.definitions).recruit(user, 0), member)
                self.assertEqual(user.hope, 0)
                self.assertFalse(member.is_skill_unlocked(2))
                user.hope = max(0, expected[member.profile] - 2)
                self.assertIs(roll_recruitment(user, [member], self.definitions).recruit(user, 0), member)
                self.assertEqual((user.hope, member.is_skill_unlocked(2)), (0, True))
                self.assertIsNone(roll_recruitment(user, [member], self.definitions))

    def test_owned_frost_mage_can_still_awaken_alongside_all_eight_current_candidates(self):
        catalog = [campaign_player(profile) for profile in DEPLOYMENT_COSTS if profile in MAGE_PROFILES]
        user = User()
        legacy = campaign_player("6-frost-mage")
        user.character.append(legacy)
        ticket = roll_recruitment(user, catalog, self.definitions)
        self.assertEqual(len(ticket.candidates), 9)
        for index in range(9):
            x, y, width, height = recruitment_candidate_rect(index, 9)
            self.assertLessEqual(y + height, 540)
            self.assertEqual(recruitment_action_at(x + width // 2, y + height // 2, 9), index)
        self.assertIs(ticket.recruit(user, ticket.candidates.index(legacy)), legacy)
        self.assertEqual(legacy.star_level, 2)
        self.assertNotIn(legacy, roll_recruitment(user, catalog, self.definitions).candidates)


if __name__ == "__main__":
    unittest.main()
