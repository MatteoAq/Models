"""Inspection of exported GLB using VTK PBR and a generated studio environment."""
import argparse
from pathlib import Path
import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk
from PIL import Image,ImageDraw


def studio_texture():
    w,h=512,256
    v,u=np.mgrid[0:h,0:w];theta=(u+.5)/w*2*np.pi;phi=(v+.5)/h*np.pi
    p=np.stack([np.sin(phi)*np.cos(theta),np.cos(phi),np.sin(phi)*np.sin(theta)],-1)
    rgb=np.broadcast_to(np.array([.65,.68,.72]),(h,w,3)).copy()
    for direction,spread,intensity,tint in [((-.6,.6,.5),.18,2.0,(1,.97,.92)),((.8,.2,.4),.13,1.3,(.88,.94,1)),((0,.7,-.7),.26,1.2,(1,1,1))]:
        n=np.array(direction);n=n/np.linalg.norm(n);k=np.exp((p@n-1)/spread**2)
        rgb+=k[:,:,None]*intensity*np.array(tint)
    # sRGB environment, generated deterministically, no photographs.
    rgb=(np.clip(rgb/1.3,0,1)**(1/2.2)*255).astype('uint8')
    image=vtk.vtkImageData();image.SetDimensions(w,h,1)
    image.GetPointData().SetScalars(numpy_to_vtk(np.ascontiguousarray(rgb[::-1].reshape(-1,3),dtype='uint8'),deep=True))
    tex=vtk.vtkTexture();tex.SetInputData(image);tex.InterpolateOn();tex.MipmapOn();return tex


def render(path,out,large=False):
    out.mkdir(parents=True,exist_ok=True)
    window=vtk.vtkRenderWindow();window.SetOffScreenRendering(1);window.SetSize(600,800);window.SetMultiSamples(4)
    importer=vtk.vtkGLTFImporter();importer.SetFileName(str(path));importer.SetRenderWindow(window);importer.Update()
    renderer=window.GetRenderers().GetFirstRenderer();renderer.SetBackground(.91,.93,.95);renderer.SetBackground2(.74,.79,.84);renderer.GradientBackgroundOn()
    renderer.SetEnvironmentTexture(studio_texture(),True);renderer.UseImageBasedLightingOn()
    renderer.RemoveAllLights();renderer.AutomaticLightCreationOff()
    # GlTF is Y-up. Rear +Z. Two directional studio lights in world space.
    for pos,intensity in [((-.4,.65,.6),1.25),((.5,.4,-.6),1.05)]:
        light=vtk.vtkLight();light.SetLightTypeToSceneLight();light.SetPosition(*pos);light.SetFocalPoint(0,0,0);light.SetIntensity(intensity);renderer.AddLight(light)
    cam=renderer.GetActiveCamera();actors=renderer.GetActors();print('Imported actors:',actors.GetNumberOfItems())
    assert actors.GetNumberOfItems()>40
    views=[('rear',(0,0,1),(0,0,0),.086,True),('front',(0,0,-1),(0,0,0),.086,True),('perspective',(.45,.16,1),(0,0,0),.086,False),('power-side',(-1,0,0),(0,0,0),.086,True),('volume-side',(1,0,0),(0,0,0),.086,True),('bottom',(0,-1,0),(0,-.0738,0),.052,True),('camera',(-.25,.25,1),(-.017,.055,.005),.034,False),('controls',(1,.12,.16),(.035,.032,0),.038,False),('front-detail',(.05,.13,-1),(0,.058,-.004),.042,False)]
    if large:
        views=[('rear',(0,0,1),(0,0,0),.094,True),('front',(0,0,-1),(0,0,0),.094,True),('perspective',(.45,.16,1),(0,0,0),.094,False),('power-side',(-1,0,0),(0,0,0),.094,True),('volume-side',(1,0,0),(0,0,0),.094,True),('bottom',(0,-1,0),(0,-.080445,0),.061,True),('camera',(-.25,.25,1),(-.022,.060,.005),.034,False),('controls',(1,.12,.16),(.039,.039,0),.038,False),('front-detail',(.05,.13,-1),(0,.065,-.004),.042,False)]
    sheet=Image.new('RGB',(1800,3*830),'#e8edf1');draw=ImageDraw.Draw(sheet)
    for i,(name,vec,target,scale,orth) in enumerate(views):
        v=np.array(vec,dtype=float);v/=np.linalg.norm(v);target=np.array(target);cam.SetPosition(*(target+v*(.36 if orth else scale/np.tan(np.deg2rad(15)))));cam.SetFocalPoint(*target)
        cam.SetViewUp(0,0,1) if abs(v[1])>.98 else cam.SetViewUp(0,1,0)
        cam.SetParallelProjection(orth);cam.SetParallelScale(scale);cam.SetViewAngle(30);renderer.ResetCameraClippingRange();window.Render()
        filt=vtk.vtkWindowToImageFilter();filt.SetInput(window);filt.Update();writer=vtk.vtkPNGWriter();writer.SetInputConnection(filt.GetOutputPort());writer.SetFileName(str(out/(name+'.png')));writer.Write()
        im=Image.open(out/(name+'.png')).convert('RGB');x=i%3*600;y=i//3*830;sheet.paste(im,(x,y+30));draw.text((x+15,y+9),name.upper(),fill='#263340')
    sheet.save(out/'pbr-inspection.png');window.Finalize()

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,default=Path('renders/r001'));p.add_argument('--large',action='store_true',help='Larger 160.9 mm phone framing');a=p.parse_args();render(a.glb,a.out,a.large)
