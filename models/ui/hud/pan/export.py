"""Export the HUD action associated with the current PanMode boolean."""
import argparse
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parent


def svg(pan_mode: bool, color: str | None = None) -> bytes:
    if type(pan_mode) is not bool:
        raise ValueError('pan_mode must be a bool')
    if color is not None and (not isinstance(color, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', color)):
        raise ValueError('color must be #RRGGBB')
    raw = (ROOT / ('aim.svg' if pan_mode else 'pan.svg')).read_text(encoding='utf-8')
    if color is not None:
        raw = re.sub(r'stroke="#[0-9a-fA-F]{6}"', f'stroke="{color.lower()}"', raw, count=1)
    return raw.encode('utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=('aim', 'camera'), required=True, help='Current mode, not target action')
    p.add_argument('--color')
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    a.out.write_bytes(svg(a.mode == 'camera', a.color))
