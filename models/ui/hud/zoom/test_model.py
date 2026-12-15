"""R019 zoom pair: cross-renderer, topology, state separation and family QA."""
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
PEERS=('pause/pause.svg','pause/play.svg','speed/model.svg','pan/pan.svg','pan/aim.svg','auto/model.svg')
HASHES=('ce348ca5e95886d9e5ea71e160ab9f93a298fa41e66a84c4ec2ea5201fb63adc','1b32c2d19f7fbafb7cdc08aa82046b7d064e556b57684ca23d303eec18393cac','5d500bfd5e73a1efb8c5a311756c517524f46c806ba36b0e4429f126ab7ca288','b3de1ba2adbda94b665a55c0967190267cee46658b5366e74fa1e0630498cdb1','656e827ea6ad6c9a79f2160564b9593243838da07118394457089324370f2bed','619496f215414be9620c50c59edb7c83225154ffd58c245b36737f9782795151')
BGS=('#12171c','#1b2229','#28333d','#e8eee6')
def sha(x):return hashlib.sha256(x).hexdigest()
def render(x,n):return cairosvg.svg2png(bytestring=x,output_width=n,output_height=n)
def img(x):return Image.open(io.BytesIO(x)).convert('RGBA')
def arr(im):return np.asarray(im,dtype=float)
def pm(im):
    a=arr(im);return np.concatenate((a[:,:,:3]*a[:,:,3:4]/255,a[:,:,3:4]),axis=2)
def mask(im):return arr(im)[:,:,3]>127
def iou(a,b):
    a=mask(a);b=mask(b);return float(np.count_nonzero(a&b)/np.count_nonzero(a|b))
def stats(im):
    a=arr(im)[:,:,3]/255;m=a>.5; yy,xx=np.indices(a.shape);n=im.width
    return {'components':int(label(m,np.ones((3,3)))[1]),'holes':int(label(~m)[1]-1),'border_alpha':int(max(a[0].max(),a[-1].max(),a[:,0].max(),a[:,-1].max())*255),'area_viewbox':float(a.sum()*(24/n)**2),'centroid_x':float(((xx+.5)*a).sum()/a.sum()*24/n),'centroid_y':float(((yy+.5)*a).sum()/a.sum()*24/n)}
