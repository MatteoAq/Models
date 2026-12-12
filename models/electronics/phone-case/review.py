"""Reproducible contact sheets from the tested GLBs, not the source scene."""
import argparse,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
from preview import render


def sheet(entries,root,out,columns,width=400,height=520):
    rows=(len(entries)+columns-1)//columns
    im=Image.new('RGB',(width*columns,(height+32)*rows),'#edf0f2');dr=ImageDraw.Draw(im)
    for i,(label,name,view,target,scale,pattern) in enumerate(entries):
        source=root/(name+'.glb');key=hashlib.sha256(source.read_bytes()+Path(__file__).read_bytes()+Path(__file__).with_name('preview.py').read_bytes()+repr((view,target,scale,width,height,pattern)).encode()).hexdigest()[:20]
        cache=out.parent/'preview-cache';cache.mkdir(exist_ok=True);path=cache/(key+'.png')
        if path.exists():pic=Image.open(path).convert('RGB')
        else:pic=render(source,view,target,scale,(width,height),pattern);pic.save(path)
        x=i%columns*width;y=i//columns*(height+32);im.paste(pic,(x,y+32));dr.text((x+14,y+11),label,fill='#233140');print(label,flush=True)
    im.save(out)


def main(root,out,mode):
    root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    if mode=='finishes':
        e=[]
        for kind,view,pattern in [('empty',(-.35,.15,-1),True),('fitted-on',(.36,.16,1),False)]:
            for f in ('clear','smoke','frost','graphite'):
                e.append((f.upper()+' / '+kind.upper(),'iphone-15_'+f+'_'+kind,view,(0,0,0),180,pattern))
        sheet(e,root,out/'finishes.png',4)
    elif mode=='inspection':
        e=[('EMPTY / REAR','iphone-15_clear_empty',(.35,.15,1),(0,0,0),180,True),
           ('EMPTY / INSIDE','iphone-15_clear_empty',(-.4,.15,-1),(0,0,0),180,True),
           ('FITTED / FRONT','iphone-15_clear_fitted-on',(-.35,.13,-1),(0,0,0),180,False),
           ('FITTED / SIDE','iphone-15_clear_fitted-on',(1,.12,.13),(0,0,0),180,False),
           ('CAMERA COLLAR','iphone-15_clear_fitted-on',(-.5,.4,1),(-17,55,3),75,False),
           ('OPAQUE / INSIDE','iphone-15_graphite_empty',(-.5,.15,-1),(0,0,0),180,False)]
        sheet(e,root,out/'inspection.png',3)
        render(root/'iphone-15_graphite_fitted-on.glb',(0,-1,.12),(0,-74,0),75,(800,400)).save(out/'bottom.png')
    else:
        e=[]
        for direction,view in [('REAR',(.35,.14,1)),('FRONT',(-.35,.14,-1))]:
            for p in ['iphone-15','iphone-15-plus']:
                e.append((p.upper()+' / '+direction,p+'_clear_fitted-on',view,(0,0,0),190,False))
        sheet(e,root,out/'comparison.png',2)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('variants',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--mode',choices=['finishes','inspection','comparison'],required=True);a=p.parse_args();main(a.variants,a.out,a.mode)
