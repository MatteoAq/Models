"""R019/auto: deterministic SVG exports, state contrast and small-scale family QA."""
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
PEERS=('pause/pause.svg','pause/play.svg','speed/model.svg','pan/pan.svg','pan/aim.svg')
PEER_SHA=('ce348ca5e95886d9e5ea71e160ab9f93a298fa41e66a84c4ec2ea5201fb63adc','1b32c2d19f7fbafb7cdc08aa82046b7d064e556b57684ca23d303eec18393cac','5d500bfd5e73a1efb8c5a311756c517524f46c806ba36b0e4429f126ab7ca288','b3de1ba2adbda94b665a55c0967190267cee46658b5366e74fa1e0630498cdb1','656e827ea6ad6c9a79f2160564b9593243838da07118394457089324370f2bed')
BGS=('#12171c','#1b2229','#28333d','#e8eee6')
COLORS=('#e6e9ed','#eac88b')
LIGHT=('#18232b','#77521f')
def sha(raw):return hashlib.sha256(raw).hexdigest()
def render(raw,n):return cairosvg.svg2png(bytestring=raw,output_width=n,output_height=n)
def image(raw):return Image.open(io.BytesIO(raw)).convert('RGBA')
def arr(im):return np.asarray(im,dtype=float)
def premult(im):
    a=arr(im);return np.concatenate((a[:,:,:3]*a[:,:,3:4]/255,a[:,:,3:4]),axis=2)
