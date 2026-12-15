import argparse,hashlib,io,json,subprocess,tempfile
from pathlib import Path
import cairosvg,numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import label,binary_fill_holes
from playwright.sync_api import sync_playwright
from export import export

ROOT=Path(__file__).resolve().parent
SIZES=(12,16,20,24,32,64,256)
NEIGHBORS=('pause/pause.svg','pause/play.svg','speed/model.svg','pan/pan.svg','pan/aim.svg','auto/model.svg','zoom/zoomin.svg','zoom/zoomout.svg','repeat/model.svg','recall/model.svg','help/model.svg','research/model.svg','quests/model.svg','stats/model.svg','tools/model.svg')

def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def rgba(data):return np.array(Image.open(io.BytesIO(data)).convert('RGBA'))
def render_cairo(s,n):return rgba(cairosvg.svg2png(bytestring=s.encode(),output_width=n,output_height=n))
def render_ink(s,n):
    with tempfile.TemporaryDirectory() as d:
        f=Path(d)/'a.svg';o=Path(d)/'a.png';f.write_text(s)
        subprocess.run(['inkscape',str(f),f'--export-filename={o}',f'--export-width={n}',f'--export-height={n}'],check=True,capture_output=True)
        return rgba(o.read_bytes())
def render_chrome(page,s,n):
    page.set_viewport_size({'width':n,'height':n});page.set_content(f'<html><body style="margin:0;width:{n}px;height:{n}px;overflow:hidden"><div style="width:{n}px;height:{n}px">{s.replace("<svg ",f"<svg width=\"{n}\" height=\"{n}\" ",1)}</div></body></html>')
    return rgba(page.screenshot(omit_background=True, timeout=8000))
def mask(a):return a[:,:,3]>=128
def iou(a,b):
    a,b=mask(a),mask(b);return float((a&b).sum()/(a|b).sum())
def premul(a):
    a=a.astype(float);a[:,:,:3]*=a[:,:,3:4]/255;return a

