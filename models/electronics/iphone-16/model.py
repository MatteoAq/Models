"""R006A: iPhone 16 exterior visual proxy, international layout.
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
from shapely.geometry import Polygon, Point
from shapely.geometry.polygon import orient
import shapely
from shapely.affinity import translate
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r002_helpers',ROOT.parent/'iphone-13'/'model.py')
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
base=helper.base
W,H,D=71.63,147.64,7.81
DW,DH=65.08,141.09
GW,GH=69.63,145.64
# Approximate sRGB material tints from product photography: back, aluminium, raised glass.
COLORS={
    'ultramarine':((129,145,232),(85,98,195),(58,72,194)),
    'teal':((157,199,192),(91,154,149),(90,157,150)),
    'pink':((236,148,185),(206,94,145),(212,105,154)),
    'white':((238,237,235),(209,211,213),(230,231,231)),
    'black':((44,46,49),(52,54,57),(42,44,47)),
}
# Measured main envelope, camera and controls; local contour approximation.
FRAME=((-3.77,.81),(-3.50,.40),(-3.09,.13),(-2.61,.02),(-2.12,0),(2.12,0),(2.61,.02),(3.09,.13),(3.50,.40),(3.77,.81))
CORNER=12.4
# Drawing bottom view runs front-left to front-right: reverse X for rear coordinates.
PORTS=tuple(W/2-x for x in (19.75,22.005,24.26,47.37,49.625,51.88,54.135,56.39))
LENSES=tuple((13.62-W/2,H/2-y) for y in (13.62,31.34))
ISLAND_Y=H/2-8.18
RECEIVER_Y=H/2-1.43
Z=D/2
PLATEAU=Z+1.85
RIM_TOP=Z+3.48
CONTROL_Y=H/2-96.23
CONTROL_WIDTH,CONTROL_LENGTH,CONTROL_DEPTH=3.03,17.1,.18


def camera_control_frame(profile=None):
    """Replace the left (rear-view) flat wall with a chamfered blind pocket.
    Local planar coordinates (rear-depth, height) have outward normal -X.
    This leaves the separately generated bottom pockets intact.
    """
    W,H,D=(profile or {}).get("dimensions",(71.63,147.64,7.81))
    CORNER=(profile or {}).get("corner",12.4)
    PORTS=(profile or {}).get("ports",globals()["PORTS"])
    CONTROL_Y=(profile or {}).get("control_y",globals()["CONTROL_Y"])
    port=Polygon(base.outline(8.7,2.65,1.31,12))
    holes=[(port,2.1)]+[(Point(x,0).buffer(.675,quad_segs=12),.9) for x in PORTS]
    frame=(profile or {}).get("frame",FRAME)
    flat=(profile or {}).get("flat",2.12)
    chamfer=(profile or {}).get("chamfer",.55)
    m=base.loft(W,H,CORNER,frame,holes)
    t=m.triangles
    mask=np.all(np.isclose(t[:,:,0],-W/2,atol=1e-8),axis=1)&np.all(np.abs(t[:,:,2])<=flat+1e-8,axis=1)
    assert mask.sum()==2,mask.sum()
    wall=Polygon(t[mask][0][:,[2,1]]).union(Polygon(t[mask][1][:,[2,1]]))
    # The lip must remain within the flat band. Chamfer widens by .55 mm each side.
    outer=base.outline(CONTROL_WIDTH+2*chamfer,CONTROL_LENGTH+2*chamfer,(CONTROL_WIDTH+2*chamfer)/2-.005,20)+[0,CONTROL_Y]
    inner=base.outline(CONTROL_WIDTH,CONTROL_LENGTH,CONTROL_WIDTH/2-.005,20)+[0,CONTROL_Y]
    assert wall.contains(Polygon(outer))
    panel=Polygon(wall.exterior.coords,[outer])
    def xyz(q,d=0):return [-W/2+d,q[1],q[0]]
    faces=list(t[~mask])
    for tri in shapely.constrained_delaunay_triangles(orient(panel,1)).geoms:
        faces.append([xyz(q) for q in list(orient(tri,1).exterior.coords)[:3]])
    for j in range(len(outer)):
        k=(j+1)%len(outer)
        a,b,c,d=xyz(outer[j]),xyz(outer[k]),xyz(inner[k],CONTROL_DEPTH),xyz(inner[j],CONTROL_DEPTH)
        faces.extend([[a,b,c],[a,c,d]])
    for tri in shapely.constrained_delaunay_triangles(Polygon(inner)).geoms:
        faces.append([xyz(q,CONTROL_DEPTH) for q in list(orient(tri,1).exterior.coords)[:3]])
    return base.mesh(faces)


def control_bezel(chamfer=.55):
    """Closed thin metallic chamfer liner inside the machined recess.
    Faces sit just above the frame's chamfer, with the rim below the housing surface.
    """
    rings=[]
    lip=.49 if chamfer==.55 else chamfer-.06
    for pad,z in ((lip,-.012),(.055,-.155),(.055,-.18),(lip,-.04)):
        w,h=CONTROL_WIDTH+2*pad,CONTROL_LENGTH+2*pad
        rings.append(np.column_stack((base.outline(w,h,w/2-.005,20),np.full(84,z))))
    t=[]
    for a,b in zip(rings,rings[1:]+rings[:1]):
        for j in range(len(a)):
            k=(j+1)%len(a);t.extend([[a[j],a[k],b[k]],[a[j],b[k],b[j]]])
    return base.mesh(t)


def build(color='ultramarine',screen='off',profile=None):
    profile=profile or {}
    W,H,D=profile.get('dimensions',(71.63,147.64,7.81))
    DW,DH=profile.get('display',(65.08,141.09))
    GW,GH=profile.get('glass',(69.63,145.64))
    CORNER=profile.get('corner',12.4)
    PORTS=profile.get('ports',globals()['PORTS'])
    LENSES=tuple((13.62-W/2,H/2-y) for y in (13.62,31.34))
    ISLAND_Y=H/2-profile.get("island_from_top",8.18); RECEIVER_Y=H/2-profile.get("receiver_from_top",1.43)
    Z=D/2; rise=profile.get("plateau_height",1.85); PLATEAU=Z+rise
    frame_profile=profile.get("frame",FRAME)
    palette=profile.get("colors",COLORS)
    finish=profile.get("finish",{})
    CONTROL_Y=profile.get('control_y',globals()['CONTROL_Y'])
    if color not in palette or screen not in ('off','on'):raise ValueError('invalid color or display state')
    back,metal,mesa=palette[color];s=trimesh.Scene();materials={}
    def mat(rgb,metallic=0.,rough=.35):
        key=(rgb,metallic,rough)
        if key not in materials:
            linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
            materials[key]=PBRMaterial(name='iphone16_'+str(len(materials)),baseColorFactor=[*linear,1],metallicFactor=metallic,roughnessFactor=rough)
        return materials[key]
    def put(name,m,material,loc=(0,0,0),rot=None):
        if rot is not None:m.apply_transform(trimesh.transformations.rotation_matrix(*rot))
        m.apply_translation(loc);m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material);s.add_geometry(m,node_name=name,geom_name=name)
    def plate(name,w,h,r,z0,z1,b,material,loc=(0,0,0),rot=None):
        b=min(b,(z1-z0)*.49,r*.7)
        put(name,base.loft(w,h,r,[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]),material,loc,rot)
    def ring(name,p,material,loc,rot=None,n=96):
        if name.startswith("Lens ") and "optical_finish" in profile:
            p,material=profile["optical_finish"](name,p,material,mat)
        put(name,base.revolved(list(p),n),material,loc,rot)
    put('Aluminium enclosure',camera_control_frame(profile),mat(metal,*finish.get("frame",(.72,.34))))
    # Glass and metal meet without coplanar exterior overlap.
    plate('Rear matte glass',GW,GH,CORNER-1,Z-.135,Z,.035,mat(back,*finish.get("back",(0,.39))))
    # Flush, non-overlapping front regions; no floating sensor overlay.
    glass=mat((10,13,17),.04,.17)
    display=Polygon(base.outline(DW,DH,profile.get("display_corner",9.13)));island=translate(Polygon(base.outline(profile.get("island_width",20.69),6.07,3.025)),yoff=ISLAND_Y)
    slit=translate(Polygon(base.outline(14.20,.36,.175)),yoff=RECEIVER_Y)
    put('Front black glass',helper.apertured_glass(GW,GH,CORNER-1,-Z,-Z+.135,[display,slit]),glass)
    put('OLED active area',helper.extrude(display.difference(island),-Z,-Z+.135),glass)
    if screen=='on':
        im=profile.get("wallpaper",base.wallpaper)();m=s.geometry['OLED active area']
        m.visual=TextureVisuals(uv=display_uv(m.vertices,(DW,DH)),material=PBRMaterial(name='Original illuminated display',baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.65]*3,baseColorFactor=[1.]*4,metallicFactor=0,roughnessFactor=.22))
    put('Dynamic Island sensor mask',helper.extrude(island,-Z,-Z+.135),glass if screen=='off' else mat((2,3,5),0,.19))
    front=(math.pi,[1,0,0]);ring('Front camera optical glass',[(0,0),(1.05,0),(1.05,.006),(0,.006)],mat((12,19,29),.20,.13),(7.1,ISLAND_Y,-Z),front)
    ring('Front camera pupil',[(0,0),(.46,0),(.44,.008),(0,.009)],mat((26,42,66),.25,.085),(7.1,ISLAND_Y,-Z-.006),front)
    plate('Receiver slit',14.18,.34,.165,-Z+.045,-Z+.065,.007,mat((2,4,6),0,.62),(0,RECEIVER_Y,0))
    for i in range(25):
        ring('Receiver mesh '+str(i),[(0,0),(.073,0),(.073,.007),(0,.007)],mat((44,49,54),0,.7),(-6+i*.5,RECEIVER_Y,-Z+.04),front,12)
    # The vertical capsule is distinctive: a tinted raised glass body, not a square island.
    left,right,top,bottom=profile.get("plateau_bounds",(1.09,26.16,1.25,43.72))
    cx=(left+right)/2-W/2;cy=H/2-(top+bottom)/2
    profiles=[(Z-.02,.02),(Z+.01,0)]+[(Z+rise*(.5-.5*math.cos(t*math.pi)),2.70*t) for t in np.linspace(.035,1,25)]
    put('Vertical camera glass plateau',base.loft(profile.get("plateau_width",25.07),profile.get("plateau_length",42.47),profile.get("plateau_radius",12.50),profiles),mat(mesa,*finish.get("plateau",(0,.25))),(cx,cy,0))
    for i,((x,y),pupil) in enumerate(zip(LENSES,(1.9,1.45)),1):
        p=f'Lens {i} '
        rim=tuple(min(255,round(.30*m+.70*b+12)) for m,b in zip(metal,back))
        rim_profile=[(7.16,0),(7.63,0),(7.91,.16),(8.0,.34),(8.0,1.30),(7.90,1.50),(7.75,1.63),(7.32,1.63),(7.13,1.45),(7.09,.22)]
        if 'rim_height' in profile:rim_profile=[(r,z*profile['rim_height']/1.63) for r,z in rim_profile]
        ring(p+'aluminium rim',rim_profile,mat(rim,*finish.get('rim',(.72,.19))),(x,y,PLATEAU))
        ring(p+'black surround',[(7.05,0),(7.34,0),(7.34,.16),(7.24,.32),(7.05,.34)],mat((7,9,13),.10,.25),(x,y,PLATEAU+1.10))
        ring(p+'optical stack',[(3.36,0),(7.05,0),(7.05,.09),(6.96,.16),(6.50,.23),(5.75,.30),(4.80,.25),(3.90,.17),(3.36,.12)],mat((8,11,17),.25,.13),(x,y,PLATEAU+1.03))
        ring(p+'inner optical cone',[(pupil+.20,0),(3.36,0),(3.36,.12),(3.10,.15),(2.8,.20),(pupil+.20,.30)],mat((25,37,57),.48,.15),(x,y,PLATEAU+1.03))
        ring(p+'inner lens',[(0,0),(pupil,0)]+[(pupil*math.cos(t),.25+.34*math.sin(t)) for t in np.linspace(0,math.pi/2,19)],mat((33,56,94),.82,.065),(x,y,PLATEAU+1.03))
        ring(p+'aperture lip',[(pupil+.015,0),(pupil+.18,0),(pupil+.18,.016),(pupil+.09,.034),(pupil+.015,.034)],mat((8,12,20),.40,.17),(x,y,PLATEAU+1.348))
    # Flash outside the camera plateau, level with the back; rear mic on the plateau.
    fx,fy=profile.get("flash_x",30.01)-W/2,H/2-22.48
    ring('Flash bezel',[(2.75,0),(3.14,0),(3.14,.055),(3.04,.10),(2.85,.10),(2.75,.055)],mat(tuple(round(.55*b+.45*m) for b,m in zip(back,metal)),.30,.29),(fx,fy,Z-.005))
    ring('Flash diffuser',[(0,0),(2.85,0),(2.85,.065),(2.7,.095),(2.35,.105),(0,.105)],mat((230,228,217),0,.32),(fx,fy,Z))
    for i,r in enumerate((.95,1.75,2.48)):
        ring('Flash Fresnel lip '+str(i),[(r-.065,0),(r+.065,0),(r+.055,.014),(r-.055,.014)],mat((221,218,204),0,.29),(fx,fy,Z+(.104 if r<2.35 else .095)))
    mx,my=20.54-W/2,H/2-22.48
    ring('Rear microphone rim',[(.29,0),(.50,0),(.50,.026),(.29,.026)],mat(mesa,.25,.3),(mx,my,PLATEAU))
    ring('Rear microphone aperture',[(0,0),(.29,0),(.29,.014),(0,.014)],mat((12,14,16),0,.7),(mx,my,PLATEAU+.006),n=32)
    # Action button replaces the mute lever; positions are independent of body scale.
    controls=(('Power',-1,profile.get('power_from_top',55.33),17.70,2.66),('Action',1,34.08,6.90,2.66),('Volume up',1,48.23,11.20,2.66),('Volume down',1,62.43,11.20,2.66))
    for name,side,from_top,length,width in controls:
        rot=(side*math.pi/2,[0,1,0]);loc=(side*W/2,H/2-from_top,0)
        plate(name+' gasket',width+.20,length+.20,.83,-.025,.028,.018,mat((19,22,29),0,.61),loc,rot)
        plate(name,width,length,.80,.027,.45,.12,mat(metal,.79,.32),loc,rot)
    # Camera Control sapphire surface is flush/recessed in the machined pocket.
    rot=(-math.pi/2,[0,1,0]);loc=(-W/2,CONTROL_Y,0)
    put('Camera Control polished chamfer',control_bezel(profile.get('chamfer',.55)),mat(tuple(min(255,round(.48*m+.52*b+15)) for m,b in zip(metal,back)),.74,.19),loc,rot)
    plate('Camera Control gasket',3.01,17.08,1.50,-.177,-.06,.025,mat((15,18,24),0,.55),loc,rot)
    plate('Camera Control sapphire',2.76,16.83,1.375,-.062,-.008,.018,mat(tuple(round(.75*m+.25*b) for m,b in zip(metal,back)),.22,.19),loc,rot)
    side=(math.pi/2,[0,1,0]);yy=H/2-profile.get("sim_from_top",104.10)
    plate('SIM tray perimeter',2.56,19.64,1.25,-.015,.016,.007,mat((42,43,44),0,.58),(W/2,yy,0),side)
    plate('SIM tray',2.32,19.39,1.14,.014,.028,.006,mat(metal,.77,.34),(W/2,yy,0),side)
    ring('SIM eject mark',[(0,0),(.36,0),(.36,.012),(0,.012)],mat((24,25,26),0,.7),(W/2+.03,yy-7.65,0),side,24)
    frame=SimpleNamespace(dimensions=(W,H,D),frame_profile=frame_profile)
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
    for i,x in enumerate(profile.get("screws",(W/2-28.89,W/2-42.74)),1):
        ring('Bottom fastener '+str(i),[(0,0),(.75,0),(.75,.025),(.69,.035),(0,.035)],mat((133,133,132),.80,.28),(x,-H/2+.004,0),bottom,48)
        star=Polygon([(math.cos(a)*r,math.sin(a)*r) for a,r in [(k*math.tau/10,.33 if k%2==0 else .19) for k in range(10)]])
        put('Fastener drive '+str(i),helper.extrude(star,0,.012),mat((24,26,28),0,.53),(x,-H/2-.032,0),bottom)
    return s


def display_uv(v,display=(DW,DH)):
    dw,dh=display
    return np.clip(np.column_stack((.5-v[:,0]/(dw/1000),.5+v[:,2]/(dh/1000))),0,1)


def glb_scene(s,display=(DW,DH)):
    t=s.copy()
    for name,m in list(t.geometry.items()):
        shaded=trimesh.graph.smooth_shade(m,angle=math.radians(35),facet_minarea=15)
        uv=display_uv(shaded.vertices,display) if m.visual.uv is not None else None
        shaded.visual=TextureVisuals(uv=uv,material=m.visual.material);t.geometry[name]=shaded
    t.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]));return t


def validate(s,dimensions=(W,H,D)):
    W,H,D=dimensions
    for name,m in s.geometry.items():
        assert np.isfinite(m.vertices).all() and (m.area_faces>1e-14).all(),name
        assert m.is_watertight and m.is_winding_consistent and m.volume>0,name
    f=s.geometry['Aluminium enclosure'];assert np.allclose(f.extents,[W/1000,7.54/1000,H/1000],atol=1e-8),f.extents
    assert np.isclose(s.geometry['Front black glass'].bounds[1,1]-s.geometry['Rear matte glass'].bounds[0,1],D/1000)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='ultramarine');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone16.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
