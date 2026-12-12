"""R002: iPhone 13 external visual proxy. Original procedural geometry, no brand art.
Construction mm; scene metres Z-up; exported glTF metres Y-up.
Shared geometry primitives from the previously validated R001 generator.
"""
import argparse
import importlib.util
import math
from pathlib import Path
from typing import NamedTuple
import numpy as np
import shapely
from shapely.geometry import Polygon, Point
from shapely.geometry.polygon import orient
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r001_geometry',ROOT.parent/'iphone-15'/'model.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
outline,loft,mesh,triangulate,revolved=base.outline,base.loft,base.mesh,base.triangulate,base.revolved
W,H,D=71.5,146.7,7.65
DW,DH=64.58,139.77
COLORS={
    'blue':((42,83,115),(65,109,141)),
    'midnight':((26,31,37),(34,42,50)),
    'starlight':((237,232,224),(205,196,181)),
    'pink':((241,217,212),(214,180,176)),
    'red':((177,20,40),(167,30,44)),
    'green':((66,83,63),(79,99,77)),
}
# Dimensions interpreted from official reference, not a certified CAD reconstruction.
PORT_X=[19.14,21.64,24.14,47.16,49.66,52.16,54.66,57.16]
PORT_X=[x-W/2 for x in PORT_X]
LENS_CENTERS=[(11.88-W/2,H/2-11.88),(24.24-W/2,H/2-24.24)]


class PhoneProfile(NamedTuple):
    """Independent mechanical presets for the flat-frame notched phone family.

    Defaults reproduce R002. Coordinates of lens/flash/mic and ports are measured
    from the upper-left rear outline / left bottom edge, in mm. Glass/frame
    dimensions and bevel profiles are explicit, not scaled from a different phone.
    """
    dimensions: tuple = (W,H,D)
    display: tuple = (DW,DH)
    colors: dict = COLORS
    notch: tuple = (26.79,5.58,3.80,.95)
    corner: float = 11.1
    frame_profile: tuple = ((-D/2+.09,1.075),(-3.62,.52),(-3.47,.14),(-3.07,.04),(-2.63,0),(2.63,0),(3.07,.04),(3.47,.14),(3.62,.52),(D/2-.09,1.075))
    glass: tuple = (69.42,144.62,10.06,.09)
    port_x: tuple = (19.14,21.64,24.14,47.16,49.66,52.16,54.66,57.16)
    connector: tuple = (6.7,2.0,.95,2.4)
    acoustic_radius: float = .765
    lens_centers: tuple = ((11.88,11.88),(24.24,24.24))
    camera_bounds: tuple = (3.64,32.48,31.35,9.15)
    camera_height: float = 1.50
    plateau_profile: tuple = ()  # relative rear glass z, inset
    lens_radius: float = 6.845
    lens_height: float = 1.00
    flash: tuple = (26.11,10.01)
    microphone: tuple = (10.43,25.69,1.2)
    receiver: tuple = (11.7,.70,1.75,.09)
    control_positions: tuple = (52.53,45.53,59.53,32.22,110.04)
    control_lengths: tuple = (18.14,11.64,11.64,6.1,16.10)
    screws: tuple = (-6.39,6.40)
    rear_roughness: float = .19
    separated_display: bool = False
    optics: tuple = ()  # (suffix, absolute lathe profile, RGB or None for frame, offset, metallic, roughness)
    antenna_bands: tuple = ()  # (normal x, normal y, centre along perpendicular edge, width)
    acoustic_grilles: bool = False


PROFILE_13=PhoneProfile()


def extrude(poly,z0,z1):
    """Solid extrusion with arbitrary (including concave) CCW polygon."""
    poly=orient(poly,1)
    t=list(triangulate(poly,z0,True))+list(triangulate(poly,z1))
    for ring in [poly.exterior,*poly.interiors]:
        q=np.array(ring.coords)
        for a,b in zip(q[:-1],q[1:]):
            t.extend([[[*a,z0],[*b,z0],[*b,z1]],[[*a,z0],[*b,z1],[*a,z1]]])
    return mesh(t)


