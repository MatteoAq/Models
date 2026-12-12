"""R008B: iPhone 17 Pro exterior visualization proxy, international layout.
Measured major dimensions; local contours and finish are visual estimates.
Integral aluminum plateau and genuine blind seat for Ceramic Shield insert.
Construction mm; authoring metres Z-up; GLB metres Y-up. No copied CAD/art.
"""
import argparse
import importlib.util
import math
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image
from shapely.geometry import Polygon, Point
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r007_pro',ROOT.parent/'iphone-16-pro'/'model.py')
pro=importlib.util.module_from_spec(spec);spec.loader.exec_module(pro)
family=pro.family;base=family.base;helper=family.helper
W,H,D=71.85,150.01,8.75
DW,DH=66.57,144.73
GW,GH=69.45,147.61
Z=D/2
COLORS={'orange':((246,139,79),(241,126,60)), 'silver':((241,241,239),(219,222,225)), 'deep-blue':((56,73,99),(59,77,105))}
# Apple drawing sheet 1. Plate/pocket outline estimated from rear photography.
CORNER=12.65
FRAME=((-Z+.135,1.20),(-4.15,.85),(-3.80,.43),(-3.25,.10),(-2.86,0),(2.86,0),(3.25,.10),(3.80,.40),(4.15,.86),(Z,1.35))
PORTS=tuple(W/2-x for x in (*np.linspace(13.65,22.67,5),*np.linspace(47.43,56.45,5)))
LENSES=((14.37,14.37),(14.37,33.61),(32.36,23.99))
PLATEAU_HEIGHT=2.55;RIM_PROTRUSION=4.43
PLATEAU=(68.90,46.8,12.0,0,H/2-24.95)
INSERT=(64.10,H-53.1,10.2,0,(3.8-49.3)/2)
POCKET_DEPTH=.48
CONTROL_Y=H/2-98.40


def wallpaper(color):
    """Original sculptural gradients using the device's palette."""
    h,w=768,354;y,x=np.mgrid[0:h,0:w];x=x/w-.5;y=y/h
    tint=np.array(COLORS[color][0],float);c=np.broadcast_to(np.array([9.,13.,20.]),(h,w,3)).copy()
    for cx,cy,rx,ry in ((-.28,.13,.69,.43),(.40,.48,.78,.50),(-.28,.92,.72,.52)):
        d=np.sqrt(((x-cx)/rx)**2+((y-cy)/ry)**2);a=np.clip((1-d)*120,0,1)
        tone=.12+.40*(1-d)+.34*np.exp(-((d-.84)/.12)**2)
        rgb=tone[:,:,None]*tint+np.array([8,12,17])
        c=c*(1-a[:,:,None])+rgb*a[:,:,None]
    return Image.fromarray(np.clip(c,0,255).astype('uint8'))


def optics(name,shape,material,mat):
    shape,material=pro.optical_finish(name,shape,material,mat)
    if name.endswith('optical stack'):
        shape=[(3.36,0),(7.08,0),(7.08,.04),(6.96,.14),(6.50,.24),(5.75,.315),(4.80,.29),(3.90,.21),(3.36,.15)]
        material=mat((10,15,23),.83,.085)
    elif name.endswith('inner optical cone'):
        material=mat((19,30,51),.83,.09)
    elif name.endswith('inner lens'):
        material=mat((22,40,70),.94,.055)
    return shape,material


def profile(overrides=None):
    cfg={**pro.PROFILE,'dimensions':(W,H,D),'display':(DW,DH),'glass':(GW,GH),'corner':CORNER,
            'display_corner':10.01,'colors':COLORS,'ports':PORTS,'frame':FRAME,'frame_material_name':'Anodized aluminum',
            'frame_roughness':.30,'control_y':CONTROL_Y,'island_width':20.76,'island_from_top':7.99,
            'receiver_from_top':1.48,'wallpaper':wallpaper,'optical_finish':optics,'lens_scale':(RIM_PROTRUSION-PLATEAU_HEIGHT)/1.73,
            'controls':(('Power',-1,55.53,17.70,2.66),('Action',1,34.28,6.90,2.66),('Volume up',1,48.43,11.20,2.66),('Volume down',1,62.63,11.20,2.66)),
            'sim_from_top':114.19,'screws':(W/2-28.90,W/2-42.92),
            'antennas':((1,0,H/2-16.2),(-1,0,H/2-16.2),(1,0,-H/2+16.2),(-1,0,-H/2+16.2),),
            'plateau':PLATEAU,'insert':INSERT,'sensor_x':58.03,'mic_diameter':1.05,'port_radius':.78,'grille_radius':.71}
    if overrides:cfg.update(overrides)
    return cfg


