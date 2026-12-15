"""Export the speed icon with an optional explicit RGB tint."""
import argparse
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parent


def svg(color=None):
    if color is not None and not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
        raise ValueError('color must be #RRGGBB')
    raw = (ROOT / 'model.svg').read_text(encoding='utf-8')
    if color is not None:
        raw = raw.replace('fill="#e6e9ed"', f'fill="{color.lower()}"', 1)
    return raw.encode('utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--color')
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    a.out.write_bytes(svg(a.color))