def info(im):
    a=arr(im)[:,:,3]/255;m=a>.5;yy,xx=np.indices(a.shape);n=im.width
    return {'components':int(label(m,np.ones((3,3)))[1]),'holes':int(label(~m)[1]-1),'border_alpha':int(max(a[0].max(),a[-1].max(),a[:,0].max(),a[:,-1].max())*255),'area_viewbox':float(a.sum()*(24/n)**2),'centroid_x':float(((xx+.5)*a).sum()/a.sum()*24/n),'centroid_y':float(((yy+.5)*a).sum()/a.sum()*24/n),'symmetry_delta':float(np.abs(a-np.rot90(a)).mean()),'center_alpha':float(a[n//2-1:n//2+1,n//2-1:n//2+1].mean())}
def iou(a,b):
    a=arr(a)[:,:,3]>127;b=arr(b)[:,:,3]>127;return float(np.count_nonzero(a&b)/np.count_nonzero(a|b))
def contrast(f,b):
    def lum(h):
        x=np.array([int(h[i:i+2],16)/255 for i in (1,3,5)]);x=np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4);return float(x@np.array([.2126,.7152,.0722]))
    a,c=sorted([lum(f),lum(b)]);return (c+.05)/(a+.05)
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--peers',type=Path,default=ROOT.parent);a=p.parse_args();out=a.out;out.mkdir(parents=True,exist_ok=True)
    peers=[(a.peers/n).read_bytes() for n in PEERS];assert tuple(map(sha,peers))==PEER_SHA
    raw=svg();assert raw==(ROOT/'model.svg').read_bytes();el=ET.fromstring(raw);assert el.get('viewBox')=='0 0 24 24';assert len(list(el))==2
    assert all(e.tag.rsplit('}',1)[-1] in ('svg','path','circle') and all('href' not in k for k in e.attrib) for e in el.iter())
    for value in ('red','#fff','url(https://example.com)','"','123456',1):
        try:svg(False,value)
        except ValueError:pass
        else:raise AssertionError(value)
    for value in (0,1,'active',None):
        try:svg(value)
        except ValueError:pass
        else:raise AssertionError(value)
    report={'bytes':len(raw),'svg_sha256':sha(raw),'peer_sha256':dict(zip(PEERS,PEER_SHA)),'states':{},'contrast':{},'peer_comparison':{}}
    chrome=shutil.which('chromium') or shutil.which('chromium-browser');ink=shutil.which('inkscape');assert chrome and ink
    frames={}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chrome,args=['--no-sandbox']);page=browser.new_page(device_scale_factor=1)
        for active in (False,True):
            name='on' if active else 'off';data=svg(active);(out/f'{name}.svg').write_bytes(data);report['states'][name]={}
            for n in SIZES:
                c=render(data,n);assert c==render(data,n);im=image(c);frames[name,n]=im
                page.set_viewport_size({'width':n,'height':n});page.set_content(f'<style>html,body{{margin:0}}svg{{display:block;width:{n}px;height:{n}px}}</style>'+data.decode());b=page.screenshot(omit_background=True);assert b==page.screenshot(omit_background=True)
                path=out/f'{name}-inkscape-{n}.png';subprocess.run([ink,str(out/f'{name}.svg'),'--export-type=png',f'--export-filename={path}',f'--export-width={n}',f'--export-height={n}'],check=True,capture_output=True);k=path.read_bytes()
                r=info(im);assert r['components']==5 and r['holes']==0 and r['border_alpha']==0 and abs(r['centroid_x']-12)<.2 and abs(r['centroid_y']-12)<.2 and r['symmetry_delta']<.02 and r['center_alpha']>.7,(name,n,r)
                row={**r,'cairo_sha256':sha(c),'chromium_sha256':sha(b),'inkscape_sha256':sha(k)}
                for renderer,data2 in [('chromium',b),('inkscape',k)]:
                    other=image(data2);assert other.size==(n,n);q=info(other);delta=float(np.abs(premult(im)-premult(other)).mean());overlap=iou(im,other)
                    assert delta<4 and overlap>.8 and q['components']==5 and q['holes']==0 and q['border_alpha']==0,(name,n,renderer,delta,overlap,q)
                    row[renderer]={'mean_premult_delta':delta,'silhouette_iou':overlap}
                for tint in ('#18232b','#ffffff','#9caab6'):
                    assert np.array_equal(arr(image(render(svg(active,tint),n)))[:,:,3],arr(im)[:,:,3])
                if active:
                    assert np.array_equal(arr(im)[:,:,3],arr(frames['off',n])[:,:,3])
                else:
                    comparisons={}
                    for ppath,peer in zip(PEERS,peers):
                        pi=image(render(peer,n));overlap=iou(im,pi);ratio=r['area_viewbox']/info(pi)['area_viewbox'];assert overlap<.65 and .60<ratio<1.6,(n,ppath,overlap,ratio);comparisons[ppath]={'iou':overlap,'coverage_ratio':ratio}
                    report['peer_comparison'][str(n)]=comparisons
                report['states'][name][str(n)]=row;(out/f'{name}-{n}.png').write_bytes(c)
        browser.close()
    for bg in BGS:
        report['contrast'][bg]=[contrast(c,bg) for c in (LIGHT if bg==BGS[-1] else COLORS)];assert min(report['contrast'][bg])>4.5
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
    sheet=Image.new('RGB',(960,440),'#1b2229');d=ImageDraw.Draw(sheet)
    for i,(name,src) in enumerate((('Source', (ROOT/'initial.svg').read_bytes()),('Candidate',(ROOT/'candidate.svg').read_bytes()),('Final off',svg(False)),('Final on',svg(True)))):
        y=i*110;d.text((12,y+4),name,fill='white',font=font)
        for j,n in enumerate((12,16,20,24,32,48,80)):
            im=image(render(src,n));x=175+j*110;sheet.paste(im,(x+(80-n)//2,y+20+(80-n)//2),im);d.text((x+22,y+4),str(n),fill='#aab4bf',font=font)
    sheet.save(out/'before-after.png')
    sheet=Image.new('RGB',(820,512),'#12171c');d=ImageDraw.Draw(sheet)
    for i,bg in enumerate(BGS):
        y=i*128;d.rectangle((0,y,819,y+127),fill=bg);fg=LIGHT[0] if i==3 else COLORS[0];d.text((12,y+8),bg,fill=fg,font=font)
        for j,n in enumerate((12,16,20,24,32,48)):
            x=120+j*110;d.text((x+12,y+8),str(n),fill=fg,font=font)
            for k in range(2):
                im=image(render(svg(bool(k),LIGHT[k] if i==3 else None),n));sheet.paste(im,(x+(64-n)//2,y+28+k*46+(46-n)//2),im)
    sheet.save(out/'backgrounds.png')
    sheet=Image.new('RGB',(1080,350),'#12171c');d=ImageDraw.Draw(sheet)
    names=('Пауза','Продолжить','Скорость ×2','Камера','Прицел','Авто выкл','Авто вкл')
    for i,n in enumerate((16,20,32)):
        y=20+i*110;d.text((12,y+27),f'{n}px',fill='#9caab6',font=font)
        for j,(name,src) in enumerate(zip(names,peers+[svg(False),svg(True)])):
            x=68+j*144;d.rectangle((x,y,x+137,y+86),fill='#1b2229');im=image(render(src,n));sheet.paste(im,(x+(137-n)//2,y+12),im);d.text((x+9,y+57),name,fill='#e6e9ed',font=font)
    sheet.save(out/'hud-context.png')
    report['review_sha256']={name:sha((out/name).read_bytes()) for name in ('before-after.png','backgrounds.png','hud-context.png')};(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({'bytes':report['bytes'],'svg_sha256':report['svg_sha256'],'max_delta':max(x[r]['mean_premult_delta'] for state in report['states'].values() for x in state.values() for r in ('chromium','inkscape')),'min_iou':min(x[r]['silhouette_iou'] for state in report['states'].values() for x in state.values() for r in ('chromium','inkscape')),'max_peer_iou':max(x['iou'] for row in report['peer_comparison'].values() for x in row.values()),'min_contrast':min(v for row in report['contrast'].values() for v in row),'review_sha256':report['review_sha256']},indent=2))
if __name__=='__main__':main()
