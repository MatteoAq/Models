"""Raster QA: 3 independent renderers, 7 sizes, tint and family checks."""
import argparse, hashlib, io, json, os, shutil, subprocess, tempfile
from pathlib import Path
import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import label, binary_fill_holes
from playwright.sync_api import sync_playwright
from export import svg

ROOT=Path(__file__).resolve().parent
SIZES=(12,16,20,24,32,48,256)
PEERS={'pause/pause.svg':'ce348ca5e95886d9e5ea71e160ab9f93a298fa41e66a84c4ec2ea5201fb63adc','pause/play.svg':'1b32c2d19f7fbafb7cdc08aa82046b7d064e556b57684ca23d303eec18393cac','speed/model.svg':'5d500bfd5e73a1efb8c5a311756c517524f46c806ba36b0e4429f126ab7ca288','pan/pan.svg':'b3de1ba2adbda94b665a55c0967190267cee46658b5366e74fa1e0630498cdb1','pan/aim.svg':'656e827ea6ad6c9a79f2160564b9593243838da07118394457089324370f2bed','auto/model.svg':'619496f215414be9620c50c59edb7c83225154ffd58c245b36737f9782795151','zoom/zoomin.svg':'8c13c5e71771a96975a16a69d974def033ff57d4e6a5bd9c76e83d62bd7f5b20','zoom/zoomout.svg':'67b1e6abe62a10b92fa666251714daefd47c14cf258e09fa50618f33171bc892'}
COLORS=('#18232b','#eac88b')
ENGINES=('cairo','chromium','inkscape')
def sha(b): return hashlib.sha256(b).hexdigest()
def rgba(data): return Image.open(io.BytesIO(data)).convert('RGBA')
def mask(im): return np.asarray(im)[:,:,3]>=128
def iou(a,b): return float((a&b).sum()/(a|b).sum())
def prem(im):
    a=np.asarray(im).astype(float); a[:,:,:3]*=a[:,:,3:]/255; return a

def render(raw,n,engine,page,tmp):
    if engine=='cairo': return rgba(cairosvg.svg2png(bytestring=raw,output_width=n,output_height=n))
    if engine=='chromium':
        page.set_viewport_size({'width':n,'height':n}); page.set_content('<style>html,body{margin:0;background:transparent}svg{display:block;width:100vw;height:100vh}</style>'+raw.decode());return rgba(page.screenshot(omit_background=True,animations='disabled'))
    src=tmp/'temp.svg'; dst=tmp/'temp.png'; src.write_bytes(raw)
    subprocess.run(['inkscape',str(src),f'--export-width={n}',f'--export-height={n}',f'--export-filename={dst}'],check=True,capture_output=True)
    return rgba(dst.read_bytes())

