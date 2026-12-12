"""R005: iPhone 15 Pro exterior visual proxy, international layout.
Millimetres in construction, metres Z-up authoring and Y-up GLB.
No external images, mesh or CAD; uses shared verified solid primitives.
"""
import argparse
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import trimesh
from PIL import Image
from shapely.geometry import Polygon, Point
from shapely.affinity import translate
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r002_helpers',ROOT.parent/'iphone-13'/'model.py')
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
base=helper.base
W,H,D=70.60,146.61,8.25
DW,DH=65.08,141.09
GW,GH=68.60,144.61
COLORS={
    'natural':((171,165,152),(162,155,143)),
    'blue':((49,57,70),(65,73,86)),
    'white':((231,231,227),(199,201,200)),
    'black':((49,49,49),(67,66,65)),
}
# Drawing 2023-10-10: measured body/optical features, approximate minor contours.
FRAME=((-4.045,.95),(-3.99,.81),(-3.62,.32),(-3.07,.06),(-2.46,0),(2.46,0),(3.07,.06),(3.62,.32),(3.99,.81),(4.045,.95))
CORNER=12.36
PORTS=tuple(-(11.20+2.25*i) for i in range(5))+tuple(11.20+2.25*i for i in range(3))
LENSES=tuple((x-W/2,H/2-y) for x,y in ((14.17,14.17),(14.17,33.41),(32.16,23.79)))
ISLAND_Y=H/2-7.67
RECEIVER_Y=H/2-1.42
Z=D/2
PLATEAU=Z+2.05
RIM_TOP=Z+3.78


def brushed_texture():
    """Fine deterministic, neutral sRGB striations along the frame tangent."""
    rng=np.random.default_rng(5015)
    a=rng.normal(0,1,512);a=.6*a+.4*np.roll(a,1)
    y=np.arange(512)
    lum=np.clip(247+2.7*a+1.6*np.sin(y*.56),233,255).astype('uint8')
    return Image.fromarray(np.broadcast_to(lum[:,None,None],(512,32,3)).copy())


