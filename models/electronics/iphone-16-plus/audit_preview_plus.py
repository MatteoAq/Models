"""Use the same light rigs as R001, with iPhone 16 Plus-specific camera targets."""
import argparse, importlib.util
from pathlib import Path
from PIL import Image
ROOT=Path(__file__).parent
p=ROOT.parent/'iphone-15'/'audit_preview.py'
spec=importlib.util.spec_from_file_location('audit_preview',p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.VIEWS=[('rear',(0,0,1),(0,0,0),.091,True),('front',(0,0,-1),(0,0,0),.091,True),('rear-3q',(.52,.18,1),(0,0,0),.096,False),('front-3q',(-.48,.13,-1),(0,0,0),.096,False),('power-side',(-1,0,0),(0,0,0),.091,True),('volume-side',(1,0,0),(0,0,0),.091,True),('top',(0,1,0),(0,.080445,0),.056,True),('bottom',(0,-1,0),(0,-.080445,0),.056,True),('camera',(-.38,.34,1),(-.022565,.057925,.006),.028,False),('camera-edge',(-.60,.55,.72),(-.022565,.057925,.006),.028,False),('port',(.22,-1,.27),(0,-.079425,.001),.037,False),('buttons',(1,.12,.18),(.03888,.031625,0),.028,False),('sim',(1,-.1,.15),(.03888,-.023655,0),.017,False),('camera-control',(-1,-.12,.24),(-.03888,-.029035,0),.016,False),('screen-detail',(.13,.25,-1),(0,.067625,-.004),.030,False)]
def intact(path,size):
    try:
        with Image.open(path) as im:
            im.load()
            return im.size==size and im.format=='PNG'
    except (OSError,ValueError,SyntaxError):
        return False


def finalize(source,target):
    # Never overwrite the final PNG in-place. A killed process leaves an
    # intact old file or a recoverable full-resolution image in .raw.
    with Image.open(source) as im:
        pic=im.convert('RGB')
    temp=target.with_suffix('.tmp.png')
    pic.resize((640,800),Image.Resampling.LANCZOS).save(temp)
    assert intact(temp,(640,800)),temp
    temp.replace(target)


def render(glb,out,rig='soft',views=None,ssaa=2,resume=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    raw=out/'.raw';raw.mkdir(exist_ok=True)
    names=[v[0] for v in m.VIEWS if views is None or v[0] in views]
    size=(640*ssaa,800*ssaa)
    todo=[]
    for n in names:
        target=out/(n+'.png');source=raw/(n+'.png')
        if resume and intact(target,(640,800)):continue
        if resume and intact(target,size):finalize(target,target);continue
        if resume and intact(source,size):finalize(source,target);continue
        if source.exists():source.unlink()
        todo.append(n)
    # Small groups allow recovery after a command timeout.
    for i in range(0,len(todo),4):
        group=todo[i:i+4]
        m.render(Path(glb),raw,rig,group,size)
        for n in group:
            source=raw/(n+'.png');target=out/(n+'.png')
            assert intact(source,size),source
            finalize(source,target);source.unlink()
    assert all(intact(out/(n+'.png'),(640,800)) for n in names)

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--rig',choices=('soft','contrast'),default='soft');p.add_argument('--views',nargs='*');p.add_argument('--ssaa',type=int,default=2);p.add_argument('--resume',action='store_true');a=p.parse_args()
 render(a.glb,a.out,a.rig,a.views,a.ssaa,a.resume)
