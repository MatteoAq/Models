"""Export the automatic-camera toggle with state color and unchanged geometry."""
import argparse
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parent


def svg(active: bool = False, color: str | None = None) -> bytes:
    if type(active) is not bool:
        raise ValueError('active must be bool')
    if color is not None and (not isinstance(color, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', color)):
        raise ValueError('color must be #RRGGBB')
    tint = color.lower() if color else ('#eac88b' if active else '#e6e9ed')
    raw = (ROOT / 'model.svg').read_text(encoding='utf-8')
    assert raw.count('#e6e9ed') == 2
    return raw.replace('#e6e9ed', tint).encode('utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--active', action='store_true')
    p.add_argument('--color')
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    a.out.write_bytes(svg(a.active, a.color))