def build(color='natural',screen='off',profile=None):
    profile=profile or {}
    W,H,D=profile.get('dimensions',(70.60,146.61,8.25))
    DW,DH=profile.get('display',(65.08,141.09))
    GW,GH=profile.get('glass',(68.60,144.61))
    CORNER=profile.get('corner',12.36)
    FRAME=profile.get('frame',globals()['FRAME'])
    PORTS=profile.get('ports',globals()['PORTS'])
    COLORS=profile.get('colors',globals()['COLORS'])
    LENSES=tuple((x-W/2,H/2-y) for x,y in ((14.17,14.17),(14.17,33.41),(32.16,23.79)))
    ISLAND_Y=H/2-profile.get('island_from_top',7.67)
    RECEIVER_Y=H/2-profile.get('receiver_from_top',1.42)
    Z=D/2;PLATEAU=Z+2.05
    lens_scale=profile.get('lens_scale',1.)
    if color not in COLORS or screen not in ('off','on'):raise ValueError('invalid color or display state')
    back,metal=COLORS[color];s=trimesh.Scene();materials={}
    def mat(rgb,metallic=0.,rough=.35):
        key=(rgb,metallic,rough)
        if key not in materials:
            linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
            materials[key]=PBRMaterial(name='pro_'+str(len(materials)),baseColorFactor=[*linear,1],metallicFactor=metallic,roughnessFactor=rough)
        return materials[key]
    def put(name,m,material,loc=(0,0,0),rot=None):
        if rot is not None:m.apply_transform(trimesh.transformations.rotation_matrix(*rot))
        m.apply_translation(loc);m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material);s.add_geometry(m,node_name=name,geom_name=name)
    def plate(name,w,h,r,z0,z1,b,material,loc=(0,0,0),rot=None):
        b=min(b,(z1-z0)*.49,r*.7)
        put(name,base.loft(w,h,r,[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]),material,loc,rot)
    def ring(name,p,material,loc,rot=None,n=96):put(name,base.revolved(list(p),n),material,loc,rot)
    # True blind pockets in the bottom wall, rather than black painted dots.
    port=Polygon(base.outline(8.7,2.65,1.31,12))
    holes=[(port,2.1)]+[(Point(x,0).buffer(.675,quad_segs=12),.9) for x in PORTS]
    linear=[((c/255+.055)/1.055)**2.4 for c in metal]
    titanium=PBRMaterial(name=profile.get('frame_material_name','Brushed titanium'),baseColorFactor=[*linear,1],baseColorTexture=profile.get('frame_texture',brushed_texture)(),metallicFactor=.82,roughnessFactor=profile.get('frame_roughness',.34))
    frame=base.loft(W,H,CORNER,FRAME,holes)
    if 'frame_cutout' in profile:frame=profile['frame_cutout'](frame,profile)
    put('Titanium enclosure',frame,titanium)
    m=s.geometry['Titanium enclosure'];m.visual=TextureVisuals(uv=frame_uv(m.vertices,(H,D)),material=titanium)
    plate('Rear matte glass',GW,GH,CORNER-1,Z-.135,Z,.035,mat(back,0,.39))
    # Flush, non-overlapping front regions; no floating sensor overlay.
    glass=mat((10,13,17),.04,.17)
    display=Polygon(base.outline(DW,DH,profile.get('display_corner',9.60)));island=translate(Polygon(base.outline(profile.get('island_width',20.69),6.07,3.025)),yoff=ISLAND_Y)
    slit=translate(Polygon(base.outline(14.20,.36,.175)),yoff=RECEIVER_Y)
    put('Front black glass',helper.apertured_glass(GW,GH,CORNER-1,-Z,-Z+.135,[display,slit]),glass)
    put('OLED active area',helper.extrude(display.difference(island),-Z,-Z+.135),glass)
    if screen=='on':
        im=profile.get('wallpaper',lambda c:base.wallpaper())(color);m=s.geometry['OLED active area']
        m.visual=TextureVisuals(uv=display_uv(m.vertices,(DW,DH)),material=PBRMaterial(name='Original illuminated display',baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.65]*3,baseColorFactor=[1.]*4,metallicFactor=0,roughnessFactor=.22))
    put('Dynamic Island sensor mask',helper.extrude(island,-Z,-Z+.135),glass if screen=='off' else mat((2,3,5),0,.19))
    front=(math.pi,[1,0,0]);ring('Front camera optical glass',[(0,0),(1.05,0),(1.05,.006),(0,.006)],mat((12,19,29),.20,.13),(7.1,ISLAND_Y,-Z),front)
    ring('Front camera pupil',[(0,0),(.46,0),(.44,.008),(0,.009)],mat((26,42,66),.25,.085),(7.1,ISLAND_Y,-Z-.006),front)
    plate('Receiver slit',14.18,.34,.165,-Z+.045,-Z+.065,.007,mat((2,4,6),0,.62),(0,RECEIVER_Y,0))
    for i in range(25):
        ring('Receiver mesh '+str(i),[(0,0),(.073,0),(.073,.007),(0,.007)],mat((44,49,54),0,.7),(-6+i*.5,RECEIVER_Y,-Z+.04),front,12)
    # Rear plateau blends from an almost-square footprint into the raised top.
    cx=(1.04+45.22)/2-W/2;cy=H/2-(1.04+46.54)/2
    put('Camera glass plateau',base.loft(44.18,45.50,13.2,[(Z-.02,.02),(Z+.01,0)]+[(Z+2.05*(.5-.5*math.cos(t*math.pi)),3.66*t) for t in np.linspace(.035,1,25)]),mat(tuple(min(255,round(c*1.025)) for c in back),0,.33),(cx,cy,0))
    # Same 16.20 mm exterior diameter, different visible optical apertures.
    def optical(name,shape,material,loc):
        if 'optical_finish' in profile:shape,material=profile['optical_finish'](name,shape,material,mat)
        if lens_scale!=1.:
            shape=[(r,z*lens_scale) for r,z in shape]
            loc=(loc[0],loc[1],PLATEAU+(loc[2]-PLATEAU)*lens_scale)
        ring(name,shape,material,loc)
    for i,((x,y),pupil) in enumerate(zip(LENSES,profile.get('pupils',(1.48,2.08,1.83))),1):
        p=f'Lens {i} '
        optical(p+'titanium rim',[(7.16,0),(7.68,0),(7.99,.18),(8.10,.36),(8.10,1.38),(7.96,1.60),(7.79,1.73),(7.35,1.73),(7.14,1.54),(7.08,.22)],mat(metal,.87,.23),(x,y,PLATEAU))
        optical(p+'black surround',[(7.08,0),(7.36,0),(7.36,.18),(7.24,.35),(7.08,.37)],mat((7,9,13),.10,.25),(x,y,PLATEAU+1.10))
        optical(p+'optical stack',[(3.36,0),(7.08,0),(7.08,.08),(6.96,.14),(6.50,.19),(5.75,.215),(4.80,.205),(3.90,.17),(3.36,.14)],mat((7,10,15),.13,.115),(x,y,PLATEAU+1.08))
        optical(p+'inner optical cone',[(pupil+.20,0),(3.36,0),(3.36,.14),(3.10,.18),(2.8,.21),(pupil+.20,.29)],mat((23,31,45),.28,.19),(x,y,PLATEAU+1.08))
        optical(p+'inner lens',[(0,0),(pupil,0)]+[(pupil*math.cos(t),.27+.33*math.sin(t)) for t in np.linspace(0,math.pi/2,19)],mat((21,35,62),.56,.075),(x,y,PLATEAU+1.08))
        optical(p+'aperture lip',[(pupil,0),(pupil+.20,0),(pupil+.20,.016),(pupil+.09,.035),(pupil,.035)],mat((5,7,10),.12,.25),(x,y,PLATEAU+1.354))
    fx,fy=32.16-W/2,H/2-10.22
    ring('Flash bezel',[(2.91,0),(3.46,0),(3.46,.13),(3.32,.23),(3.05,.23),(2.91,.11)],mat(metal,.65,.26),(fx,fy,PLATEAU-.01))
    ring('Flash diffuser',[(0,0),(3.05,0),(3.05,.12),(2.85,.22),(2.35,.27),(0,.29)],mat((231,228,218),0,.34),(fx,fy,PLATEAU))
    for i,r in enumerate((.95,1.75,2.55)):
        ring('Flash Fresnel lip '+str(i),[(r-.065,0),(r+.065,0),(r+.055,.02),(r-.055,.02)],mat((221,218,204),0,.29),(fx,fy,PLATEAU+(.29 if r<2.35 else .26)))
    # LiDAR is a separate flat dark optical window, not a fourth lens.
    lx,ly=32.16-W/2,H/2-profile.get('lidar_from_top',37.3)
    ring('LiDAR surround',[(2.94,0),(3.20,0),(3.20,.045),(2.94,.045)],mat((51,49,47),.10,.35),(lx,ly,PLATEAU))
    ring('LiDAR cover',[(0,0),(2.94,0),(2.94,.042),(0,.042)],mat((14,13,17),.04,.20),(lx,ly,PLATEAU+.004))
    mx,my=profile.get('mic_x',37.95)-W/2,H/2-profile.get('mic_y',33.86)
    ring('Rear microphone rim',[(.20,0),(.375,0),(.375,.028),(.20,.028)],mat(metal,.65,.3),(mx,my,PLATEAU))
    ring('Rear microphone aperture',[(0,0),(.20,0),(.20,.014),(0,.014)],mat((12,14,16),0,.7),(mx,my,PLATEAU+.006),n=32)
    # Action button replaces the mute lever; positions are independent of body scale.
    controls=profile.get('controls',(('Power',-1,56.17,17.70,2.66),('Action',1,31.67,6.04,2.66),('Volume up',1,45.22,11.20,2.66),('Volume down',1,59.42,11.20,2.66)))
    for name,side,from_top,length,width in controls:
        rot=(side*math.pi/2,[0,1,0]);loc=(side*W/2,H/2-from_top,0)
        plate(name+' gasket',width+.20,length+.20,.83,-.025,.028,.018,mat((42,43,43),0,.62),loc,rot)
        plate(name,width,length,.80,.027,.45,.12,mat(metal,.79,.32),loc,rot)
    if 'control_parts' in profile:profile['control_parts'](profile,back,metal,mat,put,plate)
    side=(math.pi/2,[0,1,0]);yy=H/2-profile.get('sim_from_top',87.05)
    plate('SIM tray perimeter',2.76,16.14,1.31,-.015,.016,.007,mat((42,43,44),0,.58),(W/2,yy,0),side)
    plate('SIM tray',2.51,15.87,1.20,.014,.028,.006,mat(metal,.77,.34),(W/2,yy,0),side)
    ring('SIM eject mark',[(0,0),(.36,0),(.36,.012),(0,.012)],mat((24,25,26),0,.7),(W/2+.03,yy-5.65,0),side,24)
    frame=SimpleNamespace(dimensions=(W,H,D),frame_profile=FRAME)
    for i,(nx,ny,centre) in enumerate(profile.get("antennas",((1,0,55.0),(-1,0,55.0),(1,0,-55.0),(-1,0,-55.0),(0,1,-20.3),(0,-1,22.0))),1):
        put('Antenna separator '+str(i),helper.edge_band(frame,nx,ny,centre,.72),mat(tuple(round(c*.79) for c in metal),0,.46))
    bottom=(math.pi/2,[1,0,0])
    plate('USB dark recess floor',8.4,2.4,1.16,-.02,.04,.025,mat((14,17,19),0,.65),(0,-H/2+2.1,0),bottom)
    socket=Polygon(base.outline(8.61,2.56,1.265),[base.outline(7.85,1.83,.9)])
    put('USB connector inner sleeve',helper.extrude(socket,0,.92),mat((126,126,126),.75,.28),(0,-H/2+1.,0),bottom)
    plate('USB tongue',6.5,.58,.26,-.02,1.46,.12,mat((45,46,48),.1,.45),(0,-H/2+2.06,0),bottom)
    for i,x in enumerate(PORTS,1):
        ring('Acoustic cavity '+str(i),[(0,0),(.58,0),(.58,.06),(0,.06)],mat((20,23,25),0,.8),(x,-H/2+.86,0),bottom,32)
        put('Acoustic grille '+str(i),helper.acoustic_grille(.61),mat((42,45,48),.25,.58),(x,-H/2+.24,0),bottom)
    for i,x in enumerate(profile.get("screws",(-7.08,7.08)),1):
        ring('Bottom fastener '+str(i),[(0,0),(.75,0),(.75,.025),(.69,.035),(0,.035)],mat((133,133,132),.80,.28),(x,-H/2+.004,0),bottom,48)
        star=Polygon([(math.cos(a)*r,math.sin(a)*r) for a,r in [(k*math.tau/10,.33 if k%2==0 else .19) for k in range(10)]])
        put('Fastener drive '+str(i),helper.extrude(star,0,.012),mat((24,26,28),0,.53),(x,-H/2-.032,0),bottom)
    return s


