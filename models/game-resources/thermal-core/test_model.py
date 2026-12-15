"""R018: independent shell and heat, renderer agreement and six-resource review."""
import argparse, hashlib, io, json, re, shutil, subprocess
from pathlib import Path
from xml.etree import ElementTree as ET
import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from scipy.ndimage import label
from export import svg
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent
SIZES=(12,20,24,32,64,256,640)
BACKGROUNDS=('#12171c','#1b2229','#e8eee6')
FAMILY_SIZES=(12,20,24,32,64,160)
NAMES=('mineral-substrate','living-fibre','conducting-contact','faceted-prism','dense-alloy-plate')

def sha(raw):return hashlib.sha256(raw).hexdigest()
def render(raw,n):return cairosvg.svg2png(bytestring=raw,output_width=n,output_height=n)
def image(raw):return Image.open(io.BytesIO(raw)).convert('RGBA')
def premult(im):
    a=np.asarray(im,dtype=float);return np.concatenate((a[:,:,:3]*a[:,:,3:4]/255,a[:,:,3:4]),axis=2)

def validate(raw):
    root=ET.fromstring(raw);ns='{http://www.w3.org/2000/svg}'
    assert root.tag==ns+'svg' and root.get('viewBox')=='0 0 64 64'
    elements=list(root.iter());ids=[e.get('id') for e in elements if e.get('id')];assert len(ids)==len(set(ids))
    for e in elements:
        assert e.tag.removeprefix(ns) not in {'image','script','foreignObject','filter'}
        for k,v in e.attrib.items():
            if k.endswith('href'):assert v.startswith('#') and v[1:] in ids
            if v.startswith('url('):assert v.startswith('url(#') and v[5:-1] in ids
    by_id={e.get('id'):e for e in elements if e.get('id')}
    assert by_id['heat'].get('clip-path')=='url(#aperture)'
    assert by_id['heat'].get('opacity')==by_id['spill'].get('opacity')=='1'
    assert sum(e.get('href')=='#fastener' for e in elements)==4
    assert svg(1)==raw
    for value in (-.1,1.1,float('nan'),float('inf')):
        try:svg(value)
        except ValueError:pass
        else:raise AssertionError(value)
    return {'elements':len(elements),'paths':sum(e.tag==ns+'path' for e in elements),'fasteners':4}

def heat_review(out):
    levels=(0,.35,.7,1);report={};sheet=Image.new('RGB',(960,300),'#1b2229');d=ImageDraw.Draw(sheet)
    for n in (20,64,256):
        images=[image(render(svg(v),n)) for v in levels];a=[np.asarray(im) for im in images];mask=a[-1][:,:,3]>128
        # Shell silhouette must be unchanged at every intensity.
        assert all(np.array_equal(x[:,:,3],a[-1][:,:,3]) for x in a)
        values=[float(np.asarray(ImageOps.grayscale(im))[mask].mean()) for im in images]
        assert all(b>a for a,b in zip(values,values[1:]))
        report[str(n)]={'mean_gray':values,'identical_alpha':True,'sha256':[sha(render(svg(v),n)) for v in levels]}
        if n==256:
            for i,(v,im) in enumerate(zip(levels,images)):
                x=i*240+16;im=im.resize((208,208),Image.Resampling.LANCZOS);sheet.paste(im,(x,30),im);d.text((x,254),f'Heat {v:.2f}',fill='white')
    path=out/'heat-levels.png';sheet.save(path);return {'levels':levels,'sizes':report,'sheet_sha256':sha(path.read_bytes())}

def reviews(out,frames,raw):
    sheet=Image.new('RGB',(960,570),'#12171c');d=ImageDraw.Draw(sheet)
    for i,bg in enumerate(BACKGROUNDS):
        y=i*190;d.rectangle((0,y,959,y+189),fill=bg);fg='white' if i<2 else '#20252a'
        for j,n in enumerate(SIZES[:-1]):
            im=frames[n];im=im.resize((128,128),Image.Resampling.LANCZOS) if n>128 else im;x=24+j*135;sheet.paste(im,(x,y+20),im);d.text((x,y+162),f'{n}px',fill=fg)
    sheet.save(out/'sizes.png')
    cmp=Image.new('RGB',(1280,640),'#1b2229')
    for i,im in enumerate((image(render((ROOT/'initial.svg').read_bytes(),640)),frames[640])):cmp.paste(im,(i*640,0),im)
    cmp.save(out/'before-after.png')
    cmp=Image.new('RGB',(1080,440),'#1b2229');d=ImageDraw.Draw(cmp)
    for i,(tag,data) in enumerate((('Source glyph (SVG approximation)',(ROOT/'source_fixture.svg').read_bytes()),('R018 final',raw))):
        y=i*220;d.text((20,y+8),tag,fill='white')
        for j,n in enumerate(FAMILY_SIZES):
            im=image(render(data,n));x=22+j*165;cmp.paste(im,(x,y+32),im);d.text((x,y+200),str(n),fill='white')
    cmp.save(out/'source-comparison.png')

