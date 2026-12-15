"""Reproduce R019 cross-family visual and mask audit (CairoSVG)."""
import argparse, hashlib, io, itertools, json
from pathlib import Path
import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageFont
ROOT=Path(__file__).resolve().parent
FILES=('pause/pause.svg','pause/play.svg','speed/model.svg','pan/pan.svg','pan/aim.svg','auto/model.svg','zoom/zoomin.svg','zoom/zoomout.svg','repeat/model.svg','recall/model.svg','help/model.svg','research/model.svg','quests/model.svg','stats/model.svg','tools/model.svg','menu/model.svg')
NAMES=('pause','play','speed','pan','aim','auto-off','zoom+','zoom-','repeat','recall','help','research','quests','stats','tools','menu')
SIZES=(12,16,20,24,32,64)
def render(s,n):
 return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s,output_width=n,output_height=n))).convert('RGBA')
def run(out):
 out.mkdir(parents=True,exist_ok=True)
 src={name:(ROOT/f).read_bytes() for name,f in zip(NAMES,FILES)}
 src['auto-on']=src['auto-off'].replace(b'#e6e9ed',b'#eac88b')
 masks={};rows=[]
 for n in SIZES:
  for name,s in src.items():
   a=np.array(render(s,n))[:,:,3];assert a.max()>=128;assert not a[[0,-1],:].any() and not a[:,[0,-1]].any(),(name,n);masks[name,n]=a>=128
  assert np.array_equal(np.array(render(src['auto-off'],n))[:,:,3],np.array(render(src['auto-on'],n))[:,:,3])
  pairs=[]
  for a,b in itertools.combinations(NAMES,2):
   if {a,b} in ({'pause','play'},{'pan','aim'},{'zoom+','zoom-'}):continue
   m,k=masks[a,n],masks[b,n];pairs.append((float((m&k).sum()/(m|k).sum()),a,b))
  v,a,b=max(pairs);rows.append({'size':n,'pairs':len(pairs),'max_cross_family_iou':round(v,6),'pair':[a,b]})
  if n==24:assert v<.65,(n,a,b,v)
 report={'families':13,'canonical_svgs':len(FILES),'visual_states':len(src),'sizes':rows,'renders':len(src)*len(SIZES),'auto_alpha_checks':len(SIZES),'svg_bytes':sum(len(src[k]) for k in NAMES),'git_blobs':{f:hashlib.sha1(b'blob '+str(len(src[k])).encode()+b'\0'+src[k]).hexdigest() for k,f in zip(NAMES,FILES)}}
 (out/'family_report.json').write_text(json.dumps(report,indent=2)+'\n')
 font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
 order=list(NAMES);order.insert(6,'auto-on');width=17*88+100
 sheet=Image.new('RGB',(width,5*100),'#111820');d=ImageDraw.Draw(sheet)
 for i,(bg,fg) in enumerate([('#111820',None),('#253543',None),('#e8edf0','#18232b'),('#07090d',None),('#111820',None)]):
  y=i*100;d.rectangle((0,y,width,y+99),fill=bg);d.text((8,y+12),'12 px' if i==4 else '16 / 24 / 32',font=font,fill=fg or '#b5c1cf')
  for j,name in enumerate(order):
   x=100+j*88;s=src[name];s=s if not fg else s.replace(b'#e6e9ed',fg.encode()).replace(b'#eac88b',fg.encode())
   for off,n in ([(0,12),(20,12)] if i==4 else [(0,16),(20,24),(48,32)]):
    im=render(s,n)
    if i==4 and off==20:im=im.resize((48,48),Image.Resampling.NEAREST)
    sheet.paste(im,(x+off,y+18),im)
   d.text((x,y+72),name,font=font,fill=fg or '#b5c1cf')
 sheet.save(out/'all_states.png');print(json.dumps(report))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));run(p.parse_args().out)