def display_uv(v,display=(DW,DH)):return np.clip(np.column_stack((.5-v[:,0]/(display[0]/1000),.5+v[:,2]/(display[1]/1000))),0,1)
def frame_uv(v,dimensions=(H,D)):return np.clip(np.column_stack((.5+v[:,2]/(dimensions[0]/1000),.5+v[:,1]/(dimensions[1]/1000))),0,1)


def glb_scene(s,display=(DW,DH),dimensions=(H,D)):
    t=s.copy()
    for name,m in list(t.geometry.items()):
        shaded=trimesh.graph.smooth_shade(m,angle=math.radians(35),facet_minarea=15)
        uv=frame_uv(shaded.vertices,dimensions) if name=='Titanium enclosure' else display_uv(shaded.vertices,display) if m.visual.uv is not None else None
        shaded.visual=TextureVisuals(uv=uv,material=m.visual.material);t.geometry[name]=shaded
    t.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]));return t


def validate(s,dimensions=(W,H,D)):
    W,H,D=dimensions
    for name,m in s.geometry.items():
        assert np.isfinite(m.vertices).all() and (m.area_faces>1e-14).all(),name
        assert m.is_watertight and m.is_winding_consistent and m.volume>0,name
    f=s.geometry['Titanium enclosure'];assert np.allclose(f.extents,[W/1000,8.09/1000,H/1000],atol=1e-8),f.extents
    assert np.isclose(s.geometry['Front black glass'].bounds[1,1]-s.geometry['Rear matte glass'].bounds[0,1],D/1000)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='natural');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone15pro.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
