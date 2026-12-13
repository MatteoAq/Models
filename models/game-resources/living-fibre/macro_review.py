"""Reproduce the actual 640px silhouette and inspect the Y-junction at 3x.
Checks support, but do not replace, a visual inspection of both output files.
"""
import argparse
import io
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
import cairosvg
from PIL import Image, ImageChops, ImageFilter

HERE = Path(__file__).parent
NS = '{http://www.w3.org/2000/svg}'

def raster(source):
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=source, output_width=640, output_height=640))).convert('RGBA')

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out', type=Path, default=HERE/'macro-qa')
    args = p.parse_args(); out = args.out; out.mkdir(parents=True, exist_ok=True)
    source = (HERE/'model.svg').read_bytes()
    assert subprocess.check_output(['node', str(HERE/'generate.cjs')]) == source, 'SVG differs from canonical generator'
    root = ET.fromstring(source)
    # The first visible path is the continuous stalk + both leaf blades.
    base = root.find(NS+'path'); assert base is not None
    assert base.get('d').count('M') == 1 and base.get('d').count('Z') == 1
    mask_svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path fill="white" d="'+base.get('d')+'"/></svg>'
    master = raster(mask_svg.encode()).getchannel('A'); actual = raster(source)
    alpha = actual.getchannel('A')
    # Opaque base stays filled; any overdraw may only be in a one-pixel AA margin.
    solid = master.point(lambda a: 255 if a == 255 else 0)
    holes = ImageChops.multiply(solid, alpha.point(lambda a: 255 if a < 254 else 0))
    assert holes.getbbox() is None, 'Hole in the unified silhouette'
    margin = master.filter(ImageFilter.MaxFilter(3)).point(lambda a: 255 if a > 0 else 0)
    outside = ImageChops.multiply(ImageChops.invert(margin), alpha)
    assert outside.getbbox() is None, 'Detached artwork outside the unified silhouette'
    bg = Image.new('RGBA', actual.size, '#12171c'); bg.alpha_composite(actual)
    bg.convert('RGB').save(out/'macro-final.png')
    bg.crop((218,330,375,465)).resize((471,405), Image.Resampling.NEAREST).convert('RGB').save(out/'junction-final.png')
    print('PASS: generator identity, single outline, no opaque holes or detached overdraw outside 1px AA margin at 640px')
    print('Visual check required: open macro-final.png and junction-final.png')

if __name__ == '__main__': main()