def contrast(f,b):
    def lum(h):
        x=np.array([int(h[i:i+2],16)/255 for i in (1,3,5)]);x=np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4);return float(x@np.array([.2126,.7152,.0722]))
    a,c=sorted([lum(f),lum(b)]);return (c+.05)/(a+.05)
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--peers',type=Path,default=ROOT.parent);a=p.parse_args();out=a.out;out.mkdir(parents=True,exist_ok=True)
    peers=[(a.peers/n).read_bytes() for n in PEERS];assert tuple(map(sha,peers))==HASHES
    report={'states':{},'contrast':{},'peer_sha256':dict(zip(PEERS,HASHES)),'pair':{}};frames={}
    for direction in ('in','out'):
        raw=svg(direction);assert raw==(ROOT/('zoom'+direction+'.svg')).read_bytes();el=ET.fromstring(raw);assert el.get('viewBox')=='0 0 24 24' and el.get('aria-label')=='Zoom '+direction
        assert all(e.tag.rsplit('}',1)[-1] in ('svg','circle','path') and all('href' not in k for k in e.attrib) for e in el.iter());assert len(list(el))==3
        report['states'][direction]={'bytes':len(raw),'sha256':sha(raw),'sizes':{}}
    assert svg('in').replace(b'Zoom in',b'Zoom out').replace(b'M10.5 7.2V13.8',b'')==svg('out')
    for x in ('red','#fff','url(https://example.com)','',1):
        try:svg('in',x)
        except ValueError:pass
        else:raise AssertionError(x)
    for x in ('plus','',None,1):
        try:svg(x)
        except ValueError:pass
        else:raise AssertionError(x)
    chrome=shutil.which('chromium');ink=shutil.which('inkscape');assert chrome and ink
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=chrome,args=['--no-sandbox']);page=browser.new_page(device_scale_factor=1)
        for direction in ('in','out'):
            raw=svg(direction);name='zoom'+direction
            for n in SIZES:
                c=render(raw,n);assert c==render(raw,n);im=img(c);frames[direction,n]=im
                page.set_viewport_size({'width':n,'height':n});page.set_content(f'<style>html,body{{margin:0}}svg{{display:block;width:{n}px;height:{n}px}}</style>'+raw.decode());b=page.screenshot(omit_background=True);assert b==page.screenshot(omit_background=True)
                path=out/f'{name}-inkscape-{n}.png';subprocess.run([ink,str(ROOT/(name+'.svg')),'--export-type=png',f'--export-filename={path}',f'--export-width={n}',f'--export-height={n}'],check=True,capture_output=True);k=path.read_bytes()
                r=stats(im);assert r['components']==2 and r['holes']==1 and r['border_alpha']==0 and abs(r['centroid_x']-12)<1.2 and abs(r['centroid_y']-12)<1.2,(direction,n,r)
                row={**r,'cairo_sha256':sha(c),'chromium_sha256':sha(b),'inkscape_sha256':sha(k)}
                for renderer,data in [('chromium',b),('inkscape',k)]:
                    other=img(data);assert other.size==(n,n);q=stats(other);delta=float(np.abs(pm(im)-pm(other)).mean());overlap=iou(im,other)
                    assert delta<(6 if n==12 else 5.1 if n<=20 else 4) and overlap>.8 and q['components']==2 and q['holes']==1 and q['border_alpha']==0,(direction,n,renderer,delta,overlap,q)
                    row[renderer]={'mean_premult_delta':delta,'silhouette_iou':overlap}
                for tint in ('#18232b','#ffffff','#9caab6'):
                    assert np.array_equal(arr(img(render(svg(direction,tint),n)))[:,:,3],arr(im)[:,:,3])
                row['peers']={}
                for pn,peer in zip(PEERS,peers):
                    pi=img(render(peer,n));overlap=iou(im,pi);ratio=r['area_viewbox']/stats(pi)['area_viewbox'];assert overlap<.65 and .60<ratio<1.6,(direction,n,pn,overlap,ratio);row['peers'][pn]={'iou':overlap,'coverage_ratio':ratio}
                report['states'][direction]['sizes'][str(n)]=row;(out/f'{name}-{n}.png').write_bytes(c)
        browser.close()
    for n in SIZES:
        plus=arr(frames['in',n])[:,:,3];minus=arr(frames['out',n])[:,:,3];diff=plus-minus;assert diff.min()>=0 and diff.max()>127 and np.count_nonzero(diff>127)>=2,(n,diff.max())
        # Every changed pixel is confined to the interior vertical sign, not the lens or handle.
        yy,xx=np.indices(diff.shape);inside=(abs((xx+.5)*24/n-10.5)<=1.05+24/n)&(abs((yy+.5)*24/n-10.5)<=4.35+24/n);assert np.all(diff[~inside]==0)
        report['pair'][str(n)]={'iou':iou(frames['in',n],frames['out',n]),'different_pixels':int(np.count_nonzero(diff>127)),'area_ratio':float(minus.sum()/plus.sum())}
    for bg in BGS:
        report['contrast'][bg]=contrast('#18232b' if bg==BGS[-1] else '#e6e9ed',bg);assert report['contrast'][bg]>4.5
    f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
    sheet=Image.new('RGB',(960,440),'#1b2229');d=ImageDraw.Draw(sheet)
    for i,(name,raw) in enumerate((('Source +',(ROOT/'initial-in.svg').read_bytes()),('Final +',svg('in')),('Source -',(ROOT/'initial-out.svg').read_bytes()),('Final -',svg('out')))):
        y=i*110;d.text((12,y+4),name,fill='white',font=f)
        for j,n in enumerate((12,16,20,24,32,48,80)):
            x=175+j*110;im=img(render(raw,n));sheet.paste(im,(x+(80-n)//2,y+20+(80-n)//2),im);d.text((x+22,y+4),str(n),fill='#aab4bf',font=f)
    sheet.save(out/'before-after.png')
    sheet=Image.new('RGB',(820,512),'#12171c');d=ImageDraw.Draw(sheet)
    for i,bg in enumerate(BGS):
        y=i*128;d.rectangle((0,y,819,y+127),fill=bg);fg='#18232b' if i==3 else '#e6e9ed';d.text((12,y+8),bg,fill=fg,font=f)
        for j,n in enumerate(SIZES[:-1]):
            x=120+j*110;d.text((x+12,y+8),str(n),fill=fg,font=f)
            for k,di in enumerate(('in','out')):
                im=img(render(svg(di,fg),n));sheet.paste(im,(x+(64-n)//2,y+28+k*46+(46-n)//2),im)
    sheet.save(out/'backgrounds.png')
    sheet=Image.new('RGB',(1120,350),'#12171c');d=ImageDraw.Draw(sheet)
    for i,n in enumerate((16,20,32)):
        y=20+i*110;d.text((12,y+27),f'{n}px',fill='#9caab6',font=f)
        for j,(name,raw) in enumerate(zip(('Пауза','Продолжить','Скорость','Камера','Прицел','Авто','Ближе','Дальше'),peers+[svg('in'),svg('out')])):
            x=68+j*130;d.rectangle((x,y,x+124,y+86),fill='#1b2229');im=img(render(raw,n));sheet.paste(im,(x+(124-n)//2,y+12),im);d.text((x+9,y+57),name,fill='#e6e9ed',font=f)
    sheet.save(out/'hud-context.png')
    report['review_sha256']={name:sha((out/name).read_bytes()) for name in ('before-after.png','backgrounds.png','hud-context.png')};(out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({'states':{k:{'bytes':s['bytes'],'sha256':s['sha256']} for k,s in report['states'].items()},'max_delta':max(x[r]['mean_premult_delta'] for state in report['states'].values() for x in state['sizes'].values() for r in ('chromium','inkscape')),'min_iou':min(x[r]['silhouette_iou'] for state in report['states'].values() for x in state['sizes'].values() for r in ('chromium','inkscape')),'max_peer_iou':max(p['iou'] for state in report['states'].values() for x in state['sizes'].values() for p in x['peers'].values()),'pair':report['pair'],'review_sha256':report['review_sha256']},indent=2))
if __name__=='__main__':main()
