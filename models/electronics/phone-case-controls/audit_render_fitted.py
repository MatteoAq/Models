"""Matched imported GLB ray comparisons for R012 assemblies; resume existing images."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import sys
sys.path.append(str(Path(__file__).parent.parent/'phone-case'))
import preview
import model_v2 as v


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--profile',choices=v.PRESETS,required=True);p.add_argument('--finish',choices=v.MATERIALS,required=True);p.add_argument('--views',nargs='+',choices=['rear','front','front-off','side','camera','port','lip','power','volume','mute'],required=True);p.add_argument('--exports',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--size',type=int,nargs=2,default=(320,400));p.add_argument('--neutral',action='store_true');p.add_argument('--empty',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    prof=v.PRESETS[a.profile];y=prof.height/2
    views={
        'rear':((.38,.16,1),(0,0,0),185,'on'),
        'front':((.30,.16,-1),(0,0,0),185,'on'),
        'front-off':((.30,.16,-1),(0,0,0),185,'off'),
        'side':((1,.12,.10),(0,0,0),185,'on'),
        'camera':((.32,.23,1),(prof.camera_x,prof.camera_y,5),48,'on'),
        'port':((.22,-1,.31),(0,-y-1.5,0),53,'on'),
        'power':((-1,.08,.28),(-prof.width/2-2, next(d.center for d in v.DETAILS[a.profile] if d.name=='power'),0),29,'on'),
        'volume':((1,.08,.25),(prof.width/2+2, next(d.center for d in v.DETAILS[a.profile] if d.name=='volume up')-7,0),37,'on'),
        'mute':((1,.08,.30),(prof.width/2+2, next(d.center for d in v.DETAILS[a.profile] if d.name=='mute'),0),22,'on'),
        'lip':((.35,.65,-1),(0,y-3,-3.9),38,'on'),
    }
    for name in a.views:
        view,target,scale,state=views[name];ims=[]
        k=f'{a.profile}_{a.finish}_' + ('empty' if a.empty else f'fitted-{state}');prefix=f'{a.profile}_{a.finish}_{name}_{a.size[0]}x{a.size[1]}' + ('_neutral' if a.neutral else '') + ('_empty' if a.empty else '')
        for label in ('historical','dense','optimized'):
            path=a.out/f'{prefix}_{label}.png'
            im=None
            if path.exists():
                try:
                    with Image.open(path) as cached:im=cached.convert('RGB')
                    if im.size!=tuple(a.size):im=None
                except (OSError,ValueError):im=None
            if im is None:
                im=preview.render(a.exports/label/(k+'.glb'),view,target,scale,size=tuple(a.size),pattern=a.finish!='graphite' and not a.neutral)
                tmp=path.with_suffix('.partial.png');im.save(tmp);tmp.replace(path)
            ims.append(im)
        delta=np.abs(np.asarray(ims[1],int)-np.asarray(ims[2],int));print(prefix,'mean',float(delta.mean()),'fraction >10',float(np.mean(delta.max(axis=2)>10)),flush=True)
        w,h=ims[0].size;sheet=Image.new('RGB',(3*w,h+24),'#e7ebee');d=ImageDraw.Draw(sheet)
        for j,(im,label) in enumerate(zip(ims,('historical','dense','optimized'))):d.text((j*w+8,5),label,fill='#263340');sheet.paste(im,(j*w,24))
        path=a.out/f'{prefix}.png';tmp=path.with_suffix('.partial.png');sheet.save(tmp);tmp.replace(path)

if __name__=='__main__':main()