def apertured_glass(w,h,r,z0,z1,apertures):
    """Beveled glass mask with true holes, fitted flush to the active panel.

    This is an exterior surface representation, not a transmissive glass stack.
    Hole walls and caps are triangulated consistently; no overlapped front faces.
    """
    b=min(.035,(z1-z0)*.49,r*.7)
    prof=[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]
    loops=[outline(w-2*i,h-2*i,r-i) for z,i in prof]
    holes=[np.array(orient(q,-1).exterior.coords) for q in apertures]
    for q in apertures:
        if not Polygon(loops[0]).contains(q):raise ValueError('aperture outside glass')
    faces=list(triangulate(Polygon(loops[0],holes),z0,True))
    faces+=list(triangulate(Polygon(loops[-1],holes),z1))
    def walls(low,high,a,b):
        for i in range(len(low)):
            j=(i+1)%len(low)
            q=np.array([[*low[i],a],[*low[j],a],[*high[j],b],[*high[i],b]])
            faces.extend([q[[0,1,2]],q[[0,2,3]]])
    for i in range(len(prof)-1):walls(loops[i],loops[i+1],prof[i][0],prof[i+1][0])
    for q in holes:walls(q[:-1],q[:-1],z0,z1)
    return mesh(faces)


def edge_band(profile,nx,ny,centre,width):
    """Solid dielectric insert skin following the actual frame cross-section."""
    W,H,_=profile.dimensions;edge=W/2 if nx else H/2
    points=[(edge-i+.014,z) for z,i in profile.frame_profile]
    points += [(edge-i-.09,z) for z,i in reversed(profile.frame_profile)]
    m=extrude(Polygon(points),-width/2,width/2)
    # Local plane = outward normal / thickness, extrude along tangent.
    m.apply_transform([[nx,0,ny,centre if ny else 0],
                       [ny,0,-nx,centre if nx else 0],
                       [0,1,0,0],[0,0,0,1]])
    return m


def acoustic_grille(radius=.68):
    """Small perforated disk with a hex lattice of genuine through-holes."""
    holes=[]
    for i in range(-3,4):
        for j in range(-3,4):
            x=(i+.5*(j%2))*.225;y=j*.225*math.sqrt(3)/2
            if math.hypot(x,y)<radius-.115:
                holes.append(Point(x,y).buffer(.067,quad_segs=3).exterior.coords)
    poly=Polygon(Point(0,0).buffer(radius,quad_segs=16).exterior.coords,holes)
    return extrude(poly,0,.07)


def display_shape(profile=PROFILE_13):
    """Actual concave panel outline, not an overlaid floating island."""
    DW,DH=profile.display
    notch_width,depth,r,shoulder=profile.notch
    y=DH/2; half=notch_width/2
    # Rounded lower corners and small shoulders at top; open to the upper bezel.
    a=[(-half-shoulder,y+2)]
    for ang in np.linspace(np.pi/2,0,14):
        a.append((-half-shoulder+shoulder*np.cos(ang),y-shoulder+shoulder*np.sin(ang)))
    for ang in np.linspace(np.pi,1.5*np.pi,20):
        a.append((-half+r+r*np.cos(ang),y-depth+r+r*np.sin(ang)))
    for ang in np.linspace(1.5*np.pi,2*np.pi,20):
        a.append((half-r+r*np.cos(ang),y-depth+r+r*np.sin(ang)))
    for ang in np.linspace(np.pi,np.pi/2,14):
        a.append((half+shoulder+shoulder*np.cos(ang),y-shoulder+shoulder*np.sin(ang)))
    a.append((half+shoulder,y+2))
    return Polygon(outline(DW,DH,9.0)).difference(Polygon(a))


def wallpaper():
    """Original flowing blue/indigo abstract image, not system artwork."""
    from PIL import Image
    h,w=768,354
    y,x=np.mgrid[0:h,0:w];x=(x-w/2)/w;y=y/h
    c=np.zeros((h,w,3));c[:]=[8,19,40]
    for cx,cy,rx,ry,col in [(-.39,.16,.76,.53,(22,145,165)),(.42,.36,.83,.57,(20,56,135)),(-.30,.82,.86,.49,(18,52,98)),(.48,.91,.60,.44,(94,72,151))]:
        d=np.sqrt(((x-cx)/rx)**2+((y-cy)/ry)**2)
        alpha=np.clip((1-d)*120,0,1)
        shade=np.clip(.43+.62*(1-d)+.25*(cx-x)/rx,0,1.2)
        glow=.22*np.exp(-((d-.96)/.07)**2)
        layer=shade[:,:,None]*np.array(col)+glow[:,:,None]*np.array([115,174,205])
        c=c*(1-alpha[:,:,None])+layer*alpha[:,:,None]
    return Image.fromarray(np.clip(c,0,255).astype('uint8'),'RGB')


