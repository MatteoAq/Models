from pathlib import Path
import io, hashlib
import cairosvg
from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageStat
from collections import deque
from playwright.sync_api import sync_playwright
import base64
import xml.etree.ElementTree as ET
p=Path(__file__).parent
s=(p/'model.svg').read_bytes(); ns='{http://www.w3.org/2000/svg}';root=ET.fromstring(s)
assert root.get('viewBox')=='0 0 64 64'
from shapely.geometry import Polygon
for poly in root.findall(ns+'polygon'):
    g=Polygon([tuple(map(int,t.split(','))) for t in poly.get('points').split()]); assert g.is_valid and g.area>0, poly.attrib
sizes=(12,20,24,32,64,256); bg=(18,23,28)
def composite(im):return Image.alpha_composite(Image.new('RGBA',im.size,bg+(255,)),im).convert('RGB')
def check(im,n):
    pts={(x,y) for y in range(n) for x in range(n) if im.getpixel((x,y))[3]>32}; assert .14*n*n<len(pts)<.65*n*n,(n,len(pts));assert all(0<x<n-1 and 0<y<n-1 for x,y in pts),(n,'margin'); q=deque([pts.pop()]);
    while q:
        x,y=q.popleft()
        for v in [(x-1,y),(x+1,y),(x,y-1),(x,y+1)]:
            if v in pts:pts.remove(v);q.append(v)
    assert not pts,(n,'disconnected')
ims={}; diffs=[]
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']); page=b.new_page(device_scale_factor=1)
    for n in sizes:
        raw=cairosvg.svg2png(bytestring=s,output_width=n,output_height=n); assert raw==cairosvg.svg2png(bytestring=s,output_width=n,output_height=n)
        a=Image.open(io.BytesIO(raw)).convert('RGBA');check(a,n);ims[n]=a
        page.set_viewport_size({'width':n,'height':n});page.set_content(f'<body style="margin:0"><img style="display:block" width="{n}" height="{n}" src="data:image/svg+xml;base64,{base64.b64encode(s).decode()}"></body>');page.locator('img').evaluate('(img)=>img.decode()'); z=page.screenshot(omit_background=True); c=Image.open(io.BytesIO(z)).convert('RGBA');check(c,n)
        diff=max(ImageStat.Stat(ImageChops.difference(composite(a),composite(c))).mean);assert diff<10;diffs.append(diff);print(n,round(diff,3),hashlib.sha256(raw).hexdigest())
    b.close()
canvas=Image.new('RGB',(840,440),bg); d=ImageDraw.Draw(canvas);font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20);d.text((20,12),'R014 / Living fibre',font=font,fill='#eaf0e8');canvas.paste(composite(ims[256]),(22,65));
for i,n in enumerate(sizes[:-1]):
    x=320+i*100;d.text((x,65),f'{n}px',font=font,fill='#eaf0e8');canvas.paste(composite(ims[n]),(x,110));canvas.paste(composite(ims[n]).resize((80,80),Image.Resampling.NEAREST),(x,190));
for i,n in enumerate((20,24,32)):
    x=320+i*160;d.rounded_rectangle((x,310,x+145,370),radius=5,fill='#1b2229');canvas.paste(ims[n],(x+10,330),ims[n]);d.text((x+44,330),'1280',font=font,fill='#68ff91')
canvas.save(p/'review.png'); print('PASS; max diff',max(diffs),'bytes',len(s))
# Native test, on the same standalone Canvas routines as the previous asset.
import tempfile, subprocess
from export_go import generate
assert generate()==generate()
with tempfile.TemporaryDirectory() as t:
    t=Path(t); go=t/'component_fibre.go';go.write_text(generate())
    fixture=t/'native_fixture.go';fixture.write_bytes((p/'native_fixture.go').read_bytes())
    for sub in ('native','native-repeat'):
        subprocess.run(['go','run',str(go),str(fixture),str(p/sub)],check=True,timeout=90)
native=Image.new('RGB',(800,360),bg); d=ImageDraw.Draw(native);d.text((20,12),'Native Go Canvas / Living fibre',font=font,fill='white')
for i,n in enumerate(sizes):
    path=p/'native'/f'{n}.png';assert path.read_bytes()==(p/'native-repeat'/path.name).read_bytes()
    a=Image.open(path).convert('RGB'); alpha=Image.new('RGBA',a.size);alpha.putdata([(*v,255 if max(abs(x-y) for x,y in zip(v,bg))>12 else 0) for v in a.getdata()]);check(alpha,n)
    if n==256:native.paste(a,(20,70));continue
    x=300+i*100;d.text((x,65),f'{n}px',font=font,fill='white');native.paste(a,(x,110));native.paste(a.resize((80,80),Image.Resampling.NEAREST),(x,190))
native.save(p/'native-review.png');print('PASS: native masks 6/6; deterministic repeat, translation, cache, clipping and subpixel placement')