def ring_outline(spec,inset=0):
    w,h,r,x,y=spec
    return base.outline(w-2*inset,h-2*inset,r-inset)+[x,y]


def integrated_shell(cfg):
    """Retriangulate rear cap with two disjoint boundary loops, then close each
    with outward-wound walls and caps. Plateau is part of same connected solid.
    No CSG dependencies or coplanar exterior overlays.
    """
    W,H,D=cfg['dimensions'];Z=D/2;FRAME=cfg['frame'];CORNER=cfg['corner'];PORTS=cfg['ports'];PLATEAU=cfg['plateau'];INSERT=cfg['insert']
    holes=[(Polygon(base.outline(8.7,2.65,1.31,12)),2.1)]+[(Point(x,0).buffer(cfg['port_radius'],quad_segs=12),.9) for x in PORTS]
    m=base.loft(W,H,CORNER,FRAME,holes)
    m=pro.cut_control(m,cfg)
    t=m.triangles;mask=np.all(np.isclose(t[:,:,2],Z,atol=1e-8),axis=1)
    outer=base.outline(W-2*FRAME[-1][1],H-2*FRAME[-1][1],CORNER-FRAME[-1][1])
    plateau=ring_outline(PLATEAU);seat=ring_outline(INSERT)
    op,pp,sp=map(Polygon,(outer,plateau,seat))
    assert op.contains(pp) and op.contains(sp) and pp.disjoint(sp),(op.contains(pp),op.contains(sp),pp.distance(sp))
    faces=list(t[~mask])+list(base.triangulate(Polygon(outer,[plateau,seat]),Z))
    def join(a,b,za,zb):
        for j in range(len(a)):
            k=(j+1)%len(a);q=np.array([[*a[j],za],[*a[k],za],[*b[k],zb],[*b[j],zb]])
            for tri in (q[[0,1,2]],q[[0,2,3]]):faces.append(tri)
    prev=plateau;last=Z
    for u in np.linspace(.035,1,30):
        q=ring_outline(PLATEAU,3.8*u);z=Z+PLATEAU_HEIGHT*(.5-.5*math.cos(math.pi*u))
        join(prev,q,last,z);prev,last=q,z
    faces+=list(base.triangulate(Polygon(prev),last))
    floor=ring_outline(INSERT,.075);join(seat,floor,Z,Z-POCKET_DEPTH)
    faces+=list(base.triangulate(Polygon(floor),Z-POCKET_DEPTH))
    return base.mesh(faces)


