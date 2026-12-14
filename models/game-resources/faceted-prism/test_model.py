"""R016: SVG integrity, deterministic rendering, cross-renderer and size audit."""
import argparse, hashlib, io, json, shutil, subprocess, re
from pathlib import Path
from xml.etree import ElementTree as ET
import cairosvg
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import label
from shapely.geometry import Polygon
from shapely.ops import unary_union
from playwright.sync_api import sync_playwright

SIZES=(12,20,24,32,64,256,640)
BACKGROUNDS=('#12171c','#1b2229','#e8eee6')
ROOT=Path(__file__).resolve().parent

def digest(raw):return hashlib.sha256(raw).hexdigest()
def render_cairo(raw,n):return cairosvg.svg2png(bytestring=raw,output_width=n,output_height=n)
def rgba(raw):return np.array(Image.open(io.BytesIO(raw)).convert('RGBA'),dtype=np.float64)
def premult(a):return np.concatenate((a[:,:,:3]*a[:,:,3:4]/255,a[:,:,3:4]),axis=2)

def validate_svg(raw):
    root=ET.fromstring(raw);ns='{http://www.w3.org/2000/svg}'
    assert root.tag==ns+'svg' and root.get('viewBox')=='0 0 64 64'
    elements=list(root.iter());ids=[e.get('id') for e in elements if e.get('id')];assert len(ids)==len(set(ids))
    for e in elements:
        assert e.tag.removeprefix(ns) not in {'image','script','foreignObject','filter'}
        for k,v in e.attrib.items():
            if k.endswith('href'):assert v.startswith('#') and v[1:] in ids
            if v.startswith('url('):assert v.startswith('url(#') and v[5:-1] in ids
    paths=[e for e in elements if e.tag==ns+'path']; assert len(paths)==20
    assert len([e for e in elements if e.tag==ns+'linearGradient'])==12
    polygons=[Polygon(list(zip(*[iter(map(float,re.findall(r'[-+]?\d+(?:\.\d+)?',e.get('d'))))]*2))) for e in paths]
    hull=polygons[0]; facets=polygons[1:10]
    assert all(p.is_valid and p.area>0 and p.difference(hull).area<1e-8 for p in polygons)
    gap=hull.symmetric_difference(unary_union(facets)).area; overlap=sum(p.area for p in facets)-hull.area
    assert gap<1e-8 and abs(overlap)<1e-8
    return {'elements':len(elements),'paths':len(paths),'major_facets':9,'silhouette_area':hull.area,'facet_gap_area':gap,'facet_overlap_area':overlap}

def review(out,frames,before):
    sizes=SIZES[:-1];sheet=Image.new('RGB',(960,570),'#12171c');d=ImageDraw.Draw(sheet)
    for i,bg in enumerate(BACKGROUNDS):
        y=i*190;d.rectangle((0,y,959,y+189),fill=bg);fg='white' if i<2 else '#20252a'
        for j,n in enumerate(sizes):
            x=24+j*135;im=Image.open(io.BytesIO(frames[n])).convert('RGBA')
            if n>128:
                im=im.resize((128,128),Image.Resampling.LANCZOS)
            sheet.paste(im,(x,y+20),im);d.text((x,y+162),f'{n}px' if n<=128 else f'{n}px (preview 128)',fill=fg)
    sheet.save(out/'sizes.png')
    if before:
        cmp=Image.new('RGB',(1280,640),'#1b2229')
        for i,s in enumerate((before,None)):
            im=Image.open(io.BytesIO(render_cairo(s,640) if s else frames[640])).convert('RGBA');cmp.paste(im,(i*640,0),im)
        cmp.save(out/'before-after.png')
    src=ROOT/'source_fixture.svg'
    cmp=Image.new('RGB',(960,440),'#1b2229');d=ImageDraw.Draw(cmp)
    for i,(tag,data) in enumerate((('Source glyph (SVG approximation)',src.read_bytes()),('R016 final',None))):
        y=i*220;d.text((20,y+8),tag,fill='white')
        for j,n in enumerate((12,20,24,32,64,160)):
            im=Image.open(io.BytesIO(render_cairo(data,n) if data else render_cairo((ROOT/'model.svg').read_bytes(),n))).convert('RGBA');x=22+j*130
            cmp.paste(im,(x,y+32),im);d.text((x,y+200),str(n),fill='white')
    cmp.save(out/'source-comparison.png')

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--before',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    raw=(ROOT/'model.svg').read_bytes();report={'svg_sha256':digest(raw),'bytes':len(raw),**validate_svg(raw),'sizes':{}};frames={}
    chrome=shutil.which('chromium') or shutil.which('chromium-browser');ink=shutil.which('inkscape');assert chrome and ink
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chrome,args=['--no-sandbox']);page=browser.new_page(device_scale_factor=1)
        for n in SIZES:
            c=render_cairo(raw,n);assert c==render_cairo(raw,n);frames[n]=c
            page.set_viewport_size({'width':n,'height':n});page.set_content(f'<style>html,body{{margin:0;width:100%;height:100%;overflow:hidden}}svg{{display:block;width:{n}px;height:{n}px}}</style>'+raw.decode());b=page.screenshot(omit_background=True);assert b==page.screenshot(omit_background=True)
            path=a.out/f'inkscape-{n}.png';subprocess.run([ink,str(ROOT/'model.svg'),'--export-type=png',f'--export-filename={path}',f'--export-width={n}',f'--export-height={n}'],check=True,capture_output=True);k=path.read_bytes()
            x=rgba(c);y=rgba(b);z=rgba(k);assert x.shape==y.shape==z.shape==(n,n,4)
            mask=x[:,:,3]>64;num=label(mask,structure=np.ones((3,3)))[1];assert num==1,(n,num)
            if n>=32:assert not np.any(x[[0,-1],:,3]) and not np.any(x[:,[0,-1],3]),n
            else:assert max(x[[0,-1],:,3].max(),x[:,[0,-1],3].max())<128,n
            row={'connected_components':num,'nontransparent_pixels':int(np.count_nonzero(x[:,:,3])),'cairo_sha256':digest(c),'chromium_sha256':digest(b),'inkscape_sha256':digest(k)}
            for name,other in [('chromium',y),('inkscape',z)]:
                delta=float(np.abs(premult(x)-premult(other)).mean());union=np.count_nonzero(mask|(other[:,:,3]>64));iou=float(np.count_nonzero(mask&(other[:,:,3]>64))/union)
                assert delta<4.0 and iou>.78,(n,name,delta,iou)
                row[name+'_mean_premult_delta']=delta;row[name+'_silhouette_iou']=iou
            report['sizes'][str(n)]=row
            (a.out/f'cairo-{n}.png').write_bytes(c);(a.out/f'chromium-{n}.png').write_bytes(b)
        browser.close()
    review(a.out,frames,a.before.read_bytes() if a.before else None)
    report['review_sha256']={p.name:digest(p.read_bytes()) for p in (a.out/'sizes.png',a.out/'before-after.png',a.out/'source-comparison.png') if p.exists()};(a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
