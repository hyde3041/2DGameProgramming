"""Register the expedition medics on the shared two-head SD battle grid."""

from build_caster_sprites import ROOT, build_registered_roster


MEDICS = {
    "perfumer": ("38-perfumer", "퍼퓨머", "#b99ac9", "라벤더 향 분사"),
    "ptilopsis": ("39-ptilopsis", "프틸롭시스", "#e2ab84", "응급 처치 파동"),
    "warfarin": ("40-warfarin", "와파린", "#cc8497", "혈장 주입"),
    "shining": ("41-shining", "샤이닝", "#c7b597", "검집으로 결계 전개"),
    "lumen": ("42-lumen", "루멘", "#80b7bf", "항로 등불 들기"),
    "nightingale": ("43-nightingale", "나이팅게일", "#b9abc8", "새장으로 성역 전개"),
    "reed-flame": ("44-reed-flame", "불꽃의 리드", "#e49375", "용염 방출"),
}


if __name__ == "__main__":
    build_registered_roster(MEDICS, ROOT / ".build/medic-art", "tools/build_medic_sprites.py", __doc__)
