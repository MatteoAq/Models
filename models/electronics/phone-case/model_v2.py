"""R011 v2 candidate: adaptive parametric one-piece case shell; no photographic mask required.
Construction mm in rear view (x,height,rear), output metres, Z-up.
Default fit is the R001 visual proxy, not a certified manufacturing fit.
"""
import argparse
from dataclasses import dataclass
from pathlib import Path
import importlib.util
import sys
import math
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals


def load(name, file):
    s=importlib.util.spec_from_file_location(name,Path(__file__).parent.parent/file)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

base=load('r011_primitives','iphone-15/model.py')

@dataclass(frozen=True)
class Profile:
    width:float=71.6
    height:float=147.6
    depth:float=7.8
    corner:float=12.4
    camera_x:float=-16.615
    camera_y:float=54.615
    camera_width:float=35.93
    camera_height:float=35.93
    camera_radius:float=12.
    camera_rise:float=3.48
    bottom_x:float=2.5
    bottom_width:float=41.
    bottom_height:float=4.4

PRESETS={'iphone-15':Profile(),
         'iphone-15-plus':Profile(width=77.76,height=160.89,corner=14.5,
                                  camera_x=-19.695,camera_y=61.26,camera_width=35.93,
                                  camera_height=35.93,camera_radius=13.50,bottom_x=-.55,bottom_width=47.2)}
MATERIALS={
    'clear':((255,255,255),.075,1.,1.49,(.97,.985,.99)),
    'smoke':((255,255,255),.12,1.,1.49,(.34,.40,.48)),
    'frost':((255,255,255),.32,.93,1.49,(.86,.94,.98)),
    'graphite':((42,48,53),.46,0.,1.49,(1.,1.,1.)),
}


