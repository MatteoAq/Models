"""R019/pause: optically balanced independent transport symbols and renderer QA."""
import argparse, hashlib, io, json, shutil, subprocess
from pathlib import Path
from xml.etree import ElementTree as ET
import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import label
from playwright.sync_api import sync_playwright
from export import svg

ROOT=Path(__file__).resolve().parent
SIZES=(12,16,20,24,32,48,256)
STATES=('pause','play')
BG=('#12171c','#1b2229','#28333d','#e8eee6')

def sha(raw):return hashlib.sha256(raw).hexdigest()
def render(raw,n):return cairosvg.svg2png(bytestring=raw,output_width=n,output_height=n)
def image(raw):return Image.open(io.BytesIO(raw)).convert('RGBA')
def premult(im):
    a=np.asarray(im,dtype=float);return np.concatenate((a[:,:,:3]*a[:,:,3:4]/255,a[:,:,3:4]),axis=2)

def info(im):
    a=np.asarray(im)[:,:,3].astype(float)/255;mask=a>.5; yy,xx=np.indices(a.shape);n=im.width
    return {'components':int(label(mask,structure=np.ones((3,3)))[1]),'border_alpha':int(max(a[0].max(),a[-1].max(),a[:,0].max(),a[:,-1].max())*255),'area_viewbox':float(a.sum()*(24/n)**2),'centroid_x':float(((xx+.5)*a).sum()/a.sum()*24/n),'centroid_y':float(((yy+.5)*a).sum()/a.sum()*24/n),'bounds_px':[int(np.where(mask)[1].min()),int(np.where(mask)[0].min()),int(np.where(mask)[1].max()+1),int(np.where(mask)[0].max()+1)]}

