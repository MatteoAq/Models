import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'iphone-15'))
from audit_preview import render,sheet,VIEWS
import audit_preview as p
p.VIEWS=[('rear',(0,0,1),(0,0,0),.092,True),('front',(0,0,-1),(0,0,0),.092,True),('rear-3q',(.52,.18,1),(0,0,0),.096,False),('front-3q',(-.48,.13,-1),(0,0,0),.096,False),('power-side',(-1,0,0),(0,0,0),.092,True),('volume-side',(1,0,0),(0,0,0),.092,True),('top',(0,1,0),(0,.081715,0),.053,True),('bottom',(0,-1,0),(0,-.081715,0),.053,True),('camera',(-.38,.34,1),(0,.0567,.007),.053,False),('camera-edge',(-.60,.55,.72),(0,.0567,.007),.053,False),('port',(.22,-1,.27),(0,-.0795,.001),.037,False),('buttons',(1,.12,.18),(.03899,.030,0),.028,False),('sim',(1,-.1,.15),(.03899,-.045885,0),.017,False),('camera-control',(-1,-.12,.24),(-.03899,-.030105,0),.016,False),('screen-detail',(.13,.25,-1),(0,.0677,-.004),.030,False)]
if __name__=='__main__':
 import argparse
 a=argparse.ArgumentParser();a.add_argument('glb',type=Path);a.add_argument('--out',type=Path,required=True);a.add_argument('--rig',choices=('soft','contrast'),default='soft');a.add_argument('--views',nargs='*');a.add_argument('--size',type=int,nargs=2,default=(1280,1600));b=a.parse_args();render(b.glb,b.out,b.rig,b.views,tuple(b.size))
