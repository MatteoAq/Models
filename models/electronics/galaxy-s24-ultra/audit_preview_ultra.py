import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'iphone-15'))
import audit_preview as r
r.VIEWS=[('rear',(0,0,1),(0,0,0),.094,True),('front',(0,0,-1),(0,0,0),.094,True),('rear-3q',(-.48,.14,1),(0,0,0),.096,False),('front-3q',(.40,.16,-1),(0,0,0),.096,False),('buttons-side',(-1,0,0),(0,0,0),.094,True),('plain-side',(1,0,0),(0,0,0),.094,True),('top',(0,1,0),(0,.08115,0),.055,True),('bottom',(0,-1,0),(0,-.08115,0),.055,True),('camera',(-.20,.12,1),(-.016,.047,.004),.038,False),('camera-macro',(-.36,.33,1),(-.0246,.06745,.005),.012,False),('port',(.22,-1,.27),(0,-.081,.001),.025,False),('buttons',(-1,.11,.14),(-.0395,.028,0),.036,False),('screen-detail',(.13,.25,-1),(0,.073,-.004),.023,False)]
r.VIEWS += [('pen-seated',(.25,-1,-.35),(.0323,-.08115,0),.010,False),('periscope',(-.22,.13,1),(-.0246,.02865,.005),.013,False)]
VIEWS=r.VIEWS
render=r.render
sheet=r.sheet
def pen_inspection(path,out,rig='soft'):
    """Inspection copies only: all five S Pen nodes translated together in GLB axes."""
    import numpy as np
    import trimesh
    out.mkdir(parents=True,exist_ok=True)
    views=[('seated',(0.,0.,0.),(.25,-1.,-.35),(.0323,-.08115,0),.014),
           ('partly-ejected',(0.,-.025,0.),(.35,-.65,-1.),(.024,-.087,0),.035),
           ('detached',(.025,.02885,0.),(.10,.04,-1.),(.012,0,0),.106)]
    previous=r.VIEWS
    try:
        for name,delta,view,target,scale in views:
            scene=trimesh.load(path,force='scene');moved=0
            for node in list(scene.graph.nodes_geometry):
                transform,geometry=scene.graph[node]
                if geometry.startswith('S Pen '):
                    transform=transform.copy();transform[:3,3]+=np.asarray(delta)
                    scene.graph.update(frame_to=node,frame_from=scene.graph.base_frame,matrix=transform,geometry=geometry);moved+=1
            assert moved==5
            copy=out/(name+'.glb');copy.write_bytes(scene.export(file_type='glb',include_normals=True))
            r.VIEWS=[(name,view,target,scale,False)];render(copy,out,rig,size=(960,1200))
        from PIL import Image,ImageDraw
        sheet=Image.new('RGB',(1440,630),'#f2f3f5');d=ImageDraw.Draw(sheet)
        for i,(name,*_) in enumerate(views):
            im=Image.open(out/(name+'.png'));im.thumbnail((480,600));sheet.paste(im,(480*i,30));d.text((480*i+12,8),name,fill='black')
        sheet.save(out/'s-pen-inspection.png')
    finally:r.VIEWS=previous

if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser(description='Matched real GLB audit; two studio light rigs')
 p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--rig',choices=('soft','contrast'),default='soft');p.add_argument('--views',nargs='*');p.add_argument('--size',type=int,nargs=2,default=(1280,1600));p.add_argument('--pen',action='store_true');a=p.parse_args()
 if a.pen:pen_inspection(a.glb,a.out,a.rig)
 else:render(a.glb,a.out,a.rig,a.views,size=tuple(a.size))
