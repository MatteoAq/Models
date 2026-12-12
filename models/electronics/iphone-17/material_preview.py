"""Independent GLB material inspection under broad and directional softboxes.
Procedural studio only: no photos, changes to model, or postprocessed reflections.
"""
import argparse
import importlib.util
from pathlib import Path
import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('pbr_preview',ROOT.parent/'iphone-15'/'pbr_preview.py')
preview=importlib.util.module_from_spec(spec);spec.loader.exec_module(preview)


def softboxes():
    w,h=1024,512
    v,u=np.mgrid[0:h,0:w];theta=(u+.5)/w*2*np.pi;phi=(v+.5)/h*np.pi
    p=np.stack([np.sin(phi)*np.cos(theta),np.cos(phi),np.sin(phi)*np.sin(theta)],-1)
    rgb=np.broadcast_to(np.array([.055,.065,.080]),(h,w,3)).copy()
    for normal,width,height,color in [((-.80,.26,.54),.28,.94,(1.,.98,.94)),((.76,.18,.62),.13,.80,(.88,.94,1.)),((.08,.91,-.36),.65,.21,(.94,.97,1.)),((-.14,.13,-.98),.50,.66,(.62,.68,.76))]:
        n=np.array(normal);n/=np.linalg.norm(n);right=np.cross([0,1,0],n);right/=np.linalg.norm(right);up=np.cross(n,right)
        z=p@n;xx=np.arctan2(p@right,z);yy=np.arctan2(p@up,z)
        a=(1-np.clip((abs(xx)-width)/.045,0,1))*(1-np.clip((abs(yy)-height)/.06,0,1))*(z>0)
        rgb+=a[:,:,None]*np.array(color)
    rgb=(np.clip(rgb,0,1)**(1/2.2)*255).astype('uint8')
    image=vtk.vtkImageData();image.SetDimensions(w,h,1)
    image.GetPointData().SetScalars(numpy_to_vtk(np.ascontiguousarray(rgb[::-1].reshape(-1,3)),deep=True))
    tex=vtk.vtkTexture();tex.SetInputData(image);tex.InterpolateOn();tex.MipmapOn();return tex


def render(glb,out):
    out.mkdir(parents=True,exist_ok=True)
    window=vtk.vtkRenderWindow();window.SetOffScreenRendering(1);window.SetSize(600,800);window.SetMultiSamples(4)
    imp=vtk.vtkGLTFImporter();imp.SetFileName(str(glb));imp.SetRenderWindow(window);imp.Update()
    r=window.GetRenderers().GetFirstRenderer();r.AutomaticLightCreationOff();r.UseImageBasedLightingOn()
    cam=r.GetActiveCamera()
    views=[('rear-three-quarter',(.60,.17,1),(0,0,0),.09),('metal-edge',(-1,.11,.48),(-.023,-.010,0),.048),('camera-glass',(-.36,.18,1),(-.021,.052,.004),.030)]
    sheet=Image.new('RGB',(1800,1660),'#e9edf0');draw=ImageDraw.Draw(sheet)
    for j,mode in enumerate(('broad','softbox')):
        r.SetEnvironmentTexture(preview.studio_texture() if j==0 else softboxes(),True)
        r.RemoveAllLights();r.SetBackground(.91,.93,.95) if j==0 else r.SetBackground(.25,.28,.32)
        r.SetBackground2(.74,.79,.84) if j==0 else r.SetBackground2(.12,.15,.19);r.GradientBackgroundOn()
        for pos,intensity in ([((-.4,.65,.6),1.25),((.5,.4,-.6),1.05)] if j==0 else [((-.7,.45,.65),.9),((.7,.1,.4),.35),((0,.9,-.35),.45)]):
            l=vtk.vtkLight();l.SetLightTypeToSceneLight();l.SetPosition(*pos);l.SetFocalPoint(0,0,0);l.SetIntensity(intensity);r.AddLight(l)
        for i,(name,vec,target,scale) in enumerate(views):
            v=np.array(vec,dtype=float);v/=np.linalg.norm(v);target=np.array(target);cam.SetPosition(*(target+v*scale/np.tan(np.deg2rad(15))));cam.SetFocalPoint(*target);cam.SetViewUp(0,1,0);cam.SetParallelProjection(False);cam.SetViewAngle(30);r.ResetCameraClippingRange();window.Render()
            f=vtk.vtkWindowToImageFilter();f.SetInput(window);f.Update();w=vtk.vtkPNGWriter();w.SetInputConnection(f.GetOutputPort());path=out/(mode+'-'+name+'.png');w.SetFileName(str(path));w.Write();sheet.paste(Image.open(path).convert('RGB'),(i*600,j*830+30));draw.text((i*600+15,j*830+9),(mode+' / '+name).upper(),fill='#263340')
    sheet.save(out/'material-inspection.png');window.Finalize()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,default=Path('renders/material'));a=p.parse_args();render(a.glb,a.out)
