"""Independent GLB inspection; uses shared generated studio environments."""
import argparse
import importlib.util
from pathlib import Path
import numpy as np
import vtk
from PIL import Image,ImageDraw,ImageFont
ROOT=Path(__file__).resolve().parent

def load(name,path):
    s=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
studio=load('studio',ROOT.parent/'iphone-15'/'pbr_preview.py')
lighting=load('lighting',ROOT.parent/'iphone-17'/'material_preview.py')

class Preview:
    def __init__(self,path,size=(600,800)):
        self.w=vtk.vtkRenderWindow();self.w.SetOffScreenRendering(1);self.w.SetSize(*size);self.w.SetMultiSamples(4)
        self.imp=vtk.vtkGLTFImporter();self.imp.SetFileName(str(path));self.imp.SetRenderWindow(self.w);self.imp.Update()
        self.r=self.w.GetRenderers().GetFirstRenderer();assert self.r.GetActors().GetNumberOfItems()>40
        self.r.AutomaticLightCreationOff();self.r.UseImageBasedLightingOn();self.set_light(False)
    def set_light(self,softbox):
        r=self.r;r.RemoveAllLights();r.SetEnvironmentTexture(lighting.softboxes() if softbox else studio.studio_texture(),True)
        r.SetBackground(*((.25,.28,.32) if softbox else (.91,.93,.95)));r.SetBackground2(*((.12,.15,.19) if softbox else (.74,.79,.84)));r.GradientBackgroundOn()
        for pos,i in ([((-.7,.45,.65),.9),((.7,.1,.4),.35),((0,.9,-.35),.45)] if softbox else [((-.4,.65,.6),1.25),((.5,.4,-.6),1.05),((0,-.8,.4),.65)]):
            l=vtk.vtkLight();l.SetLightTypeToSceneLight();l.SetPosition(*pos);l.SetFocalPoint(0,0,0);l.SetIntensity(i);r.AddLight(l)
    def shot(self,path,vec,target,scale,orth=True):
        v=np.asarray(vec,float);v/=np.linalg.norm(v);t=np.asarray(target,float);c=self.r.GetActiveCamera();c.SetPosition(*(t+v*(.36 if orth else scale/np.tan(np.deg2rad(15)))));c.SetFocalPoint(*t);c.SetViewUp(0,0,1) if abs(v[1])>.98 else c.SetViewUp(0,1,0);c.SetParallelProjection(orth);c.SetParallelScale(scale);c.SetViewAngle(30);self.r.ResetCameraClippingRange();self.w.Render()
        f=vtk.vtkWindowToImageFilter();f.SetInput(self.w);f.Update();wr=vtk.vtkPNGWriter();wr.SetInputConnection(f.GetOutputPort());wr.SetFileName(str(path));wr.Write();return Image.open(path).convert('RGB')
    def close(self):self.w.Finalize()

def render(path,out,mode='views',*,dimensions=(70.6,147.,7.6)):
    width,height,_=dimensions; sx,sy=width/70.6,height/147.
    def target(t):return (t[0]*sx,t[1]*sy,t[2])
    out.mkdir(parents=True,exist_ok=True)
    if mode=='views':
        p=Preview(path);sheet=Image.new('RGB',(1800,2490),'#e8edf1');d=ImageDraw.Draw(sheet)
        views=[('rear',(0,0,1),(0,0,0),.084,True),('front',(0,0,-1),(0,0,0),.084,True),('rear perspective',(-.48,.14,1),(0,0,0),.086,False),('button side',(-1,0,0),(0,0,0),.084,True),('plain side',(1,0,0),(0,0,0),.084,True),('front perspective',(.40,.16,-1),(0,0,0),.086,False),('three lenses',(-.20,.12,1),(-.019,.044,.004),.030,False),('rocker and side key',(-1,.11,.14),(-.035,.023,0),.036,False),('selfie camera',(0,.09,-1),(0,.063,-.004),.023,False)]
        for i,(name,v,t,sc,o) in enumerate(views):
            x,y=i%3*600,i//3*830;d.text((x+15,y+9),name.upper(),fill='#263340');sheet.paste(p.shot(out/(name.replace(' ','-')+'.png'),v,target(t),sc*sy,o),(x,y+30))
        sheet.save(out/'pbr-inspection.png');p.close()
    elif mode=='edges':
        p=Preview(path,(1200,400));sheet=Image.new('RGB',(1200,860),'#e8edf1');d=ImageDraw.Draw(sheet)
        for j,(n,v) in enumerate((('top',(0,1,0)),('bottom',(0,-1,0)))):
            d.text((15,j*430+9),n.upper()+' / GLB',fill='#263340');sheet.paste(p.shot(out/(n+'-edge.png'),v,(0,v[1]*height/2000,0),.015*sx),(0,j*430+30))
        sheet.save(out/'edges.png');p.close()
    elif mode=='materials':
        p=Preview(path);sheet=Image.new('RGB',(1800,1660),'#e8edf1');d=ImageDraw.Draw(sheet)
        for j,mode in enumerate(('broad','softbox')):
            p.set_light(j==1)
            for i,(n,v,t,sc) in enumerate((('rear',(-.55,.14,1),(0,0,0),.086),('metal edge',(-1,.08,.28),(-.028,.012,0),.045),('lenses',(-.36,.13,1),(-.020,.045,.004),.030))):
                x,y=i*600,j*830;d.text((x+15,y+9),(mode+' / '+n).upper(),fill='#263340');sheet.paste(p.shot(out/(mode+'-'+n.replace(' ','-')+'.png'),v,target(t),sc*sy,False),(x,y+30))
        sheet.save(out/'material-inspection.png');p.close()

    elif mode=='palette':
        from model import COLORS
        font=ImageFont.load_default(size=20);sheet=Image.new('RGB',(1920,1100),'#e8edf1');d=ImageDraw.Draw(sheet)
        for i,c in enumerate(COLORS):
            x=(i%4)*480+(240 if i>=4 else 0);y=(i//4)*550
            d.text((x+15,y+12),c.replace('-',' ').title(),font=font,fill='#263340')
            p=Preview(path/(c+'-on.glb'),(240,500))
            for j,(n,v) in enumerate((('rear',(-.24,.10,1)),('front',(.16,.04,-1)))):
                sheet.paste(p.shot(out/f'{c}-{n}.png',v,(0,0,0),.090*sy),(x+j*240,y+45))
            p.close()
        sheet.save(out/'colors.png')
    else:raise ValueError('unknown preview mode')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,default=Path('renders/s24'));p.add_argument('--mode',choices=('views','edges','materials','palette'),default='views');p.add_argument('--size-mm',type=float,nargs=3,default=(70.6,147.,7.6));a=p.parse_args();render(a.glb,a.out,a.mode,dimensions=tuple(a.size_mm))