def build(color='blue',screen='off',*,profile=PROFILE_13):
    W,H,D=profile.dimensions;DW,DH=profile.display;COLORS=profile.colors
    PORT_X=[x-W/2 for x in profile.port_x]
    LENS_CENTERS=[(x-W/2,H/2-y) for x,y in profile.lens_centers]
    if color not in COLORS or screen not in ('off','on'):raise ValueError('invalid color or display state')
    back,metal=COLORS[color];s=trimesh.Scene();materials={}
    def add(name,m,rgb,metallic=0.,rough=.35,loc=(0,0,0),rot=None):
        if rot is not None:m.apply_transform(trimesh.transformations.rotation_matrix(*rot))
        m.apply_translation(loc)
        m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        key=(rgb,metallic,rough)
        if key not in materials:
            linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
            materials[key]=PBRMaterial(name='material_'+str(len(materials)),baseColorFactor=[*linear,1],metallicFactor=metallic,roughnessFactor=rough)
        m.visual=TextureVisuals(material=materials[key]);s.add_geometry(m,node_name=name,geom_name=name)
    def plate(name,w,h,r,z0,z1,b,rgb,met=0.,rough=.35,x=0,y=0,rot=None,loc=None):
        b=min(b,(z1-z0)*.49,r*.7)
        p=[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]
        add(name,loft(w,h,r,p),rgb,met,rough,loc or (x,y,0),rot)
    def ring(name,profile,rgb,x,y,z=0,met=0.,rough=.35,n=64,rot=None):
        add(name,revolved(profile,n),rgb,met,rough,(x,y,z),rot)
    # Flat aluminium sides with small edge breaks, unlike the contoured 15.
    z=D/2
    pw,ph,pr,pdepth=profile.connector
    holes=[(Polygon(outline(pw,ph,pr,14)),pdepth)]
    holes += [(Point(x,0).buffer(profile.acoustic_radius,quad_segs=12),.95) for x in PORT_X]
    # Glass and aluminium meet on the same perimeter, without overlapping exterior faces.
    gw,gh,gr,gt=profile.glass
    add('Aluminium enclosure',loft(W,H,profile.corner,profile.frame_profile,holes),metal,.73,.32)
    plate('Rear glossy glass',gw,gh,gr,z-gt,z,.035,back,0,profile.rear_roughness)
    active=display_shape(profile)
    rw,rh,ry,rr=profile.receiver
    if profile.separated_display:
        slit=Polygon(outline(rw,rh,min(.34,rh*.49)))
        from shapely.affinity import translate
        slit=translate(slit,yoff=H/2-ry)
        add('Front black glass',apertured_glass(gw,gh,gr,-z,-z+gt,[active,slit]),(9,12,16),.03,.15)
        add('OLED notched active area',extrude(active,-z,-z+gt),(6,9,13),.03,.15)
    else:
        plate('Front black glass',gw,gh,gr,-z,-z+gt,.035,(9,12,16),.03,.15)
        add('OLED notched active area',extrude(active,-z-.009,-z+.001),(4,7,10),0,.19)
    if screen=='on':
        m=s.geometry['OLED notched active area'];v=m.vertices;im=wallpaper()
        m.visual=TextureVisuals(uv=np.clip(np.column_stack((.5-v[:,0]/(DW/1000),.5+v[:,2]/(DH/1000))),0,1),material=PBRMaterial(name='Original illuminated display',baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.65]*3,baseColorFactor=[1.]*4,metallicFactor=0,roughnessFactor=.22))
    # Front camera is left of centre viewed from display, i.e. +X in rear coordinates.
    front=(math.pi,[1,0,0]);top=H/2
    ring('Front camera glass',[(0,0),(1.22,0),(1.22,.018),(0,.018)],(15,22,32),8.65,top-5.0,-z-.01,.18,.12,rot=front)
    ring('Front camera pupil',[(0,0),(.52,0),(.50,.015),(0,.026)],(27,41,66),8.65,top-5.0,-z-.029,.12,.1,rot=front)
    if profile.separated_display:
        # Dark recessed receiver floor, just under the front surface.
        plate('Receiver slit',rw-.02,rh-.02,min(.34,(rh-.02)*.49),-z+.045,-z+.065,.007,(2,4,6),0,.6,y=top-ry)
        grill_z=-z+.039
    else:
        plate('Receiver slit',rw,rh,min(.34,rh*.49),-z-.014,-z+.004,.007,(2,4,6),0,.6,y=top-ry)
        grill_z=-z-.015
    # Small grille texture is real repeated geometry rather than a photo.
    for i in range(19):
        ring('Receiver mesh '+str(i),[(0,0),(rr,0),(rr,.006),(0,.006)],(44,49,54),-4.95+i*.55,top-ry,grill_z,0,.7,n=12,rot=front)
    # Camera mesa and optics are individually dimensioned per generation.
    lo,hi,cw,cr=profile.camera_bounds
    cx=-W/2+(lo+hi)/2;cy=H/2-(lo+hi)/2
    if profile.plateau_profile:
        add('Camera glass plateau',loft(cw,cw,cr,[(z+q,inset) for q,inset in profile.plateau_profile]),back,0,.21,(cx,cy,0))
    else:
        plate('Camera glass plateau',cw,cw,cr,z-.015,z+profile.camera_height,.75,back,0,.21,cx,cy)
    rs=profile.lens_radius/6.845;hs=profile.lens_height
    def lens(name,points,rgb,x,y,offset,met,rough):
        ring(name,[(r*rs,d*hs) for r,d in points],rgb,x,y,z+profile.camera_height+offset*hs,met,rough)
    for i,(x,y) in enumerate(LENS_CENTERS,1):
        if profile.optics:
            for name,points,rgb,offset,met,rough in profile.optics:
                ring(f'Lens {i} '+name,list(points),metal if rgb is None else rgb,x,y,z+profile.camera_height+offset,met,rough,n=96)
        else:
            lens(f'Lens {i} metal rim',[(5.68,0),(6.52,0),(6.845,.22),(6.845,.81),(6.63,1.00),(5.92,1.00),(5.73,.78),(5.73,.17)],metal,x,y,0,.80,.23)
            lens(f'Lens {i} dark baffle',[(4.72,0),(5.80,0),(5.80,.30),(5.40,.42),(4.78,.42),(4.65,.25)],(10,15,20),x,y,.40,.10,.26)
            lens(f'Lens {i} optical stack',[(0,0),(4.80,0),(4.80,.04),(4.42,.09),(3.6,.15),(2.7,.22),(1.65,.28),(.8,.30),(0,.31)],(17,29,44),x,y,.58,.32,.10)
            lens(f'Lens {i} inner glass',[(0,0),(1.28,0),(1.22,.025),(.8,.060),(.35,.082),(0,.09)],(28,47,78),x,y,.885,.28,.075)
    fx,fy=profile.flash[0]-W/2,H/2-profile.flash[1]
    ring('Flash bezel',[(0,0),(3.14,0),(3.14,.11),(2.93,.22),(0,.22)],metal,fx,fy,z+(profile.camera_height-.06),.5,.28)
    ring('Flash diffuser',[(0,0),(2.82,0),(2.76,.10),(1.8,.18),(0,.19)],(231,228,211),fx,fy,z+(profile.camera_height+.11),0,.30)
    mx,my=profile.microphone[0]-W/2,H/2-profile.microphone[1];mr=profile.microphone[2]
    ring('Rear microphone',[(0,0),(mr,0),(mr,.03),(0,.03)],(38,45,49),mx,my,z+profile.camera_height,0,.58)
    for i in range(7):
        a=i*math.tau/6;rr=0 if i==6 else .55
        ring('Rear mic perforation '+str(i),[(0,0),(.12,0),(.12,.008),(0,.008)],(11,14,17),mx+rr*math.cos(a),my+rr*math.sin(a),z+(profile.camera_height+.031),0,.7,n=12)
    power,up,down,silent,sim=profile.control_positions
    lp,lu,ld,ls,lt=profile.control_lengths
    for name,side,yy,length,width in [('Power',-1,top-power,lp,2.65),('Volume up',1,top-up,lu,2.6),('Volume down',1,top-down,ld,2.6)]:
        rot=(side*math.pi/2,[0,1,0])
        plate(name+' seam',width+.22,length+.24,.86,-.018,.032,.02,(24,31,38),0,.55,rot=rot,loc=(side*W/2,yy,0))
        plate(name,width,length,.85,.025,.45,.12,metal,.65,.31,rot=rot,loc=(side*W/2,yy,0))
    rot=(math.pi/2,[0,1,0])
    yy=top-silent
    plate('Silent switch recess',1.72,ls,.55,-.03,.025,.022,(20,24,28),0,.62,rot=rot,loc=(W/2,yy,0))
    plate('Silent switch orange mark',1.1,1.6,.38,.023,.04,.007,(190,76,39),0,.4,rot=rot,loc=(W/2,yy+1.8,0))
    plate('Silent switch lever',1.2,3.54,.48,.038,.49,.11,metal,.65,.3,rot=rot,loc=(W/2,yy-.7,0))
    # Nano-SIM tray on left when viewed from the screen, flush perimeter seam.
    yy=top-sim
    plate('SIM tray perimeter',2.45,lt,1.17,-.014,.016,.007,(31,39,45),0,.58,rot=rot,loc=(W/2,yy,0))
    plate('SIM tray',2.18,lt-.32,1.05,.014,.028,.006,metal,.70,.31,rot=rot,loc=(W/2,yy,0))
    ring('SIM eject aperture',[(0,0),(.39,0),(.39,.012),(0,.012)],(18,23,28),W/2,yy-5.65,0,0,.7,24,rot)
    # ring() location is in construction coordinates; place aperture on the outside.
    s.geometry['SIM eject aperture'].apply_translation([.00003,0,0])
    if profile.antenna_bands:
        for i,(nx,ny,centre,width) in enumerate(profile.antenna_bands,1):
            add(f'Antenna separator {i}',edge_band(profile,nx,ny,centre,width),tuple(round(c*.79) for c in metal),0,.46)
    else:
        for side in (-1,1):
            for yy in (-58,58):
                plate('Antenna separator '+str(side)+' '+str(yy),5.24,.70,.28,-.022,.013,.012,tuple(round(c*.83) for c in metal),0,.46,rot=(side*math.pi/2,[0,1,0]),loc=(side*W/2,yy,0))
    # Lightning socket has no central tongue; eight small contacts along one wall.
    bottom=(math.pi/2,[1,0,0])
    plate('Lightning cavity floor',pw-.25,ph-.25,.84,-.015,.035,.02,(7,10,13),0,.72,rot=bottom,loc=(0,-H/2+pdepth,0))
    for i in range(8):
        plate('Lightning contact '+str(i+1),.29,.17,.07,0,.64,.04,(142,111,58),.75,.27,rot=bottom,loc=(-2.1+i*.60,-H/2+(pdepth-.08),-.69))
    for i,x in enumerate(PORT_X):
        add('Acoustic cavity '+str(i+1),trimesh.creation.cylinder(.67,.05,sections=24),(12,17,20),0,.8,(x,-H/2+.92,0),bottom)
        if profile.acoustic_grilles:
            add('Acoustic grille '+str(i+1),acoustic_grille(),(49,54,60),.32,.56,(x,-H/2+.24,0),bottom)
    for i,x in enumerate(profile.screws):
        add('Bottom fastener '+str(i+1),trimesh.creation.cylinder(.75,.035,sections=32),(145,157,166),.78,.28,(x,-H/2-.01,0),bottom)
        star=Polygon([(math.cos(a)*r,math.sin(a)*r) for a,r in [(k*math.tau/10,.33 if k%2==0 else .19) for k in range(10)]])
        add('Fastener drive '+str(i+1),extrude(star,0,.012),(20,25,30),0,.5,(x,-H/2-.029,0),bottom)
    return s


