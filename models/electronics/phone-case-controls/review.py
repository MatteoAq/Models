"""Render inspected GLB geometry with R011 dielectric preview, no external assets."""
import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent.parent/'phone-case'))
from review import sheet

def main(root,out,mode):
    root=Path(root);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    if mode=='details':
        e=[]
        for n,cy,by,h in [('iphone-15',27,20,73.8),('iphone-15-plus',35,28,80.445)]:
            e.extend([(n+' / VOLUME + MUTE',n+'_graphite_fitted-on',(1,.10,-.18),(36,cy,0),58,False),
                      (n+' / POWER',n+'_graphite_fitted-on',(-1,.10,.18),(-36,by,0),58,False),
                      (n+' / PORTS',n+'_graphite_fitted-on',(0,-1,.17),(0,-h,0),43,False)])
        sheet(e,root,out/'details.png',3,450,360)
    elif mode=='inspection':
        e=[('CLEAR / REAR','iphone-15_clear_fitted-on',(.38,.15,1),(0,0,0),180,False),
           ('CLEAR / FRONT','iphone-15_clear_fitted-on',(-.38,.13,-1),(0,0,0),180,False),
           ('EMPTY / INSIDE','iphone-15_graphite_empty',(.6,.18,-1),(0,0,0),180,False),
           ('PLUS / REAR','iphone-15-plus_graphite_fitted-on',(-.4,.15,1),(0,0,0),180,False),
           ('PLUS / FRONT','iphone-15-plus_graphite_fitted-on',(.4,.13,-1),(0,0,0),180,False),
           ('CLEAR / EMPTY','iphone-15-plus_clear_empty',(-.35,.15,-1),(0,0,0),180,True)]
        sheet(e,root,out/'inspection.png',3,340,440)
    else:
        e=[(f.upper(),f'iphone-15_{f}_fitted-on',(.4,.15,1),(0,0,0),180,False) for f in ('clear','smoke','frost','graphite')]
        sheet(e,root,out/'finishes.png',4,300,400)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('variants',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--mode',choices=['details','inspection','finishes'],required=True);a=p.parse_args();main(a.variants,a.out,a.mode)
