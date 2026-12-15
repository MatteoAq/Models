"""R020 terrain cell: six emissive display-space materials, no baked glow."""
import argparse
import math
from pathlib import Path
import numpy as np
from PIL import Image

PALETTE = ((226,233,242),(104,255,145),(255,214,90),(82,230,255),(199,153,255),(255,112,83))
RIM_BASE = (8,23,20)


def _int(value, lo, hi, name):
    if isinstance(value, bool) or not isinstance(value, (int, np.integer)) or not lo <= value <= hi:
        raise ValueError(f'{name} must be an integer in {lo}..{hi}')
    return int(value)


def _smooth(z, lo, hi):
    t = max(0., min(1., (z-lo)/(hi-lo)))
    return t*t*(3-2*t)


def colors(material, hp, zoom, survey=False):
    """Return core, outer and inner RGB; hp=0 has no visible material."""
    m = _int(material, 0, 5, 'material')
    hp = _int(hp, 0, 255, 'hp')
    if not isinstance(survey, bool) or not math.isfinite(zoom) or zoom <= 0:
        raise ValueError('survey must be bool and zoom finite and positive')
    if hp == 0:
        return ((0,0,0),)*3
    hue = PALETTE[m]
    core = hue if survey else tuple(int(c*(.20+.80*math.log2(hp+1)/8)) for c in hue)
    def band(weight):
        return tuple(round(c+(min(c,b)-c)*weight) for c,b in zip(core,RIM_BASE))
    # Separate optical depths: the second band is lighter than the outside.
    return core, band(.52*_smooth(zoom,5,10)), band(.26*_smooth(zoom,14,24))


def layers(material, hp, width, height, zoom=None, survey=False):
    """Opaque nested rectangles, from outer to inner; hp=0 yields no layers."""
    w = _int(width, 1, 2048, 'width')
    h = _int(height, 1, 2048, 'height')
    core, outer, inner = colors(material,hp,min(w,h) if zoom is None else zoom,survey)
    if hp == 0:
        return []
    if min(w,h)<3 or outer==core:
        return [(0,0,w,h,core)]
    result = [(0,0,w,h,outer)]
    if min(w,h)>=5 and inner!=core:
        result.append((1,1,w-2,h-2,inner))
        result.append((2,2,w-4,h-4,core))
    else:
        result.append((1,1,w-2,h-2,core))
    return result


def rgba(material, hp, width, height, zoom=None, survey=False):
    rects = layers(material,hp,width,height,zoom,survey)
    pixels = np.zeros((height,width,4),np.uint8)
    for x,y,w,h,c in rects:
        pixels[y:y+h,x:x+w] = (*c,255)
    return pixels


def svg(material, hp, width, height, zoom=None, survey=False):
    rects = layers(material,hp,width,height,zoom,survey)
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" shape-rendering="crispEdges">']
    for x,y,w,h,c in rects:
        lines.append(f'  <rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#{bytes(c).hex()}"/>')
    return '\n'.join(lines+['</svg>',''])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--material',type=int,required=True)
    p.add_argument('--hp',type=int,required=True)
    p.add_argument('--width',type=int,default=24)
    p.add_argument('--height',type=int,default=24)
    p.add_argument('--zoom',type=float)
    p.add_argument('--survey',action='store_true')
    p.add_argument('--out',type=Path,required=True)
    a = p.parse_args()
    args = (a.material,a.hp,a.width,a.height,a.zoom,a.survey)
    if a.out.suffix.lower()=='.svg':
        a.out.write_text(svg(*args),encoding='utf-8')
    elif a.out.suffix.lower()=='.png':
        Image.fromarray(rgba(*args)).save(a.out)
    else:
        p.error('output extension must be .png or .svg')


if __name__ == '__main__':
    main()