def glb_scene(scene,*,profile=PROFILE_13):
    DW,DH=profile.display
    s=scene.copy()
    for name,m in list(s.geometry.items()):
        shaded=trimesh.graph.smooth_shade(m,angle=math.radians(35),facet_minarea=15)
        uv=None if m.visual.uv is None else np.clip(np.column_stack((.5-shaded.vertices[:,0]/(DW/1000),.5+shaded.vertices[:,2]/(DH/1000))),0,1)
        shaded.visual=TextureVisuals(uv=uv,material=m.visual.material);s.geometry[name]=shaded
    s.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]));return s


def validate(s,*,profile=PROFILE_13):
    W,H,D=profile.dimensions
    for name,m in s.geometry.items():
        assert np.isfinite(m.vertices).all() and (m.area_faces>1e-14).all(),name
        assert m.is_watertight and m.is_winding_consistent and m.volume>0,name
    f=s.geometry['Aluminium enclosure'];assert np.allclose(f.extents,[W/1000,(D-2*profile.glass[3])/1000,H/1000],atol=1e-8),f.extents
    assert np.isclose(s.geometry['Front black glass'].bounds[1,1]-s.geometry['Rear glossy glass'].bounds[0,1],D/1000)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='blue');p.add_argument('--screen',choices=['off','on'],default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone13.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
