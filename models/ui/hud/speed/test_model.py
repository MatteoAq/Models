"""Check R019/speed standalone SVG, optical balance and transport family."""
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
BGS=('#12171c','#1b2229','#28333d','#e8eee6')
EXPECTED=('ce348ca5e95886d9e5ea71e160ab9f93a298fa41e66a84c4ec2ea5201fb63adc','1b32c2d19f7fbafb7cdc08aa82046b7d064e556b57684ca23d303eec18393cac')

def sha(raw):return hashlib.sha256(raw).hexdigest()
def render(raw,n):return cairosvg.svg2png(bytestring=raw,output_width=n,output_height=n)
def image(raw):return Image.open(io.BytesIO(raw)).convert('RGBA')
def premult(im):
    a=np.asarray(im,dtype=float);return np.concatenate((a[:,:,:3]*a[:,:,3:4]/255,a[:,:,3:4]),axis=2)
def info(im):
    a=np.asarray(im)[:,:,3].astype(float)/255;mask=a>.5;yy,xx=np.indices(a.shape);n=im.width
    return {'components':int(label(mask,np.ones((3,3)))[1]),'border_alpha':int(max(a[0].max(),a[-1].max(),a[:,0].max(),a[:,-1].max())*255),'area_viewbox':float(a.sum()*(24/n)**2),'centroid_x':float(((xx+.5)*a).sum()/a.sum()*24/n),'centroid_y':float(((yy+.5)*a).sum()/a.sum()*24/n)}
