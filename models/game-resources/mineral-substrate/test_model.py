"""Reproducible SVG, browser and Pixels-raster fixture QA.
Dependencies: Pillow, CairoSVG, Playwright, Chromium and Go (see README).
"""
import argparse
import base64
import hashlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from collections import deque
from PIL import Image, ImageChops, ImageStat
import cairosvg
from export_go import SOURCE, generate, polygons

SIZES = (12,20,24,32,64,256)
HERE = Path(__file__).parent
BG = (18,23,28)


def mask(im, mode='alpha'):
    if mode=='alpha': return set((x,y) for y in range(im.height) for x in range(im.width) if im.getpixel((x,y))[3]>32)
    rgb=im.convert('RGB')
    return set((x,y) for y in range(im.height) for x in range(im.width) if max(abs(a-b) for a,b in zip(rgb.getpixel((x,y)),BG))>12)


def connected(points):
    pending=set(points); q=deque([pending.pop()])
    while q:
        x,y=q.popleft()
        for p in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if p in pending:pending.remove(p);q.append(p)
    return not pending


def check_mask(points,n):
    assert .35*n*n<len(points)<.8*n*n, (n,len(points))
    assert all(0<x<n-1 and 0<y<n-1 for x,y in points), ('clipped',n)
    assert connected(points), ('disconnected',n)


def cairo(n):
    return cairosvg.svg2png(bytestring=SOURCE.read_bytes(),output_width=n,output_height=n)


def browser(out,executable):
    from playwright.sync_api import sync_playwright
    b64=base64.b64encode(SOURCE.read_bytes()).decode('ascii')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=executable,args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(device_scale_factor=1)
        for n in SIZES:
            page.set_viewport_size({'width':n,'height':n})
            page.set_content(f'<body style="margin:0;overflow:hidden"><img style="display:block" width="{n}" height="{n}" src="data:image/svg+xml;base64,{b64}"></body>')
            page.locator('img').evaluate('(img)=>img.decode()')
            raw=page.screenshot(omit_background=True)
            (out/f'browser-{n}.png').write_bytes(raw)
            im=Image.open(io.BytesIO(raw)).convert('RGBA');check_mask(mask(im),n)
            a=Image.open(out/f'cairo-{n}.png').convert('RGBA')
            # Composite over exact UI base before measuring renderer variance.
            def over(x):return Image.alpha_composite(Image.new('RGBA',x.size,BG+(255,)),x).convert('RGB')
            difference=ImageStat.Stat(ImageChops.difference(over(a),over(im))).mean
            assert max(difference)<10,(n,difference)
            print('browser',n,'mean RGB difference',','.join(f'{v:.2f}' for v in difference))
        browser.close()


def native(out):
    assert generate()==generate()
    with tempfile.TemporaryDirectory() as d:
        root=Path(d);shutil.copyfile(HERE/'native_fixture.go',root/'main.go')
        (root/'component_substrate.go').write_text(generate(),encoding='utf-8')
        env=dict(os.environ,GO111MODULE='off')
        for name in ('native','native-repeat'):
            subprocess.run(['go','run','.',''+str(out/name)],cwd=root,env=env,check=True,timeout=90)
    for n in SIZES:
        path=out/'native'/f'{n}-6.png';raw=path.read_bytes()
        assert raw==(out/'native-repeat'/path.name).read_bytes(), ('native nondeterminism',n)
        im=Image.open(path);points=mask(im,'rgb');check_mask(points,n)
        ious=[]
        for j in range(1,6):
            other=Image.open(out/'native'/f'{n}-{j}.png');p=mask(other,'rgb')
            iou=len(p&points)/len(p|points);ious.append(iou)
            assert iou<.93,(n,j,iou)
            # Interior and silhouette both differ even if hue is discarded.
            diff=ImageStat.Stat(ImageChops.difference(im.convert('L'),other.convert('L'))).mean[0]
            assert diff>10,(n,j,diff)
        print('native',n,'max sibling silhouette IoU',f'{max(ious):.3f}',hashlib.sha256(raw).hexdigest())


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--chromium',default=shutil.which('chromium'));args=parser.parse_args()
    out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    facets=polygons();assert len(facets)==11
    assert len({c for c,_ in facets})==11
    for n in SIZES:
        raw=cairo(n);assert raw==cairo(n)
        path=out/f'cairo-{n}.png';path.write_bytes(raw)
        im=Image.open(path).convert('RGBA');check_mask(mask(im),n)
        print('SVG',n,hashlib.sha256(raw).hexdigest())
    if not args.chromium:raise RuntimeError('Chromium executable required')
    browser(out,args.chromium);native(out)
    print('PASS: all six sizes in CairoSVG, Chromium and Go fixture')


if __name__=='__main__':main()
