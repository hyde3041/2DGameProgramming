"""Build the seven ranged recruits from their directional source poses."""

from build_caster_sprites import ROOT, build_registered_roster


RANGED = {
    "pinecone": ("45-pinecone", "파인콘", "#e6af61", "네일건 산탄 사격"),
    "april": ("46-april", "에이프릴", "#9fcf70", "위장궁 속사"),
    "pozemka": ("47-pozemka", "파죰카", "#df9aab", "기계 석궁 사격"),
    "fiammetta": ("48-fiammetta", "피아메타", "#e57c59", "유탄포 발사"),
    "precis": ("49-precis", "프리시스", "#83cfbb", "초승달 칼날 사출"),
    "rosmontis": ("50-rosmontis", "로즈몬티스", "#80c4c8", "전술 장비 지휘"),
    "typhon": ("51-typhon", "티폰", "#b59dd8", "대궁 사격"),
}


if __name__ == "__main__":
    build_registered_roster(RANGED, ROOT / ".build/ranged-art", "tools/build_ranged_sprites.py", __doc__)
