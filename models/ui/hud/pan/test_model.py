"""R019/pan: verify action semantics, standalone SVG, open arrows, and family renders."""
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
NAMES=('pan','aim')
BGS=('#12171c','#1b2229','#28333d','#e8eee6')
PEERS=('pause','play','speed')
PEER_SHA=('ce348ca5e95886d9e5ea71e160ab9f93a298fa41e66a84c4ec2ea5201fb63adc','1b32c2d19f7fbafb7cdc08aa82046b7d064e556b57684ca23d303eec18393cac','5d500bfd5e73a1efb8c5a311756c517524f46c806ba36b0e4429f126ab7ca288')

def sha(raw):return hashlib.sha256(raw).hexdigest()
def render(raw,n):return cairosvg.svg2png(bytestring=raw,output_width=n,output_height=n)
def image(raw):return Image.open(io.BytesIO(raw)).convert('RGBA')
def premult(im):
    a=np.asarray(im,dtype=float);return np.concatenate((a[:,:,:3]*a[:,:,3:4]/255,a[:,:,3:4]),axis=2)
def info(im):
    a=np.asarray(im)[:,:,3].astype(float)/255;mask=a>.5; yy,xx=np.indices(a.shape);n=im.width
    return {'components':int(label(mask,np.ones((3,3)))[1]),'border_alpha':int(max(a[0].max(),a[-1].max(),a[:,0].max(),a[:,-1].max())*255),'area_viewbox':float(a.sum()*(24/n)**2),'centroid_x':float(((xx+.5)*a).sum()/a.sum()*24/n),'centroid_y':float(((yy+.5)*a).sum()/a.sum()*24/n),'symmetry_delta':float(np.abs(a-np.rot90(a)).mean()),'center_alpha':float(a[n//2-1:n//2+1,n//2-1:n//2+1].mean())}
def contrast(f,b):
    def lum(h):
        x=np.array([int(h[i:i+2],16)/255 for i in (1,3,5)]);x=np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4);return float(x@np.array([.2126,.7152,.0722]))
    a,c=sorted([lum(f),lum(b)]);return (c+.05)/(a+.05)
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--pause-dir',type=Path,default=ROOT.parent/'pause');p.add_argument('--speed-dir',type=Path,default=ROOT.parent/'speed');a=p.parse_args();out=a.out;out.mkdir(parents=True,exist_ok=True)
    peers=[(a.pause_dir/n).read_bytes() for n in ('pause.svg','play.svg')]+[(a.speed_dir/'model.svg').read_bytes()];assert tuple(map(sha,peers))==PEER_SHA
    report={'states':{},'contrast':{},'peer_sha256':dict(zip(PEERS,PEER_SHA)),'pair_iou':{}};frames={}
    for i,name in enumerate(NAMES):
        raw=svg(bool(i));assert raw==(ROOT/(name+'.svg')).read_bytes();el=ET.fromstring(raw);assert el.get('viewBox')=='0 0 24 24';assert el.get('aria-label')==('Switch to aiming' if i else 'Switch to camera movement')
        assert all(e.tag.rsplit('}',1)[-1] in ('svg','path','circle') and all('href' not in k for k in e.attrib) for e in el.iter());report['states'][name]={'bytes':len(raw),'sha256':sha(raw),'sizes':{}}
    for invalid in ('red','#fff','url(https://example.com)','"','123456',1):
        try:svg(False,invalid)
        except ValueError:pass
        else:raise AssertionError(invalid)
    for invalid in (0,1,'camera',None):
        try:svg(invalid)
        except ValueError:pass
        else:raise AssertionError(invalid)
    chrome=shutil.which('chromium') or shutil.which('chromium-browser');ink=shutil.which('inkscape');assert chrome and ink
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chrome,args=['--no-sandbox']);page=browser.new_page(device_scale_factor=1)
        for i,name in enumerate(NAMES):
            raw=svg(bool(i))
            for n in SIZES:
                c=render(raw,n);assert c==render(raw,n);im=image(c);frames[name,n]=im;mask=np.asarray(im)[:,:,3]>127
                page.set_viewport_size({'width':n,'height':n});page.set_content(f'<style>html,body{{margin:0}}svg{{display:block;width:{n}px;height:{n}px}}</style>'+raw.decode());b=page.screenshot(omit_background=True);assert b==page.screenshot(omit_background=True)
                path=out/f'{name}-inkscape-{n}.png';subprocess.run([ink,str(ROOT/(name+'.svg')),'--export-type=png',f'--export-filename={path}',f'--export-width={n}',f'--export-height={n}'],check=True,capture_output=True);k=path.read_bytes()
                r=info(im);assert r['components']==1 and r['border_alpha']==0 and abs(r['centroid_x']-12)<.2 and abs(r['centroid_y']-12)<.2 and r['symmetry_delta']<.02,(name,n,r)
                assert r['center_alpha']<.05 if i else r['center_alpha']>.7,(name,n,r)
                # Pan must have no enclosed transparent holes at the working threshold;
                # aim has one enclosed center. Use 4-connectivity for the complement.
                holes=label(~mask)[1]-1;assert holes==(1 if i else 0),(name,n,holes)
                row={**r,'holes':holes,'cairo_sha256':sha(c),'chromium_sha256':sha(b),'inkscape_sha256':sha(k)}
                for renderer,raw2 in [('chromium',b),('inkscape',k)]:
                    other=image(raw2);assert other.size==(n,n);m=np.asarray(other)[:,:,3]>127;delta=float(np.abs(premult(im)-premult(other)).mean());iou=float(np.count_nonzero(mask&m)/np.count_nonzero(mask|m));q=info(other)
                    assert delta<(6 if n==12 else 4) and iou>.78 and q['components']==1 and q['border_alpha']==0,(name,n,renderer,delta,iou,q)
                    assert label(~m)[1]-1==(1 if i else 0),(name,n,renderer)
                    row[renderer]={'mean_premult_delta':delta,'silhouette_iou':iou}
                for color in ('#18232b','#ffffff','#9caab6'):
                    tinted=image(render(svg(bool(i),color),n));assert np.array_equal(np.asarray(tinted)[:,:,3],np.asarray(im)[:,:,3])
                for pn,peer in zip(PEERS,peers):
                    pi=image(render(peer,n));m=np.asarray(pi)[:,:,3]>127;iou=float(np.count_nonzero(mask&m)/np.count_nonzero(mask|m));ratio=row['area_viewbox']/info(pi)['area_viewbox'];assert iou<.75 and .60<ratio<1.6,(name,n,pn,iou,ratio);row[pn]={'silhouette_iou':iou,'coverage_ratio':ratio}
                report['states'][name]['sizes'][str(n)]=row;(out/f'{name}-{n}.png').write_bytes(c)
        browser.close()
    for n in SIZES:
        x=np.asarray(frames['pan',n])[:,:,3]>127;y=np.asarray(frames['aim',n])[:,:,3]>127;iou=float(np.count_nonzero(x&y)/np.count_nonzero(x|y));assert iou<.65,(n,iou);report['pair_iou'][str(n)]=iou
    for bg in BGS:
        colors=('#18232b','#77521f') if bg==BGS[-1] else ('#e6e9ed','#eac88b');report['contrast'][bg]=[contrast(c,bg) for c in colors];assert min(report['contrast'][bg])>4.5
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
    sheet=Image.new('RGB',(960,760),'#1b2229');d=ImageDraw.Draw(sheet)
    for i,name in enumerate(('initial-pan','pan','initial-aim','aim')):
        y=i*190;d.text((12,y+4),name,fill='white',font=font)
        for j,n in enumerate((12,16,20,24,32,64,160)):
            im=image(render((ROOT/(name+'.svg')).read_bytes(),n));x=130+j*110 if j<6 else 800;sheet.paste(im,(x+(100-n)//2 if j<6 else x,y+20+(100-n)//2 if j<6 else y+20),im);d.text((x,y+174),str(n),fill='white',font=font)
    sheet.save(out/'before-after.png')
    sheet=Image.new('RGB',(820,512),'#12171c');d=ImageDraw.Draw(sheet)
    for i,bg in enumerate(BGS):
        y=i*128;d.rectangle((0,y,819,y+127),fill=bg);fg='#18232b' if i==3 else '#e6e9ed';d.text((12,y+8),bg,fill=fg,font=font)
        for j,n in enumerate((12,16,20,24,32,48)):
            x=120+j*110;d.text((x+12,y+8),str(n),fill=fg,font=font)
            for k,name in enumerate(NAMES):
                tint=('#18232b','#77521f')[k] if i==3 else None;im=image(render(svg(bool(k),tint),n));sheet.paste(im,(x+(64-n)//2,y+28+k*46+(46-n)//2),im)
    sheet.save(out/'backgrounds.png')
    # Source-derived HUD comparison, not native game capture.
    sheet=Image.new('RGB',(960,340),'#12171c');d=ImageDraw.Draw(sheet)
    for i,n in enumerate((16,20,32)):
        y=20+i*105;d.text((12,y+27),f'{n}px',fill='#9caab6',font=font)
        for j,(name,src) in enumerate(zip(('Пауза','Продолжить','Скорость ×2','Камера','Прицел'),peers+[svg(False),svg(True)])):
            x=78+j*174;d.rectangle((x,y,x+164,y+84),fill='#1b2229');im=image(render(src,n));sheet.paste(im,(x+(164-n)//2,y+12),im);d.text((x+12,y+56),name,fill='#e6e9ed',font=font)
    sheet.save(out/'hud-context.png')
    report['review_sha256']={name:sha((out/name).read_bytes()) for name in ('before-after.png','backgrounds.png','hud-context.png')};(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
