"""R013 reproducible browser, SVG and Go raster checks; actual review sheets.
Run from anywhere: python test_model.py --out qa [--before old.svg].
"""
import argparse
import base64
import hashlib
import io
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections import deque
from pathlib import Path

import cairosvg
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat
from playwright.sync_api import sync_playwright
from export_go import generate

HERE = Path(__file__).parent
SIZES = (12, 20, 24, 32, 64, 256)
BG = (18, 23, 28)
NS = '{http://www.w3.org/2000/svg}'


def over(im, bg=BG):
    return Image.alpha_composite(Image.new('RGBA', im.size, bg+(255,)), im).convert('RGB')


def edge(im):
    n = im.width
    return [im.getpixel((x,y)) for y in range(n) for x in range(n)
            if x in (0,n-1) or y in (0,n-1)]


def check(im, native=False):
    n = im.width
    if native:
        strength = lambda v: max(abs(a-b) for a,b in zip(v,BG))
        threshold = 12
    else:
        strength = lambda v: v[3]
        threshold = 32
    points = {(x,y) for y in range(n) for x in range(n)
              if strength(im.getpixel((x,y))) > threshold}
    assert .30*n*n < len(points) < .80*n*n, (n,len(points))
    # At 12 px a little antialias coverage can touch the border, but no full pixel.
    assert max(map(strength,edge(im))) <= (100 if n == 12 else threshold), ('edge', n)
    q = deque([points.pop()])
    while q:
        x,y = q.popleft()
        for v in ((x-1,y),(x+1,y),(x,y-1),(x,y+1)):
            if v in points:
                points.remove(v)
                q.append(v)
    assert not points, ('disconnected',n)


def cairo(source,n):
    return cairosvg.svg2png(bytestring=source, output_width=n, output_height=n)


def diff(a,b):
    return max(ImageStat.Stat(ImageChops.difference(a,b)).mean)


def review(ims,out,font,before=None,native=False):
    sheet = Image.new('RGB',(960,440),BG)
    d = ImageDraw.Draw(sheet)
    if before is not None:
        d.text((15,30),'Before',font=font,fill='white')
        a = Image.open(io.BytesIO(cairo(before,256))).convert('RGBA')
        sheet.paste(over(a),(15,70))
    d.text((280,30),'Go Canvas' if native else 'Redesigned',font=font,fill='white')
    sheet.paste(ims[256] if native else over(ims[256]),(280,70))
    for i,n in enumerate(reversed(SIZES[:-1])):
        x = 550+i*80
        a = ims[n] if native else over(ims[n])
        d.text((x,30),str(n)+' px',font=font,fill='white')
        sheet.paste(a,(x,70))
        sheet.paste(a.resize((72,72),Image.Resampling.NEAREST),(x,150))
        d.rounded_rectangle((x,260,x+72,300),radius=4,fill='#1b2229')
        if native:
            sheet.paste(a,(x+4,280-n//2))
        else:
            sheet.paste(ims[n],(x+4,280-n//2),ims[n])
    sheet.save(out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--out',type=Path,default=HERE/'qa')
    p.add_argument('--chromium',default=shutil.which('chromium'))
    p.add_argument('--font',default='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf')
    p.add_argument('--before',type=Path)
    args = p.parse_args()
    out = args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    source = (HERE/'model.svg').read_bytes()
    root = ET.fromstring(source)
    assert root.tag == NS+'svg' and root.get('viewBox') == '0 0 64 64'
    assert all(n.tag.split('}')[-1] in {'svg','title','defs','linearGradient','radialGradient','stop','path','g','clipPath'} for n in root.iter())
    assert subprocess.check_output(['node',str(HERE/'generate.cjs')]) == source
    import re
    from shapely.geometry import Polygon
    paths=root.findall('.//'+NS+'path')
    for node in paths:
        coords=list(map(float,re.findall(r'[-+]?\d+(?:\.\d+)?',node.get('d'))))
        polygon=Polygon(list(zip(coords[::2],coords[1::2])))
        assert polygon.is_valid and polygon.area>1e-8
    print('Valid vector paths',len(paths))
    # All details must remain inside the single outer silhouette (AA margin).
    from PIL import ImageFilter
    master=root.find(NS+'path').get('d')
    mask_source=('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><path fill="white" d="'+master+'"/></svg>').encode()
    mask=Image.open(io.BytesIO(cairo(mask_source,640))).convert('RGBA').getchannel('A')
    macro=Image.open(io.BytesIO(cairo(source,640))).convert('RGBA')
    alpha=macro.getchannel('A')
    assert ImageChops.multiply(mask.point(lambda a:255 if a==255 else 0),alpha.point(lambda a:255 if a<254 else 0)).getbbox() is None
    assert ImageChops.multiply(ImageChops.invert(mask.filter(ImageFilter.MaxFilter(3)).point(lambda a:255 if a>0 else 0)),alpha).getbbox() is None
    over(macro).save(out/'macro.png')
    over(macro).crop((65,230,575,575)).save(out/'edges.png')
    print('PASS: master outline; no solid holes or detached overdraw')
    ims = {}; errors = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox','--disable-dev-shm-usage'])
        page = b.new_page(device_scale_factor=1)
        encoded = base64.b64encode(source).decode('ascii')
        for n in SIZES:
            raw = cairo(source,n); assert raw == cairo(source,n)
            (out/f'cairo-{n}.png').write_bytes(raw)
            a = Image.open(io.BytesIO(raw)).convert('RGBA');check(a);ims[n]=a
            page.set_viewport_size({'width':n,'height':n})
            page.set_content(f'<body style="margin:0"><img style="display:block" width="{n}" height="{n}" src="data:image/svg+xml;base64,{encoded}"></body>')
            page.locator('img').evaluate('(img)=>img.decode()')
            raw = page.screenshot(omit_background=True)
            (out/f'browser-{n}.png').write_bytes(raw)
            c = Image.open(io.BytesIO(raw)).convert('RGBA');check(c)
            error = diff(over(a),over(c));assert error<5,(n,error);errors.append(error)
            print('Browser',n,round(error,3))
        b.close()
    print('Browser max RGB mean error',max(errors))
    code = generate();assert code == generate()
    with tempfile.TemporaryDirectory() as t:
        t=Path(t);go=t/'component_substrate.go';go.write_text(code,encoding='utf-8')
        fixture=t/'native_fixture.go';fixture.write_bytes((HERE/'native_fixture.go').read_bytes())
        for sub in ('native','native-repeat'):
            subprocess.run(['go','run',str(go),str(fixture),str(out/sub)],check=True,timeout=90,env=dict(os.environ))
    native={};errors=[]
    for n in SIZES:
        path=out/'native'/f'{n}-6.png'
        assert path.read_bytes()==(out/'native-repeat'/path.name).read_bytes()
        a=Image.open(path).convert('RGB');check(a,native=True);native[n]=a
        error=diff(over(ims[n]),a);assert error<5,(n,error);errors.append(error)
        print('Go vs SVG',n,round(error,3))
    print('Go max RGB mean error',max(errors))
    font=ImageFont.truetype(args.font,16)
    before=args.before.read_bytes() if args.before else None
    review(ims,out/'review.png',font,before)
    review(native,out/'native-review.png',font,before,native=True)
    print('SVG sha256',hashlib.sha256(source).hexdigest(),'bytes',len(source))
    print('Go source bytes',len(code.encode()),'sha256',hashlib.sha256(code.encode()).hexdigest())
    print('PASS: 18 renderer checks, repeat bytes, silhouette, borders, placement and cache')


if __name__ == '__main__':
    main()
