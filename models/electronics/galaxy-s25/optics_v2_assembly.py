"""R010A v2 camera assemblies: coherent radial joins, adaptive tessellation."""
import math
import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals


def reduce_profile(points,tolerance=.0035):
    p=np.asarray(points,float)
    def walk(a,b):
        if b<=a+1:return [a,b]
        v=p[b]-p[a];d=float(v@v);q=p[a+1:b]
        t=np.clip((q-p[a])@v/d,0,1) if d else np.zeros(len(q))
        e=np.linalg.norm(q-p[a]-t[:,None]*v,axis=1);k=int(e.argmax())+a+1
        return walk(a,k)[:-1]+walk(k,b) if e.max()>tolerance else [a,b]
    return [tuple(p[i]) for i in walk(0,len(p)-1)]


def add_optics(scene,profile,metal,*,dense=False):
    """Independent camera meshes in authoring metres/Z-up; 14.4 mm crown."""
    materials={}
    def mat(name,rgb,metallic,rough):
        if name not in materials:
            linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
            materials[name]=PBRMaterial(name='s25_v2_'+name,baseColorFactor=[*linear,1],metallicFactor=metallic,roughnessFactor=rough)
        return materials[name]
    n=144 if dense else 96
    Z=profile.dimensions[2]/2
    for i,((x,y),pupil) in enumerate(zip(profile.lenses,(1.58,2.0,1.44)),1):
        def ring(name,p,material):
            p=list(p);m=trimesh.creation.revolve(np.asarray(p+[p[0]]),sections=n)
            m.apply_translation((x,y,Z))
            m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
            m.visual=TextureVisuals(material=material)
            name=f'Lens {i} '+name
            scene.add_geometry(m,node_name=name,geom_name=name)
        ring('anodised sidewall',[(5.90,-.025),(6.92,-.025),(7.10,.035),(7.17,.12),(7.20,.22),(7.20,1.36),(7.16,1.43),(5.90,1.43)],mat('barrel',metal,.59,.34))
        ring('black crown',[(5.48,1.43),(7.16,1.43),(7.20,1.47),(7.14,1.60),(7.01,1.73),(6.83,1.82),(6.58,1.85),(5.83,1.85),(5.67,1.78),(5.48,1.66)],mat('crown',(19,20,23),.47,.29))
        ring('polished inner lip',[(5.26,1.10),(5.48,1.10),(5.48,1.66),(5.67,1.78),(5.60,1.79),(5.43,1.69),(5.26,1.55)],mat('inner_lip',(32,34,38),.66,.22))
        ring('dark backing',[(0,.82),(5.26,.82),(5.26,.98),(0,.98)],mat('backing',(4,5,7),0,.55))
        shoulder=3.25
        well=[(shoulder,.98),(5.26,.98)]
        for r in np.linspace(5.26,shoulder,48):
            t=(r-shoulder)/(5.26-shoulder);u=min(1.,t/.85)
            well.append((r,1.20+.35*(u*u*(3-2*u))))
        ring('outer optical cone',well if dense else well[:2]+reduce_profile(well[2:]),mat('optical_well',(13,13,13),.07,.32))
        cone=[(pupil,.98),(shoulder,.98)]
        for r in np.linspace(shoulder,pupil,36):
            t=(shoulder-r)/(shoulder-pupil);cone.append((r,1.20+.25*t*t+.06*t))
        ring('inner optical cone',cone if dense else cone[:2]+reduce_profile(cone[2:]),mat('inner_optics',(13,13,16),.12,.17))
        dome=[(0,.98),(pupil,.98)]+[(r,1.51+.21*(1-(r/pupil)**2)) for r in np.linspace(pupil,0,48)]
        ring('convex pupil',dome if dense else dome[:2]+reduce_profile(dome[2:],.002),mat('pupil',(13,13,19),.18,.085))
    return scene