def build(color='orange',screen='off',overrides=None):
    cfg=profile(overrides);s=family.build(color,screen,cfg);back,metal=COLORS[color]
    W,H,D=cfg['dimensions'];Z=D/2;FRAME=cfg['frame'];PORTS=cfg['ports'];INSERT=cfg['insert'];sensor_x=cfg['sensor_x']
    def mat(name,rgb,m=0.,r=.35):
        linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
        return PBRMaterial(name=name,baseColorFactor=[*linear,1],metallicFactor=m,roughnessFactor=r)
    def replace(name,m,material,loc=(0,0,0),rot=None):
        if rot is not None:m.apply_transform(trimesh.transformations.rotation_matrix(*rot))
        m.apply_translation(loc);m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material)
        if name in s.geometry:s.geometry[name]=m
        else:s.add_geometry(m,node_name=name,geom_name=name)
    s.delete_geometry(['Titanium enclosure','Rear matte glass','Camera glass plateau'])
    replace('Aluminum unibody with integral camera plateau',integrated_shell(cfg),mat('Satin anodized aluminum',metal,.78,.37))
    # Glass fits within the real blind seat; slight seam and subtle rounded perimeter.
    w,h,r,x,y=INSERT
    replace('Rear Ceramic Shield insert',base.loft(w-.20,h-.20,r-.10,[(Z-POCKET_DEPTH+.03,.07),(Z-POCKET_DEPTH+.09,0),(Z-.09,0),(Z-.025,.065)]),mat('Matte Ceramic Shield',back,0,.37),(x,y,0))
    # Shared 16.2 mm optical groups moved to measured 17 Pro positions and height.
    for i,((ox,oy),(nx,ny)) in enumerate(zip(((14.17,14.17),(14.17,33.41),(32.16,23.79)),LENSES),1):
        for name,m in list(s.geometry.items()):
            if name.startswith(f'Lens {i} '):
                m.apply_translation([(nx-ox)/1000,-.0005,(oy-ny)/1000])
                if name.endswith('titanium rim'):
                    m.visual=TextureVisuals(material=mat('Polished anodized lens rim',metal,.91,.23))
                    s.delete_geometry(name);new=name.replace('titanium','aluminum')
                    s.add_geometry(m,node_name=new,geom_name=new)
    # Shift flash and rear sensors across the plateau, keeping each distinct from optics.
    for name in list(s.geometry):
        if name.startswith('Flash '):s.geometry[name].apply_translation([(sensor_x-32.16)/1000,-.0005,(10.22-13.82)/1000])
        if name.startswith('LiDAR '):s.geometry[name].apply_translation([(sensor_x-32.16)/1000,-.0005,(cfg['lidar_from_top']-34.16)/1000])
        if name.startswith('Rear microphone '):s.geometry[name].apply_translation([(sensor_x-cfg['mic_x'])/1000,-.0005,(cfg['mic_y']-23.99)/1000])
    # Actual 6.65 mm sensor, 6.80 mm flash and 1.05 mm microphone outside diameters.
    for prefix,factor,cx,cy in [('Flash ',6.80/6.92,sensor_x,13.82),('LiDAR ',6.65/6.40,sensor_x,34.16),('Rear microphone ',cfg['mic_diameter']/.75,sensor_x,23.99)]:
        for name,m in s.geometry.items():
            if name.startswith(prefix):
                c=np.array([(cx-W/2)/1000,0,(H/2-cy)/1000]);m.vertices=(m.vertices-c)*[factor,1,factor]+c
    # Broad top dielectric window, following curved cross-section. The dark tone
    # is restrained rather than a black stripe on the bright finish.
    from types import SimpleNamespace
    replace('Top RF window',helper.edge_band(SimpleNamespace(dimensions=(W,H,D),frame_profile=FRAME),0,1,0,cfg.get('rf_width',39.6)),mat('Top dielectric window',tuple(round(c*.83) for c in metal),0,.43))
    # Bottom holes match the diameter called out for the 17 Pro; true perforated disks.
    for i,x in enumerate(PORTS,1):
        replace('Acoustic grille '+str(i),helper.acoustic_grille(cfg['grille_radius']),mat('Acoustic mesh',(38,41,43),.35,.53),(x,-H/2+.24,0),(math.pi/2,[1,0,0]))
    return s


def glb_scene(s,display=(DW,DH)):return base.glb_scene(s,display_m=tuple(v/1000 for v in display))


def validate(s,dimensions=(W,H,D)):
    W,H,D=dimensions
    for name,m in s.geometry.items():
        assert np.isfinite(m.vertices).all() and (m.area_faces>1e-14).all(),name
        assert m.is_watertight and m.is_winding_consistent and m.volume>0,name
    f=s.geometry['Aluminum unibody with integral camera plateau'];assert len(f.split())==1
    assert np.allclose(f.extents,[W/1000,(D-.135+PLATEAU_HEIGHT)/1000,H/1000],atol=1e-8),f.extents
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='orange');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone17pro.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
