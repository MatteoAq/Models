"""Use the same light rigs as R001, with Pro-specific camera targets."""
import argparse, importlib.util
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).parent
p=ROOT.parent/'iphone-15'/'audit_preview.py'
spec=importlib.util.spec_from_file_location('audit_preview',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.VIEWS=[('rear',(0,0,1),(0,0,0),.084,True),('front',(0,0,-1),(0,0,0),.084,True),('rear-3q',(.52,.18,1),(0,0,0),.087,False),('front-3q',(-.48,.13,-1),(0,0,0),.087,False),('power-side',(-1,0,0),(0,0,0),.084,True),('volume-side',(1,0,0),(0,0,0),.084,True),('top',(0,1,0),(0,.073305,0),.046,True),('bottom',(0,-1,0),(0,-.073305,0),.046,True),('camera',(-.38,.34,1),(-.01217,.049515,.0068),.032,False),('camera-edge',(-.60,.55,.72),(-.01217,.049515,.0068),.032,False),('port',(.22,-1,.27),(0,-.072,.001),.036,False),('buttons',(1,.12,.18),(.03530,.030,0),.029,False),('sim',(1,-.1,.15),(.03530,-.013745,0),.018,False),('screen-detail',(.13,.25,-1),(0,.061,-.004),.030,False)]
def render(glb,out,rig='soft',views=None,ssaa=2):
 out=Path(out)
 m.render(Path(glb),out,rig,views,(640*ssaa,800*ssaa))
 if ssaa>1:
  for n in [v[0] for v in m.VIEWS if views is None or v[0] in views]:
   f=out/(n+'.png');im=Image.open(f).convert('RGB');im.resize((640,800),Image.Resampling.LANCZOS).save(f)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--rig',choices=('soft','contrast'),default='soft');p.add_argument('--views',nargs='*');p.add_argument('--ssaa',type=int,default=2);a=p.parse_args()
 render(a.glb,a.out,a.rig,a.views,a.ssaa)
