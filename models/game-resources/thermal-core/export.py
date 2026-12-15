"""Export the independent thermal-core SVG at a bounded intensity (not temperature)."""
import argparse
import math
from pathlib import Path

ROOT=Path(__file__).resolve().parent

def svg(level=1.0):
    if not math.isfinite(level) or not 0 <= level <= 1:
        raise ValueError('heat must be finite and between 0 and 1')
    raw=(ROOT/'model.svg').read_text(encoding='utf-8')
    for id in ('heat','spill'):
        token=f'id="{id}" opacity="1"'
        assert raw.count(token)==1
        raw=raw.replace(token,f'id="{id}" opacity="{level:.6f}"' if level!=1 else token)
    return raw.encode('utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--heat',type=float,default=1);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.write_bytes(svg(a.heat))
