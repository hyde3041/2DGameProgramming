import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "game/code"))

import sniper_art
from character import campaign_player
from combat_audio import _effect_cue
from player_combat import HitEffect
from sniper_combat import Salvo, SniperCombat


def project(point, *, elevated=False):
    return point[0]*54, point[1]*42, 1


def monster_foot(monster):
    x,y,size = project(monster.pos)
    return x,y+18,size


class SniperPresentationTests(unittest.TestCase):
    def test_each_bright_orbit_blade_is_above_its_own_hit_position(self):
        caster = campaign_player("49-precis")
        caster.deployed, caster.pos = True, [3,3]
        snipers = SniperCombat(None,None,None,None,None)
        combat = SimpleNamespace(snipers=snipers)
        with patch.object(sniper_art,"stamp") as paint, patch.object(sniper_art,"_ribbon"):
            sniper_art.draw_sniper_field(combat,[caster],.7,ground_position=project,
                                         position_on_map=project,monster_position=monster_foot)
        blades = snipers.blades(caster,.7)
        bright = [c.args for c in paint.call_args_list if c.args[-1]==1]
        self.assertEqual(len(bright),3)
        for blade,(_,x,y,*_) in zip(blades,bright,strict=True):
            projected = project(blade)
            self.assertAlmostEqual(x,projected[0])
            self.assertAlmostEqual(y-19,projected[1])

    def test_arrow_lands_on_moving_air_target_and_shell_on_fixed_ground(self):
        owner = campaign_player("51-typhon")
        enemy = SimpleNamespace(pos=(2,2))
        arrow = Salvo(owner,"hunting-mark",(1,1),enemy,(2,2),.1,.6,10)
        shell = Salvo(campaign_player("48-fiammetta"),"fixed-barrage",(1,1),None,(3,4),.1,.6,10)
        combat = SimpleNamespace(snipers=SimpleNamespace(salvos=[arrow,shell]))
        enemy.pos = (4,6)
        with patch.object(sniper_art,"muzzle",return_value=(50,60)), patch.object(sniper_art,"projectile") as paint:
            for now in (.01,.599999,.61):
                sniper_art.draw_sniper_field(combat,[],now,ground_position=project,
                                             position_on_map=project,monster_position=monster_foot)
        self.assertEqual(paint.call_count,2)
        for call,expected in zip(paint.call_args_list,((216,302),(162,168)),strict=True):
            self.assertAlmostEqual(call.args[1],expected[0],places=2)
            self.assertAlmostEqual(call.args[2],expected[1],places=2)

    def test_physical_contacts_and_camouflage_have_voices(self):
        for p,kind,slot,voice in [("45-pinecone","scatter-hit",None,"hit"),("49-precis","orbit-blade",None,"hit"),
                                  ("46-april","cast",2,"skill2"),("47-pozemka","cast",1,"skill1"),
                                  ("49-precis","cast",2,"skill2-launch")]:
            with self.subTest(profile=p):
                effect=HitEffect(p,(2,2),.35,.62,"right",kind,slot)
                self.assertEqual(_effect_cue(effect),(f"{p}-{voice}",.35))


if __name__ == "__main__":
    unittest.main()