def family(out,raw,prior,prior_report):
    prior_data=json.loads(prior_report.read_text())['family'];expected=prior_data['sheets'];result={'baseline_sheet_sha256':{},'sheets':{},'gray_delta':{}}
    frames={n:image(render(raw,n)) for n in FAMILY_SIZES}
    for bg in BACKGROUNDS:
        for mono in (False,True):
            name=f'family-{bg[1:]}-{int(mono)}.png';b=(prior/name).read_bytes();assert sha(b)==expected[name],name
            result['baseline_sheet_sha256'][name]=sha(b)
            before=Image.open(io.BytesIO(b)).convert('RGB');assert before.size==(960,950)
            sheet=Image.new('RGB',(960,1140),bg);sheet.paste(before,(0,0));d=ImageDraw.Draw(sheet);fg='white' if bg!='#e8eee6' else '#20252a';d.text((18,954),'thermal-core',fill=fg)
            for j,n in enumerate(FAMILY_SIZES):
                im=frames[n];x=20+j*138
                if mono:
                    g=ImageOps.grayscale(im);im=Image.merge('RGBA',(g,g,g,im.getchannel('A')))
                sheet.paste(im,(x,970),im);d.text((x,1130),str(n),fill=fg)
                if bg=='#1b2229' and mono:
                    new=np.asarray(ImageOps.grayscale(sheet.crop((x,970,x+n,970+n)))).astype(float)
                    for i,k in enumerate(NAMES):
                        y=i*190+20;old=np.asarray(ImageOps.grayscale(before.crop((x,y,x+n,y+n)))).astype(float);delta=float(np.abs(old-new).mean());assert delta>8,(k,n,delta);result['gray_delta'].setdefault(k,{})[str(n)]=delta
            path=out/name;sheet.save(path);result['sheets'][name]=sha(path.read_bytes())
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--prior',type=Path);p.add_argument('--prior-report',type=Path);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    raw=(ROOT/'model.svg').read_bytes();report={'svg_sha256':sha(raw),'bytes':len(raw),**validate(raw),'sizes':{}};frames={}
    chrome=shutil.which('chromium') or shutil.which('chromium-browser');ink=shutil.which('inkscape');assert chrome and ink
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chrome,args=['--no-sandbox']);page=browser.new_page(device_scale_factor=1)
        for n in SIZES:
            c=render(raw,n);assert c==render(raw,n);frames[n]=image(c)
            page.set_viewport_size({'width':n,'height':n});page.set_content(f'<style>html,body{{margin:0;width:100%;height:100%;overflow:hidden}}svg{{display:block;width:{n}px;height:{n}px}}</style>'+raw.decode());b=page.screenshot(omit_background=True);assert b==page.screenshot(omit_background=True)
            path=a.out/f'inkscape-{n}.png';subprocess.run([ink,str(ROOT/'model.svg'),'--export-type=png',f'--export-filename={path}',f'--export-width={n}',f'--export-height={n}'],check=True,capture_output=True);k=path.read_bytes()
            x=np.asarray(frames[n]);mask=x[:,:,3]>64;num=label(mask,structure=np.ones((3,3)))[1];assert num==1,(n,num)
            border=int(max(x[[0,-1],:,3].max(),x[:,[0,-1],3].max()));assert border==0 if n>=32 else border<128
            row={'connected_components':num,'border_max_alpha':border,'cairo_sha256':sha(c),'chromium_sha256':sha(b),'inkscape_sha256':sha(k)}
            for name,other in [('chromium',image(b)),('inkscape',image(k))]:
                assert other.size==(n,n);m=np.asarray(other)[:,:,3]>64;delta=float(np.abs(premult(frames[n])-premult(other)).mean());iou=float(np.count_nonzero(mask&m)/np.count_nonzero(mask|m));assert delta<4 and iou>.78,(n,name,delta,iou)
                row[name+'_mean_premult_delta']=delta;row[name+'_silhouette_iou']=iou
            report['sizes'][str(n)]=row;(a.out/f'cairo-{n}.png').write_bytes(c);(a.out/f'chromium-{n}.png').write_bytes(b)
        browser.close()
    report['heat']=heat_review(a.out)
    reviews(a.out,frames,raw);report['review_sha256']={n:sha((a.out/n).read_bytes()) for n in ('sizes.png','before-after.png','source-comparison.png')}
    if a.prior and a.prior_report:report['family']=family(a.out,raw,a.prior,a.prior_report)
    (a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
