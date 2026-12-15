"""Export zoom-in/out as independent SVGs; tint does not affect geometry."""
import argparse
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parent


def svg(direction: str, color: str | None = None) -> bytes:
    if direction not in ('in', 'out'):
        raise ValueError('direction must be in or out')
    if color is not None and (not isinstance(color, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', color)):
        raise ValueError('color must be #RRGGBB')
    raw = (ROOT / ('zoom' + direction + '.svg')).read_text(encoding='utf-8')
    return raw.replace('#e6e9ed', color.lower() if color else '#e6e9ed').encode('utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--direction', choices=('in', 'out'), required=True)
    p.add_argument('--color')
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    a.out.write_bytes(svg(a.direction, a.color))