def shell(profile=Profile(),*,wall=1.5,back=1.45,clearance=.65,lip=1.05,
          camera_clearance=.55,camera_wall=.95,wall_builder=None,dense=False):
    p=profile;w,h,d,r=p.width,p.height,p.depth,p.corner
    values=[*vars(p).values(),wall,back,clearance,lip,camera_clearance,camera_wall]
    if not all(math.isfinite(x) for x in values):raise ValueError('nonfinite parameter')
    if not (w>20 and h>40 and d>4 and 1<r<min(w,h)/2 and wall>=1.15 and back>=.9
            and clearance>=.5 and lip>=.75 and camera_clearance>=.35 and camera_wall>=.65
            and 0<p.camera_radius<min(p.camera_width,p.camera_height)/2 and p.camera_rise>0):
        raise ValueError('invalid case dimensions')
    zrear=d/2+.24+back; zi=d/2+.24; zfront=-d/2-lip
    o=clearance+wall; i=clearance; f=min(.46,wall*.32); l=min(.40,lip*.36)
    # Fixed angular correspondence within each loft, independent budgets by radius.
    # Sagitta bound is measured in construction millimetres, not a decimation ratio.
    def segments(radius,tolerance):
        return max(4,math.ceil(math.pi/(4*math.acos(1-min(tolerance,radius*.1)/radius))))
    body_n=56 if dense else segments(r+o,.012)
    camera_n=56 if dense else segments(p.camera_radius+camera_clearance+camera_wall+.16,.012)
    port_n=32 if dense else segments(min(.95,p.bottom_height*.45)+.22,.008)
    def body(a):return base.outline(w+2*a,h+2*a,r+a,body_n)
    def camera(a):return base.outline(p.camera_width+2*a,p.camera_height+2*a,p.camera_radius+a,camera_n)+[p.camera_x,p.camera_y]
    # Ring lofts are oriented by the traversal from exterior rear to front lip and interior rear.
    # All rings use identical vertex correspondence, avoiding T-junctions at bevels.
    outer=[(zrear,o-f),(zrear-f*.293,o-f*.293),(zrear-f,o),
           (2.8,o),(-2.8,o),(zfront+l,o),(zfront+l*.293,o-l*.293),(zfront,o-l)]
    inner=[(zfront,-.11),(zfront+l*.293,-.23),(zfront+l,-.26),
           (-d/2-.16,.10),(-d/2+.30,i),(-2.8,i),(2.8,i),
           (zi-.20,i),(zi-.06,i-.06),(zi,i-.20)]
    # Standard dimensions require strictly ordered rings.
    if any(a[0]<=b[0] for a,b in zip(outer,outer[1:])) or any(a[0]>=b[0] for a,b in zip(inner,inner[1:])):
        raise ValueError('depth/lip incompatible with bottom opening')
    c=camera_clearance; co=c+camera_wall; cz=max(zrear+.45,d/2+p.camera_rise+.55); cf=min(.26,camera_wall*.32)
    cam=[(zrear,co+.16),(zrear+.14,co+.02),(zrear+.30,co),
         (cz-cf,co),(cz-cf*.293,co-cf*.293),(cz,co-cf),
         (cz,c+cf),(cz-cf*.293,c+cf*.293),(cz-cf,c),(zi+.18,c),(zi,c+.16)]
    if cz-cf<=zrear+.30:raise ValueError('camera collar too low')
    tris=[]
    def cap(outer_ring,hole,z,flip):
        a,b=Polygon(outer_ring),Polygon(hole)
        if not a.contains(b):raise ValueError('camera aperture too close to perimeter')
        tris.extend(base.triangulate(Polygon(outer_ring,[hole]),z,flip))
    cap(body(outer[0][1]),camera(cam[0][1]),zrear,False)
    cap(body(inner[-1][1]),camera(cam[-1][1]),zi,True)
    def port_ring(offset):
        return base.outline(p.bottom_width+2*offset,p.bottom_height+2*offset,min(.95,p.bottom_height*.45)+offset,port_n)+[p.bottom_x,0]
    port=Polygon(port_ring(0))
    bevel=min(.22,wall*.2,(w/2-r-max(abs(port.bounds[0]),abs(port.bounds[2])))*.65,(2.8-p.bottom_height/2)*.65)
    if bevel<=.025:raise ValueError('insufficient bottom opening clearance')
    mouth=Polygon(port_ring(bevel))
    def xyz(q,a):return np.array([q[0],-h/2-a,q[1]])
    # Use a through-hole only in the common vertical bottom band. The mouth is
    # shared by the exterior and interior wall; its tunnel closes the topology.
    def bands(profiles,ring,side):
        for (z0,a0),(z1,a1) in zip(profiles,profiles[1:]):
            low,high=ring(a0),ring(a1)
            for k in range(len(low)):
                j=(k+1)%len(low);a,b=low[k],low[j];c,d1=high[j],high[k]
                if wall_builder is not None and side in ('outer','inner') and abs(a0-a1)<1e-8 and min(z0,z1)==-2.8 and max(z0,z1)==2.8:
                    patch=wall_builder.panel(side,a,b,z0,z1,a0,w,h)
                    if patch is not None:
                        tris.extend(patch);continue
                cut=(wall_builder is None and side in ('outer','inner') and abs(a[1]+h/2+a0)<1e-8 and abs(b[1]+h/2+a0)<1e-8
                     and abs(a0-a1)<1e-8 and min(z0,z1)==-2.8 and max(z0,z1)==2.8)
                if cut:
                    panel=Polygon([(a[0],z0),(b[0],z0),(b[0],z1),(a[0],z1)])
                    if not panel.contains(mouth):raise ValueError('bottom opening outside straight wall')
                    panel=Polygon(panel.exterior.coords,[mouth.exterior.coords])
                    # Outer bottom outward -Y; inner bottom outward +Y.
                    for tr in shapely.constrained_delaunay_triangles(orient(panel,1)).geoms:
                        q=np.asarray(orient(tr,1).exterior.coords)[:3]
                        if side=='inner':q=q[::-1]
                        tris.append([xyz(v,a0) for v in q])
                else:
                    # Descending outer and ascending inner traverse clockwise in section.
                    q=np.array([[*a,z0],[*b,z0],[*c,z1],[*d1,z1]])
                    if side=='camera':tris.extend([q[[0,1,2]],q[[0,2,3]]])
                    else:tris.extend([q[[0,2,1]],q[[0,3,2]]])
    bands(outer,body,'outer');bands([outer[-1],inner[0]],body,'lip');bands(inner,body,'inner')
    bands(cam,camera,'camera')
    # The collar ring is exterior upward and inner downward. Tunnel normals point into hole.
    tunnel=[(o,port_ring(bevel)),(o-bevel,port_ring(0)),(i+bevel,port_ring(0)),(i,port_ring(bevel))]
    if wall_builder is not None:tris.extend(wall_builder.connect(o,i,w,h))
    for (s0,r0),(s1,r1) in (zip(tunnel,tunnel[1:]) if wall_builder is None else []):
        for k in range(len(r0)):
            j=(k+1)%len(r0);a,b,c1,d1=xyz(r0[k],s0),xyz(r0[j],s0),xyz(r1[j],s1),xyz(r1[k],s1)
            tris.extend([[a,b,c1],[a,c1,d1]])
    m=base.mesh(tris)
    if not m.is_watertight or m.volume<=0:raise ValueError('shell topology failed')
    return m