def main(out):
    out.mkdir(parents=True,exist_ok=True);s=export();initial=(ROOT/'initial.svg').read_text();rows=[];images={}
    for c in ('red','#fff','123456','#12345g','#1234567','','#123456\n',' #123456','#123456;'):
        try:export(c)
        except ValueError:pass
        else:raise AssertionError(c)
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'],timeout=10000);page=b.new_page(device_scale_factor=1)
        engines={'cairo':render_cairo,'chromium':lambda s,n:render_chrome(page,s,n),'inkscape':render_ink}
        for n in SIZES:
            vals={}
            for k,fn in engines.items():
                a=fn(s,n);v=fn(export('#18232b'),n);m=mask(a)
                assert np.array_equal(a[:,:,3],v[:,:,3]),(n,k,'tint')
                assert not np.any(a[[0,-1],:,3]) and not np.any(a[:,[0,-1],3]),(n,k,'border')
                components=label(m,structure=np.ones((3,3)))[1];holes=label(binary_fill_holes(m)&~m)[1]
                assert components==3 and holes==0,(n,k,components,holes)
                if k!='inkscape':assert np.array_equal(a,fn(s,n))
                images[k,n]=a;vals[k]=a
            pairs=[(a,b) for i,a in enumerate(vals) for b in list(vals)[i+1:]]
            md=max(float(np.abs(premul(vals[a])-premul(vals[b])).mean()) for a,b in pairs)
            mi=min(iou(vals[a],vals[b]) for a,b in pairs)
            assert md<=6 and mi>=.82,(n,md,mi)
            rows.append({'size':n,'max_premultiplied_rgba_mae':round(md,6),'min_iou':round(mi,6),'components':3,'holes':0})
        b.close()
    neighbors={name:(ROOT.parent/name).read_text() for name in NEIGHBORS}
    assert {k:sha(v) for k,v in neighbors.items()}=={'pause/pause.svg': 'ce348ca5e95886d9e5ea71e160ab9f93a298fa41e66a84c4ec2ea5201fb63adc', 'pause/play.svg': '1b32c2d19f7fbafb7cdc08aa82046b7d064e556b57684ca23d303eec18393cac', 'speed/model.svg': '5d500bfd5e73a1efb8c5a311756c517524f46c806ba36b0e4429f126ab7ca288', 'pan/pan.svg': 'b3de1ba2adbda94b665a55c0967190267cee46658b5366e74fa1e0630498cdb1', 'pan/aim.svg': '656e827ea6ad6c9a79f2160564b9593243838da07118394457089324370f2bed', 'auto/model.svg': '619496f215414be9620c50c59edb7c83225154ffd58c245b36737f9782795151', 'zoom/zoomin.svg': '8c13c5e71771a96975a16a69d974def033ff57d4e6a5bd9c76e83d62bd7f5b20', 'zoom/zoomout.svg': '67b1e6abe62a10b92fa666251714daefd47c14cf258e09fa50618f33171bc892', 'repeat/model.svg': '7e577f00cba528f4f55d498d33cdd273da61b37bed68503f0897b1ecafee4b26', 'recall/model.svg':'de43f5ef119b97cd0778febed9abd29d6958a1609ca6f1a1efae149cef488c02', 'help/model.svg':'f47268ad77c473da18c1fa946abf7f26b7835b5bcb08be6a5890e55e8d3fb518', 'research/model.svg':'e22a95a8a0d78bfab79643173a24d239da60152ae5747bba28f82dcf48b911f2', 'quests/model.svg':'d91b074012cba7bf28aac8ab6c98ff98c5d2ffb6e0e65cc5b10b423ee9b3ee60', 'stats/model.svg':'e4b46e60f135f408ca488819bced0e57a3669f251352cedb49f3694dab24f6ce', 'tools/model.svg':'f15a88d000bdf81ba09fa5977a86e8d7ef1af8980334e99c5efe45ccaea8e397'}
    comparisons={name:{'sha256':sha(v),'iou_24':round(iou(render_cairo(s,24),render_cairo(v,24)),6)} for name,v in neighbors.items()}
    assert max(v['iou_24'] for v in comparisons.values())<.65
    report={'svg_bytes':len(s.encode()),'sha256':sha(s),'renders':21,'recolor_alpha_checks':21,'deterministic_repeats':14,'invalid_colors_rejected':9,'sizes':rows,'neighbors':comparisons,'max_mae':max(r['max_premultiplied_rgba_mae'] for r in rows),'min_iou':min(r['min_iou'] for r in rows)}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
    sheet=Image.new('RGB',(960,440),'#111820');d=ImageDraw.Draw(sheet)
    for row,(name,svg) in enumerate([('initial',initial),('final',s)]):
        y=24+row*200;d.text((12,y),name,font=font,fill='white')
        for col,n in enumerate(SIZES):
            x=105+col*119;img=Image.fromarray(render_cairo(svg,n));display=min(100,max(n,n*(5 if n<=20 else 3)));img=img.resize((display,display),Image.Resampling.NEAREST if n<=32 else Image.Resampling.LANCZOS);sheet.paste(img,(x,y+30),img);d.text((x,y+137),f'{n}px',font=font,fill='white')
    sheet.save(out/'before_after.png')
    sheet=Image.new('RGB',(1780,370),'#111820');d=ImageDraw.Draw(sheet)
    icons=list(neighbors.items())+[('menu',s)]
    for row,(bg,fg) in enumerate([('#111820',None),('#253543',None),('#e8edf0','#18232b'),('#07090d',None)]):
        y=row*90;d.rectangle((0,y,1780,y+89),fill=bg)
        for col,(name,svg) in enumerate(icons):
            x=20+col*109;v=svg if fg is None else svg.replace('#e6e9ed',fg).replace('#eac88b',fg)
            for off,n in [(0,16),(24,24),(57,32)]:
                img=Image.fromarray(render_cairo(v,n));sheet.paste(img,(x+off,y+18),img)
            d.text((x,y+56),(name.split('/')[0] if name.endswith('/model.svg') else name.split('/')[-1].split('.')[0]),font=font,fill=fg or '#b5c1cf')
    sheet.save(out/'family.png')
    print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));main(p.parse_args().out)
