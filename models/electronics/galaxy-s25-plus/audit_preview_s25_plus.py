import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'iphone-15'))
import audit_preview as r
r.VIEWS=[('rear',(0,0,1),(0,0,0),.091,True),('front',(0,0,-1),(0,0,0),.091,True),('rear-3q',(-.48,.14,1),(0,0,0),.094,False),('front-3q',(.40,.16,-1),(0,0,0),.094,False),('buttons-side',(-1,0,0),(0,0,0),.091,True),('plain-side',(1,0,0),(0,0,0),.091,True),('top',(0,1,0),(0,.0792,0),.047,True),('bottom',(0,-1,0),(0,-.0792,0),.047,True),('camera',(-.20,.12,1),(-.0249,.049,.004),.030,False),('camera-macro',(-.36,.33,1),(-.0249,.0662,.00485),.011,False),('camera-grazing',(-.72,.38,.60),(-.0249,.0662,.00485),.012,False),('port',(.22,-1,.27),(0,-.0792,.001),.025,False),('buttons',(-1,.11,.14),(-.0379,.026,0),.036,False),('screen-detail',(.13,.25,-1),(0,.068,-.004),.023,False)]
VIEWS=r.VIEWS
render=r.render
sheet=r.sheet
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser(description='Matched real GLB audit; two studio light rigs')
 p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--rig',choices=('soft','contrast'),default='soft');p.add_argument('--views',nargs='*');p.add_argument('--size',type=int,nargs=2,default=(1280,1600));a=p.parse_args()
 render(a.glb,a.out,a.rig,a.views,size=tuple(a.size))
