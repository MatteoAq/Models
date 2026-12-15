"""Standalone transport icons; paused is the game state, not the action."""
import argparse
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parent


def svg(paused: bool, color: str | None = None) -> bytes:
    if type(paused) is not bool:
        raise ValueError('paused must be a bool')
    if color is not None and not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
        raise ValueError('color must be #RRGGBB')
    raw = (ROOT / ('play.svg' if paused else 'pause.svg')).read_text(encoding='utf-8')
    if color is not None:
        raw = re.sub(r'fill="#[0-9a-fA-F]{6}"', f'fill="{color.lower()}"', raw, count=1)
    return raw.encode('utf-8')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--state', choices=('running', 'paused'), required=True)
    p.add_argument('--color')
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    a.out.write_bytes(svg(a.state == 'paused', a.color))