def contrast(f,b):
    def lum(h):
        v=[int(h[i:i+2],16)/255 for i in (1,3,5)];v=[x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in v];return sum(x*y for x,y in zip(v,(.2126,.7152,.0722)))
    a,b=sorted((lum(f),lum(b)));return (b+.05)/(a+.05)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);p.add_argument('--peers',type=Path,default=ROOT.parent);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    peer={k:(a.peers/k).read_bytes() for k in PEERS}; assert all(sha(peer[k])==v for k,v in PEERS.items())
    assert svg()==(ROOT/'model.svg').read_bytes(); assert svg()==svg()
    invalid=0
    for value in ('red','#fff','#00000000','000000','url(#x)','#gh0000','',42,None):
        if value is None: continue
        try: svg(value)
        except ValueError: invalid+=1
        else: raise AssertionError(value)
    report={'id':'R019/repeat','sizes_px':list(SIZES),'renderer_checks':0,'tint_alpha_checks':0,'determinism_checks':0,'invalid_parameter_checks':invalid,'rows':[],'peer_sha256':PEERS}
    images={};max_delta=0;min_iou=1; max_peer=0;ratios=[]
    with tempfile.TemporaryDirectory() as t,sync_playwright() as pw:
        tmp=Path(t);browser=pw.chromium.launch(executable_path=shutil.which('chromium') or os.environ.get('CHROMIUM_PATH'),args=['--no-sandbox']);page=browser.new_page(device_scale_factor=1)
        for n in SIZES:
            ims={}
            for e in ENGINES:
                im=render(svg(),n,e,page,tmp);ims[e]=im;images[n,e]=im;report['renderer_checks']+=1
                m=mask(im);alpha=np.asarray(im)[:,:,3];components=label(m,structure=np.ones((3,3)))[1];holes=label(binary_fill_holes(m)&~m)[1];border=int(max(alpha[0].max(),alpha[-1].max(),alpha[:,0].max(),alpha[:,-1].max()))
                assert components==1 and holes==0 and border<=8,(n,e,components,holes,border)
                report['rows'].append({'size':n,'engine':e,'components':components,'holes':holes,'border_alpha':border})
                if e!='inkscape':
                    assert im.tobytes()==render(svg(),n,e,page,tmp).tobytes();report['determinism_checks']+=1
                for color in COLORS:
                    other=render(svg(color),n,e,page,tmp);assert np.array_equal(alpha,np.asarray(other)[:,:,3]),(n,e,color);report['tint_alpha_checks']+=1
            for i,e in enumerate(ENGINES):
                for f in ENGINES[i+1:]:
                    d=float(np.abs(prem(ims[e])-prem(ims[f])).mean());v=iou(mask(ims[e]),mask(ims[f]));max_delta=max(max_delta,d);min_iou=min(min_iou,v);report['rows'].append({'size':n,'pair':[e,f],'premult_delta':d,'iou':v});assert d<=6 and v>=.80,(n,e,f,d,v)
        browser.close()
    report['max_premult_delta']=max_delta;report['min_cross_renderer_iou']=min_iou
    for n in (16,20,32,48):
        im=images[n,'cairo'];ma=mask(im)
        for k,b in peer.items():
            other=rgba(cairosvg.svg2png(bytestring=b,output_width=n,output_height=n));v=iou(ma,mask(other));max_peer=max(max_peer,v);ratios.append(float(np.asarray(im)[:,:,3].sum()/np.asarray(other)[:,:,3].sum()))
    report['max_peer_iou']=max_peer;report['peer_coverage_ratio_range']=[min(ratios),max(ratios)]
    report['contrast']={b:contrast('#18232b' if b=='#e8eee6' else '#e6e9ed',b) for b in ('#12171c','#1b2229','#28333d','#e8eee6')};assert min(report['contrast'].values())>=4.5
    font=ImageFont.truetype('DejaVuSans.ttf',14)
    def icon(b,n):return rgba(cairosvg.svg2png(bytestring=b,output_width=n,output_height=n))
    def paste(c,im,x,y):c.paste(im,(x,y),im)
    initial=(ROOT/'initial-model.svg').read_bytes()
    sheet=Image.new('RGB',(800,240),'#1b2229');d=ImageDraw.Draw(sheet)
    for i,(name,raw) in enumerate((('Initial',initial),('Final',svg()))):
        d.text((10,20+i*110),name,font=font,fill='white')
        for x,n in zip((90,155,225,300,390,490,630),(12,16,20,24,32,48,96)):
            d.text((x,4+i*110),str(n),font=font,fill='#aeb8c2');paste(sheet,icon(raw,n),x,20+i*110)
    sheet.save(a.out/'before-after.png')
    sheet=Image.new('RGB',(650,224),'#101318');d=ImageDraw.Draw(sheet)
    for j,bg in enumerate(report['contrast']):
        fg='#18232b' if bg=='#e8eee6' else '#e6e9ed';d.rectangle((0,j*56,650,j*56+55),fill=bg);d.text((12,j*56+17),bg,font=font,fill=fg)
        for x,n in zip((150,220,290,370,470),(12,16,20,32,48)):paste(sheet,icon(svg(fg),n),x,j*56+(56-n)//2)
    sheet.save(a.out/'backgrounds.png')
    sheet=Image.new('RGB',(760,260),'#12171c');d=ImageDraw.Draw(sheet)
    for j,n in enumerate((16,20,32)):
        d.text((12,22+j*85),str(n)+' px',font=font,fill='#aeb8c2')
        for i,(k,b) in enumerate(list(peer.items())+[('repeat/model.svg',svg())]):
            x=90+i*72;y=12+j*85;d.rounded_rectangle((x,y,x+62,y+58),radius=6,fill='#28333d' if i==8 else '#1b2229');paste(sheet,icon(b,n),x+(62-n)//2,y+(44-n)//2);d.text((x+4,y+43),k.split('/')[0][:7],font=font,fill='#aeb8c2')
    sheet.save(a.out/'hud-context.png')
    report['review_sha256']={k:sha((a.out/k).read_bytes()) for k in ('before-after.png','backgrounds.png','hud-context.png')};report['svg_sha256']=sha(svg());report['svg_bytes']=len(svg());(a.out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
