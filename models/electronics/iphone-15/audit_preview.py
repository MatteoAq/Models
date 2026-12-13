"""Independent GLB material and geometry audit under two procedural studio rigs.
No external HDRI, image generator, postpaint or geometry overrides.
"""
import argparse
from pathlib import Path
import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk
from PIL import Image,ImageDraw,ImageFont


def environment(rig):
    # Linear radiance: broad fill plus angular rectangular studio emitters.
    w,h=768,384
    v,u=np.mgrid[0:h,0:w];theta=(u+.5)/w*2*np.pi;phi=(v+.5)/h*np.pi
    p=np.stack([np.sin(phi)*np.cos(theta),np.cos(phi),np.sin(phi)*np.sin(theta)],-1)
    rgb=np.broadcast_to(np.array([.075,.085,.10] if rig=='contrast' else [.28,.30,.32]),(h,w,3)).copy()
    rgb+=np.maximum(0,p[:,:,1])[:,:,None]*([.045,.047,.05] if rig=='contrast' else [.12,.12,.12])
    lights=[((-.60,.35,.72),.30,.72,2.7,(1,.96,.90)),((.78,.38,-.50),.15,.85,2.3,(.90,.96,1)),((.05,.94,.18),.52,.23,1.9,(1,1,1)),((.31,-.27,.91),.13,.22,1.9,(.94,.97,1))]
    if rig=='soft':lights=[((-.55,.45,.75),.60,.82,1.9,(1,.98,.95)),((.75,.15,.46),.35,.65,1.2,(.92,.97,1)),((.1,.55,-.84),.55,.65,1.5,(1,1,1))]
    for normal,wx,hy,level,tint in lights:
        n=np.array(normal,dtype=float);n/=np.linalg.norm(n)
        r=np.cross([0,1,0],n);r/=np.linalg.norm(r);t=np.cross(n,r)
        d=p@n;d_safe=np.maximum(d,.001);x=(p@r)/d_safe;y=(p@t)/d_safe
        panel=np.clip((wx-np.abs(x))/.035,0,1)*np.clip((hy-np.abs(y))/.035,0,1)*(d>0)
        rgb+=panel[:,:,None]*level*np.array(tint)
    teximg=vtk.vtkImageData();teximg.SetDimensions(w,h,1)
    teximg.GetPointData().SetScalars(numpy_to_vtk(np.ascontiguousarray(rgb[::-1].reshape(-1,3),dtype=np.float32),deep=True))
    tex=vtk.vtkTexture();tex.SetInputData(teximg);tex.SetColorModeToDirectScalars();tex.InterpolateOn();tex.MipmapOn();return tex

VIEWS=[('rear',(0,0,1),(0,0,0),.084,True),('front',(0,0,-1),(0,0,0),.084,True),('rear-3q',(.52,.18,1),(0,0,0),.087,False),('front-3q',(-.48,.13,-1),(0,0,0),.087,False),('power-side',(-1,0,0),(0,0,0),.084,True),('volume-side',(1,0,0),(0,0,0),.084,True),('top',(0,1,0),(0,.0738,0),.047,True),('bottom',(0,-1,0),(0,-.0738,0),.047,True),('camera',(-.38,.34,1),(-.016,.055,.006),.026,False),('camera-edge',(-.60,.55,.72),(-.016,.055,.006),.026,False),('port',(.22,-1,.27),(0,-.073,.001),.025,False),('buttons',(1,.12,.18),(.035,.032,0),.029,False),('screen-detail',(.13,.25,-1),(0,.062,-.004),.030,False)]


def render(path,out,rig,views=None,size=(640,800)):
    out.mkdir(parents=True,exist_ok=True)
    win=vtk.vtkRenderWindow();win.SetOffScreenRendering(1);win.SetSize(*size);win.SetMultiSamples(8)
    imp=vtk.vtkGLTFImporter();imp.SetFileName(str(path));imp.SetRenderWindow(win);imp.Update()
    ren=win.GetRenderers().GetFirstRenderer();ren.RemoveAllLights();ren.AutomaticLightCreationOff();ren.SetEnvironmentTexture(environment(rig),False);ren.UseImageBasedLightingOn()
    if rig=='contrast':ren.SetBackground(.16,.18,.21);ren.SetBackground2(.055,.067,.083)
    else:ren.SetBackground(.92,.93,.94);ren.SetBackground2(.69,.73,.77)
    ren.GradientBackgroundOn()
    # Low-intensity directional key; most of the reflection is the generated environment.
    light=vtk.vtkLight();light.SetLightTypeToSceneLight();light.SetPosition(-.45,.65,.70);light.SetFocalPoint(0,0,0);light.SetIntensity(.25 if rig=='contrast' else .45);ren.AddLight(light)
    if rig=='contrast':
        kicker=vtk.vtkLight();kicker.SetLightTypeToSceneLight();kicker.SetPosition(.38,-.34,1);kicker.SetFocalPoint(0,0,0);kicker.SetIntensity(.065);ren.AddLight(kicker)
    cam=ren.GetActiveCamera();names=[v for v in VIEWS if views is None or v[0] in views]
    print(path,rig,'actors',ren.GetActors().GetNumberOfItems(),flush=True)
    for name,vec,target,scale,orth in names:
        v=np.array(vec,dtype=float);v/=np.linalg.norm(v);target=np.array(target);cam.SetPosition(*(target+v*(.35 if orth else scale/np.tan(np.deg2rad(15)))));cam.SetFocalPoint(*target)
        cam.SetViewUp(0,0,1) if abs(v[1])>.98 else cam.SetViewUp(0,1,0)
        cam.SetParallelProjection(orth);cam.SetParallelScale(scale);cam.SetViewAngle(30);ren.ResetCameraClippingRange();win.Render()
        filt=vtk.vtkWindowToImageFilter();filt.SetInput(win);filt.Update();writer=vtk.vtkPNGWriter();writer.SetInputConnection(filt.GetOutputPort());writer.SetFileName(str(out/(name+'.png')));writer.Write()
    win.Finalize()


def sheet(paths,output,rows,thumb=(320,400)):
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
    w,h=thumb;im=Image.new('RGB',(len(paths)*w,len(rows)*(h+28)), '#f2f3f5');d=ImageDraw.Draw(im)
    for c,(label,folder) in enumerate(paths):
        for r,(view,title) in enumerate(rows):
            x,y=c*w,r*(h+28);d.text((x+10,y+5),label+' / '+title,font=font,fill='#25323e')
            pic=Image.open(folder/(view+'.png')).convert('RGB');pic.thumbnail((w,h),Image.Resampling.LANCZOS);im.paste(pic,(x+(w-pic.width)//2,y+28+(h-pic.height)//2))
    im.save(output)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--rig',choices=('soft','contrast'),default='soft');p.add_argument('--views',nargs='*');a=p.parse_args();render(a.glb,a.out,a.rig,a.views)
