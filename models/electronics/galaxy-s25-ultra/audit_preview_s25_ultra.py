"""Matched two-light GLB audit, including individual camera and S Pen joins."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'iphone-15'))
import audit_preview as r
r.VIEWS=[('rear',(0,0,1),(0,0,0),.094,True),('front',(0,0,-1),(0,0,0),.094,True),('rear-3q',(-.48,.14,1),(0,0,0),.097,False),('front-3q',(.4,.16,-1),(0,0,0),.097,False),('buttons-side',(-1,0,0),(0,0,0),.094,True),('plain-side',(1,0,0),(0,0,0),.094,True),('top',(0,1,0),(0,.0814,0),.049,True),('bottom',(0,-1,0),(0,-.0814,0),.049,True),('camera',(-.2,.12,1),(-.016,.047,.005),.033,False),('camera-macro',(-.36,.33,1),(-.0243,.0674,.0055),.012,False),('periscope',(-.2,.24,1),(-.0243,.0284,.0055),.011,False),('small-sensors',(.25,.2,1),(-.0076,.057,.0046),.021,False),('camera-grazing',(-.72,.38,.60),(-.0243,.048,.0055),.027,False),('port',(.22,-1,.27),(0,-.0814,.001),.026,False),('pen-cap',(.3,-1,.32),(.0309,-.0814,.001),.014,False),('buttons',(-1,.11,.14),(-.0388,.026,0),.036,False),('screen-detail',(.13,.25,-1),(0,.071,-.004),.025,False)]
VIEWS=r.VIEWS
render=r.render
sheet=r.sheet
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--rig',choices=('soft','contrast'),default='soft');p.add_argument('--views',nargs='*');p.add_argument('--size',type=int,nargs=2,default=(1280,1600));a=p.parse_args()
 render(a.glb,a.out,a.rig,a.views,size=tuple(a.size))