def contrast(f,b):
    def lum(h):
        x=np.array([int(h[i:i+2],16)/255 for i in (1,3,5)]);x=np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4);return float(x@np.array([.2126,.7152,.0722]))
    a,c=sorted([lum(f),lum(b)]);return (c+.05)/(a+.05)

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();out=a.out;out.mkdir(parents=True,exist_ok=True)
    report={'sizes_px':SIZES,'states':{},'contrast':{},'comparison':{}};frames={}
    for i,name in enumerate(STATES):
        raw=(ROOT/(name+'.svg')).read_bytes();assert svg(bool(i))==raw
        el=ET.fromstring(raw);assert el.get('viewBox')=='0 0 24 24';assert el.get('aria-label')==('Resume playback' if i else 'Pause')
        assert all(e.tag.rsplit('}',1)[-1] in ('svg','rect','path') and all('href' not in k for k in e.attrib) for e in el.iter());assert len(list(el))==(1 if i else 2)
        report['states'][name]={'bytes':len(raw),'sha256':sha(raw),'sizes':{}}
    for invalid in ('red','#fff','url(https://example.com)','"','123456'):
        try:svg(False,invalid)
        except ValueError:pass
        else:raise AssertionError(invalid)
    for invalid in (0,1,'paused',None):
        try:svg(invalid)
        except ValueError:pass
        else:raise AssertionError(invalid)
    chrome=shutil.which('chromium') or shutil.which('chromium-browser');ink=shutil.which('inkscape');assert chrome and ink
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chrome,args=['--no-sandbox']);page=browser.new_page(device_scale_factor=1)
        for i,name in enumerate(STATES):
            raw=svg(bool(i))
            for n in SIZES:
                c=render(raw,n);assert c==render(raw,n);im=image(c);frames[name,n]=im
                page.set_viewport_size({'width':n,'height':n});page.set_content(f'<style>html,body{{margin:0}}svg{{display:block;width:{n}px;height:{n}px}}</style>'+raw.decode());b=page.screenshot(omit_background=True);assert b==page.screenshot(omit_background=True)
                path=out/f'{name}-inkscape-{n}.png';subprocess.run([ink,str(ROOT/(name+'.svg')),'--export-type=png',f'--export-filename={path}',f'--export-width={n}',f'--export-height={n}'],check=True,capture_output=True);k=path.read_bytes()
                r=info(im);assert r['components']==(1 if i else 2) and r['border_alpha']==0 and abs(r['centroid_x']-12)<.5 and abs(r['centroid_y']-12)<.2,(name,n,r)
                row={**r,'cairo_sha256':sha(c),'chromium_sha256':sha(b),'inkscape_sha256':sha(k)};mask=np.asarray(im)[:,:,3]>127
                for renderer,raw2 in [('chromium',b),('inkscape',k)]:
                    other=image(raw2);assert other.size==(n,n);m=np.asarray(other)[:,:,3]>127
                    delta=float(np.abs(premult(im)-premult(other)).mean());iou=float(np.count_nonzero(mask&m)/np.count_nonzero(mask|m));assert delta<4 and iou>.8,(name,n,renderer,delta,iou)
                    q=info(other);assert q['components']==r['components'] and q['border_alpha']==0
                    row[renderer]={'mean_premult_delta':delta,'silhouette_iou':iou}
                report['states'][name]['sizes'][str(n)]=row
                (out/f'{name}-{n}.png').write_bytes(c)
                # Tinting must never alter coverage or switch geometry.
                for color in ('#18232b','#ffffff','#9caab6'):
                    tinted=image(render(svg(bool(i),color),n));assert np.array_equal(np.asarray(tinted)[:,:,3],np.asarray(im)[:,:,3])
        browser.close()
    for n in SIZES:
        pa=report['states']['pause']['sizes'][str(n)];pl=report['states']['play']['sizes'][str(n)]
        ratio=pl['area_viewbox']/pa['area_viewbox'];assert .78<ratio<1.05
        mask1=np.asarray(frames['pause',n])[:,:,3]>127;mask2=np.asarray(frames['play',n])[:,:,3]>127
        iou=float(np.count_nonzero(mask1&mask2)/np.count_nonzero(mask1|mask2));assert iou<.75
        report['comparison'][str(n)]={'play_pause_coverage_ratio':ratio,'silhouette_iou':iou}
    for bg in BG:
        colors=('#18232b','#77521f') if bg==BG[-1] else ('#e6e9ed','#eac88b')
        report['contrast'][bg]=[contrast(c,bg) for c in colors];assert min(report['contrast'][bg])>4.5
    # Raster sheets use real native-size PNGs; labels are not part of assets.
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
    sheet=Image.new('RGB',(960,440),'#1b2229');d=ImageDraw.Draw(sheet)
    for i,name in enumerate(('initial-pause','pause','initial-play','play')):
        y=i*110;d.text((12,y+4),name,fill='#ffffff',font=font)
        for j,n in enumerate((12,16,20,24,32,48,80)):
            im=image(render((ROOT/(name+'.svg')).read_bytes(),n));x=185+j*105;sheet.paste(im,(x+(80-n)//2,y+20+(80-n)//2),im);d.text((x+22,y+4),str(n),fill='#aab4bf',font=font)
    sheet.save(out/'before-after.png')
    sheet=Image.new('RGB',(820,512),'#12171c');d=ImageDraw.Draw(sheet)
    for i,bg in enumerate(BG):
        y=i*128;d.rectangle((0,y,819,y+127),fill=bg);fg='#18232b' if i==3 else '#e6e9ed';d.text((12,y+8),bg,fill=fg,font=font)
        for j,n in enumerate((12,16,20,24,32,48)):
            x=120+j*110;d.text((x+12,y+8),str(n),fill=fg,font=font)
            for k,name in enumerate(STATES):
                tint=('#18232b','#77521f')[k] if i==3 else None
                im=image(render(svg(bool(k),tint),n));sheet.paste(im,(x+(64-n)//2,y+28+k*46+(46-n)//2),im)
    sheet.save(out/'backgrounds.png')
    # Compact and desktop controls derived from source layout; not a native screenshot.
    sheet=Image.new('RGB',(800,400),'#12171c');d=ImageDraw.Draw(sheet);head=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
    for i in range(2):
        x=24+i*388;d.text((x,16),'RUNNING' if not i else 'PAUSED',fill='#e6e9ed',font=head)
        for j,n in enumerate((16,20,32)):
            y=55+j*110;bg='#28333d' if i else '#1b2229';d.rectangle((x,y,x+350,y+88),fill=bg)
            im=image(render(svg(bool(i)),n));sheet.paste(im,(x+18,y+44-n//2),im)
            d.text((x+62,y+25),'Продолжить' if i else 'Пауза',fill='#e6e9ed',font=head);d.text((x+62,y+49),'Space',fill='#9caab6',font=font);d.text((x+290,y+35),f'{n}px',fill='#9caab6',font=font)
    sheet.save(out/'hud-context.png')
    report['review_sha256']={name:sha((out/name).read_bytes()) for name in ('before-after.png','backgrounds.png','hud-context.png')}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'coverage_ratio':report['comparison'],'contrast':report['contrast'],'max_delta':max(x[r]['mean_premult_delta'] for s in report['states'].values() for x in s['sizes'].values() for r in ('chromium','inkscape')),'min_iou':min(x[r]['silhouette_iou'] for s in report['states'].values() for x in s['sizes'].values() for r in ('chromium','inkscape')),'review_sha256':report['review_sha256']},indent=2))
if __name__=='__main__':main()
