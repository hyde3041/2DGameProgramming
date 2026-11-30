"""Build the specialist turnarounds from their hand-registered source atlases."""

from build_caster_sprites import ROOT, build_registered_roster


SPECIALISTS = {
    "shamare": ("31-shamare", "샤마르", "#bd789c", "저주 인형 던지기"),
    "ascalon": ("32-ascalon", "아스카론", "#a683ad", "쌍검 베기"),
    "gladiia": ("33-gladiia", "글래디아", "#91bbc8", "작살 찌르기"),
    "weedy": ("34-weedy", "위디", "#7ecdc8", "수압포 발사"),
    "angelina": ("35-angelina", "안젤리나", "#dfa27e", "반중력 지팡이 시전"),
    "dorothy": ("36-dorothy", "도로시", "#d5ae6b", "공명기 가동"),
    "ling": ("37-ling", "링", "#80bdbd", "용묵 휘두르기"),
}


def main():
    build_registered_roster(SPECIALISTS, ROOT / ".build/specialist-art", "tools/build_specialist_sprites.py", __doc__)


if __name__ == "__main__":
    main()
