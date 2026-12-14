"""Matched imported GLB ray comparisons for R011 assemblies; resume existing images."""
import argparse
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
import preview
import model_v2 as v


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--profile',choices=v.PRESETS,required=True);p.add_argument('--finish',choices=v.MATERIALS,required=True);p.add_argument('--views',nargs='+',choices=['rear','front','front-off','side','camera','port','lip'],required=True);p.add_argument('--exports',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--size',type=int,nargs=2,default=(320,400));p.add_argument('--neutral',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    prof=v.PRESETS[a.profile];y=prof.height/2
    views={
        'rear':((.38,.16,1),(0,0,0),185,'on'),
        'front':((.30,.16,-1),(0,0,0),185,'on'),
        'front-off':((.30,.16,-1),(0,0,0),185,'off'),
        'side':((1,.12,.10),(0,0,0),185,'on'),
        'camera':((.32,.23,1),(prof.camera_x,prof.camera_y,5),48,'on'),
        'port':((.22,-1,.31),(prof.bottom_x,-y-1.5,0),53,'on'),
        'lip':((.35,.65,-1),(0,y-3,-3.9),38,'on'),
    }
    for name in a.views:
        view,target,scale,state=views[name];ims=[]
        k=f'{a.profile}_{a.finish}_fitted-{state}';prefix=f'{a.profile}_{a.finish}_{name}_{a.size[0]}x{a.size[1]}' + ('_neutral' if a.neutral else '')
        for label in ('historical','dense','optimized'):
            path=a.out/f'{prefix}_{label}.png'
            if path.exists():im=Image.open(path).convert('RGB');assert im.size==tuple(a.size)
            else:im=preview.render(a.exports/label/(k+'.glb'),view,target,scale,size=tuple(a.size),pattern=a.finish!='graphite' and not a.neutral);im.save(path)
            ims.append(im)
        delta=np.abs(np.asarray(ims[1],int)-np.asarray(ims[2],int));print(prefix,'mean',float(delta.mean()),'fraction >10',float(np.mean(delta.max(axis=2)>10)),flush=True)
        w,h=ims[0].size;sheet=Image.new('RGB',(3*w,h+24),'#e7ebee');d=ImageDraw.Draw(sheet)
        for j,(im,label) in enumerate(zip(ims,('historical','dense','optimized'))):d.text((j*w+8,5),label,fill='#263340');sheet.paste(im,(j*w,24))
        sheet.save(a.out/f'{prefix}.png')

if __name__=='__main__':main()