def phone_source(profile):
    """Use accepted R001 v2.2/R004 v2.1, not the historical phone meshes.
    R001 imports its own legacy primitives as `model`; resolve that import
    explicitly, then restore the caller's module binding even on failure.
    """
    if profile==PRESETS['iphone-15']:
        previous=sys.modules.get('model')
        sys.modules['model']=base
        try:return load('r011_phone_v22','iphone-15/model_v22.py')
        finally:
            if previous is None:sys.modules.pop('model',None)
            else:sys.modules['model']=previous
    if profile==PRESETS['iphone-15-plus']:
        return load('r011_phone_plus_v21','iphone-15-plus/model_v21.py')
    raise ValueError('assembled preview needs a supported profile')


def build(profile=Profile(),finish='clear',*,phone=False,phone_color='blue',screen='on',**kwargs):
    m=shell(profile,**kwargs)
    m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
    rgb,rough,trans,ior,tint=MATERIALS[finish]
    linear=[((x/255+.055)/1.055)**2.4 if x>10 else x/3294.6 for x in rgb]
    m.visual=TextureVisuals(material=PBRMaterial(name='Case_'+finish,baseColorFactor=[*linear,1],
                                                  metallicFactor=0,roughnessFactor=rough,doubleSided=False))
    s=trimesh.Scene();s.add_geometry(m,node_name='Case shell',geom_name='Case shell')
    if phone:
        source=phone_source(profile)
        for name,obj in source.build(phone_color,screen).geometry.items():
            s.add_geometry(obj.copy(),node_name='Phone / '+name,geom_name='Phone / '+name)
    return s


def export(profile=Profile(),finish='clear',*,phone=False,**kw):
    scene=build(profile,finish,phone=phone,**kw)
    s=base.glb_scene(scene,display_m=(.07121,.15434) if profile==PRESETS['iphone-15-plus'] else (.06508,.14109))
    # Volume and real transmission, not alpha blending. Thickness is a representative
    # wall thickness for raster renderers; actual mesh thickness varies by surface.
    def extensions(tree):
        _,_,tr,ior,tint=MATERIALS[finish]
        if tr==0:return
        ext=['KHR_materials_transmission','KHR_materials_ior','KHR_materials_volume']
        tree['extensionsUsed']=sorted(set(tree.get('extensionsUsed',[]))|set(ext))
        for mat in tree['materials']:
            if mat.get('name')!='Case_'+finish:continue
            mat['extensions']={'KHR_materials_transmission':{'transmissionFactor':tr},
                               'KHR_materials_ior':{'ior':ior},
                               'KHR_materials_volume':{'thicknessFactor':kw.get('back',1.45)/1000,
                                                       'attenuationDistance':.008,
                                                       'attenuationColor':list(tint)}}
    return s.export(file_type='glb',include_normals=True,tree_postprocessor=extensions)


if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--finish',choices=MATERIALS,default='clear');a.add_argument('--out',type=Path,required=True)
    a.add_argument('--phone',action='store_true');a.add_argument('--phone-color',choices=base.COLORS,default='blue');a.add_argument('--screen',choices=['on','off'],default='on')
    a.add_argument('--wall',type=float,default=1.5);a.add_argument('--back',type=float,default=1.45);a.add_argument('--clearance',type=float,default=.65);a.add_argument('--lip',type=float,default=1.05)
    a.add_argument('--dense',action='store_true');a.add_argument('--profile',choices=PRESETS,default='iphone-15');p=a.parse_args();p.out.parent.mkdir(parents=True,exist_ok=True)
    p.out.write_bytes(export(PRESETS[p.profile],p.finish,phone=p.phone,phone_color=p.phone_color,screen=p.screen,wall=p.wall,back=p.back,clearance=p.clearance,lip=p.lip,dense=p.dense))
