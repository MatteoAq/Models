"""Render actual Ultra GLBs, using the established independent VTK studio."""
import argparse
import importlib.util
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from model import W,H,D,COLORS,PEN_X
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r009_preview',ROOT.parent/'galaxy-s24'/'preview.py')
studio=importlib.util.module_from_spec(spec);spec.loader.exec_module(studio)
Preview=studio.Preview

def render(path,out,mode):
    out.mkdir(parents=True,exist_ok=True)
    if mode=='views':
        p=Preview(path);sheet=Image.new('RGB',(1800,2490),'#e8edf1');d=ImageDraw.Draw(sheet)
        views=[('rear',(0,0,1),(0,0,0),.093,True),('front',(0,0,-1),(0,0,0),.093,True),('rear perspective',(-.48,.14,1),(0,0,0),.095,False),('button side',(-1,0,0),(0,0,0),.093,True),('plain side',(1,0,0),(0,0,0),.093,True),('front perspective',(.40,.16,-1),(0,0,0),.095,False),('four cameras and laser AF',(-.18,.08,1),(-.016,.047,.004),.040,False),('rocker and side key',(-1,.11,.14),(-.039,.028,0),.040,False),('selfie camera',(0,.09,-1),(0,.073,-.004),.023,False)]
        for i,(name,v,t,sc,o) in enumerate(views):
            x,y=i%3*600,i//3*830;d.text((x+15,y+9),name.upper(),fill='#263340');sheet.paste(p.shot(out/(name.replace(' ','-')+'.png'),v,t,sc,o),(x,y+30))
        sheet.save(out/'pbr-inspection.png');p.close()
    elif mode=='edges':studio.render(path,out,'edges',dimensions=(W,H,D))
    elif mode=='materials':studio.render(path,out,'materials',dimensions=(W,H,D))
    elif mode=='palette':
        font=ImageFont.load_default(size=20);sheet=Image.new('RGB',(1920,1100),'#e8edf1');d=ImageDraw.Draw(sheet)
        for i,c in enumerate(COLORS):
            x=(i%4)*480+(240 if i>=4 else 0);y=(i//4)*550;d.text((x+15,y+12),c.replace('-',' ').title(),font=font,fill='#263340')
            p=Preview(path/(c+'-on.glb'),(240,500))
            for j,(n,v) in enumerate((('rear',(-.24,.10,1)),('front',(.16,.04,-1)))):sheet.paste(p.shot(out/f'{c}-{n}.png',v,(0,0,0),.101),(x+j*240,y+45))
            p.close()
        sheet.save(out/'colors.png')
    elif mode=='details':
        p=Preview(path,(960,640));p.set_light(True)
        p.shot(out/'camera-macro.png',(-.22,.08,1),(-.016,.049,.004),.036,False)
        p.shot(out/'pen-macro.png',(.18,-1,.35),(PEN_X/1000,-H/2000,0),.010,False);p.close()
    elif mode=='pen':
        # Inspection copies of the actual GLB. Move only the S Pen nodes in glTF world space.
        import numpy as np
        import trimesh
        sheet=Image.new('RGB',(1800,830),'#e8edf1');d=ImageDraw.Draw(sheet)
        variants=[('seated', (0.,0.,0.),(.25,-1.,-.35),(PEN_X/1000,-H/2000,0),.014),
                  ('partly ejected',(0.,-.025,0.),(.35,-.65,-1.),(.024,-.087,0),.035),
                  ('detached',(.025,.02885,0.),(.10,.04,-1.),(.012,0,0),.106)]
        for i,(name,delta,view,target,scale) in enumerate(variants):
            scene=trimesh.load(path,force='scene')
            moved=0
            for node in list(scene.graph.nodes_geometry):
                transform,geometry=scene.graph[node]
                if geometry.startswith('S Pen '):
                    transform=transform.copy();transform[:3,3]+=np.asarray(delta)
                    scene.graph.update(frame_to=node,frame_from=scene.graph.base_frame,matrix=transform,geometry=geometry);moved+=1
            assert moved==5
            copy=out/f'{name.replace(" ","-")}.glb';copy.write_bytes(scene.export(file_type='glb',include_normals=True))
            p=Preview(copy);p.set_light(True)
            d.text((i*600+15,9),name.upper()+' / SAME PEN GEOMETRY',fill='#263340')
            sheet.paste(p.shot(out/f'{name.replace(" ","-")}.png',view,target,scale,False),(i*600,30));p.close()
        sheet.save(out/'s-pen-inspection.png')
    else:raise ValueError('unknown mode')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--mode',choices=('views','edges','materials','palette','details','pen'),default='views');a=p.parse_args();render(a.glb,a.out,a.mode)
