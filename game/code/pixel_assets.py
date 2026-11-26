from pathlib import Path


ASSET_ROOT = Path(__file__).resolve().parents[1] / "asset"
PIXEL_ASSET_ROOT = ASSET_ROOT / "pixel"


def pixel_asset(path: Path) -> Path:
    """Find the pixel-art equivalent of a source asset in the game."""
    if path.is_relative_to(ASSET_ROOT) and not path.is_relative_to(PIXEL_ASSET_ROOT):
        variant = PIXEL_ASSET_ROOT / path.relative_to(ASSET_ROOT)
        if variant.is_file():
            return variant
    return path


def battle_atlas(path: Path, *, prefer_sd=False) -> Path:
    source = pixel_asset(path)
    if prefer_sd:
        redrawn = pixel_asset(source.with_stem(f"{source.stem}-redrawn"))
        if redrawn.is_file():
            return redrawn
    fine = pixel_asset(source.with_name(f"{source.stem}-fine{source.suffix}"))
    atlas = fine if fine.is_file() else source
    if prefer_sd:
        fitted = atlas.with_name(f"{atlas.stem}-sd{atlas.suffix}")
        if fitted.is_file():
            return fitted
    return atlas