def contrast(f,b):
    def lum(h):
        x=np.array([int(h[i:i+2],16)/255 for i in (1,3,5)]);x=np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4);return float(x@np.array([.2126,.7152,.0722]))
    a,c=sorted([lum(f),lum(b)]);return (c+.05)/(a+.05)
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--pause-dir',type=Path,default=ROOT.parent/'pause');a=p.parse_args();out=a.out;out.mkdir(parents=True,exist_ok=True)
    raw=svg();assert raw==(ROOT/'model.svg').read_bytes();el=ET.fromstring(raw);assert el.get('viewBox')=='0 0 24 24' and el.get('aria-label')=='Cycle speed' and len(list(el))==1
    assert all(e.tag.rsplit('}',1)[-1] in ('svg','path') and all('href' not in k for k in e.attrib) for e in el.iter())
    peers=[(a.pause_dir/n).read_bytes() for n in ('pause.svg','play.svg')];assert tuple(map(sha,peers))==EXPECTED
    for invalid in ('red','#fff','url(https://example.com)','"','123456'):
        try:svg(invalid)
        except ValueError:pass
        else:raise AssertionError(invalid)
    report={'bytes':len(raw),'svg_sha256':sha(raw),'sizes':{},'contrast':{},'peer_sha256':list(EXPECTED)}
    chrome=shutil.which('chromium') or shutil.which('chromium-browser');ink=shutil.which('inkscape');assert chrome and ink
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chrome,args=['--no-sandbox']);page=browser.new_page(device_scale_factor=1)
        for n in SIZES:
            c=render(raw,n);assert c==render(raw,n);im=image(c);mask=np.asarray(im)[:,:,3]>127
            page.set_viewport_size({'width':n,'height':n});page.set_content(f'<style>html,body{{margin:0}}svg{{display:block;width:{n}px;height:{n}px}}</style>'+raw.decode());b=page.screenshot(omit_background=True);assert b==page.screenshot(omit_background=True)
            path=out/f'inkscape-{n}.png';subprocess.run([ink,str(ROOT/'model.svg'),'--export-type=png',f'--export-filename={path}',f'--export-width={n}',f'--export-height={n}'],check=True,capture_output=True);k=path.read_bytes()
            row={**info(im),'cairo_sha256':sha(c),'chromium_sha256':sha(b),'inkscape_sha256':sha(k)}
            assert row['components']==2 and row['border_alpha']==0 and abs(row['centroid_x']-12)<.5 and abs(row['centroid_y']-12)<.2,(n,row)
            for renderer,raw2 in [('chromium',b),('inkscape',k)]:
                other=image(raw2);assert other.size==(n,n);m=np.asarray(other)[:,:,3]>127;delta=float(np.abs(premult(im)-premult(other)).mean());iou=float(np.count_nonzero(mask&m)/np.count_nonzero(mask|m));q=info(other)
                assert delta<4 and iou>.8 and q['components']==2 and q['border_alpha']==0,(n,renderer,delta,iou,q)
                row[renderer]={'mean_premult_delta':delta,'silhouette_iou':iou}
            for color in ('#18232b','#ffffff','#9caab6'):
                tinted=image(render(svg(color),n));assert np.array_equal(np.asarray(tinted)[:,:,3],np.asarray(im)[:,:,3])
            for name,peer in zip(('pause','play'),peers):
                pi=image(render(peer,n));m=np.asarray(pi)[:,:,3]>127;iou=float(np.count_nonzero(mask&m)/np.count_nonzero(mask|m));ratio=row['area_viewbox']/info(pi)['area_viewbox'];assert iou<.75 and .65<ratio<1.10,(n,name,iou,ratio);row[name]={'silhouette_iou':iou,'coverage_ratio':ratio}
            report['sizes'][str(n)]=row;(out/f'speed-{n}.png').write_bytes(c)
        browser.close()
    for bg in BGS:
        color='#18232b' if bg==BGS[-1] else '#e6e9ed';report['contrast'][bg]=contrast(color,bg);assert report['contrast'][bg]>4.5
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',15)
    sheet=Image.new('RGB',(960,440),'#1b2229');d=ImageDraw.Draw(sheet)
    for i,(name,src) in enumerate(zip(('Pause','Play','Source geometry','Final speed'),peers+[(ROOT/'initial.svg').read_bytes(),raw])):
        y=i*110;d.text((12,y+4),name,fill='white',font=font)
        for j,n in enumerate((12,16,20,24,32,48,80)):
            im=image(render(src,n));x=175+j*110;sheet.paste(im,(x+(80-n)//2,y+20+(80-n)//2),im);d.text((x+22,y+4),str(n),fill='#aab4bf',font=font)
    sheet.save(out/'before-after.png')
    sheet=Image.new('RGB',(820,512),'#12171c');d=ImageDraw.Draw(sheet)
    for i,bg in enumerate(BGS):
        y=i*128;d.rectangle((0,y,819,y+127),fill=bg);fg='#18232b' if i==3 else '#e6e9ed';d.text((12,y+8),bg,fill=fg,font=font)
        for j,n in enumerate((12,16,20,24,32,48)):
            x=120+j*110;d.text((x+12,y+8),str(n),fill=fg,font=font);im=image(render(svg(fg),n));sheet.paste(im,(x+(64-n)//2,y+38+(64-n)//2),im)
    sheet.save(out/'backgrounds.png')
    # Source-derived UI composition, not a game screenshot.
    sheet=Image.new('RGB',(720,280),'#12171c');d=ImageDraw.Draw(sheet)
    for i,n in enumerate((16,20,32)):
        y=20+i*86;d.text((12,y+18),f'{n}px',fill='#9caab6',font=font)
        for j,(name,src,key) in enumerate((('Пауза',peers[0],'Space'),('Продолжить',peers[1],'Space'),('Скорость ×2',raw,'T'))):
            x=86+j*202;d.rectangle((x,y,x+192,y+65),fill='#1b2229');im=image(render(src,n));sheet.paste(im,(x+12,y+32-n//2),im);d.text((x+49,y+12),name,fill='#e6e9ed',font=font);d.text((x+49,y+37),key,fill='#9caab6',font=font)
    sheet.save(out/'hud-context.png')
    report['review_sha256']={name:sha((out/name).read_bytes()) for name in ('before-after.png','backgrounds.png','hud-context.png')};(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
