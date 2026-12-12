"""R002: iPhone 13 external visual proxy. Original procedural geometry, no brand art.
Construction mm; scene metres Z-up; exported glTF metres Y-up.
Shared geometry primitives from the previously validated R001 generator.
"""
import argparse
import importlib.util
import math
from pathlib import Path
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


def extrude(poly,z0,z1):
    """Solid extrusion with arbitrary (including concave) CCW polygon."""
    poly=orient(poly,1)
    t=list(triangulate(poly,z0,True))+list(triangulate(poly,z1))
    for ring in [poly.exterior,*poly.interiors]:
        q=np.array(ring.coords)
        for a,b in zip(q[:-1],q[1:]):
            t.extend([[[*a,z0],[*b,z0],[*b,z1]],[[*a,z0],[*b,z1],[*a,z1]]])
    return mesh(t)


def display_shape():
    """Actual concave panel outline, not an overlaid floating island."""
    y=DH/2; half=26.79/2; depth=5.58; r=3.80
    # Rounded lower corners and small shoulders at top; open to the upper bezel.
    shoulder=.95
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


def build(color='blue',screen='off'):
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
    holes=[(Polygon(outline(6.7,2.0,.95,14)),2.4)]
    holes += [(Point(x,0).buffer(.765,quad_segs=12),.95) for x in PORT_X]
    # Glass and aluminium meet on the same perimeter, without overlapping exterior faces.
    profile=[(-z+.09,1.075),(-3.62,.52),(-3.47,.14),(-3.07,.04),(-2.63,0),(2.63,0),(3.07,.04),(3.47,.14),(3.62,.52),(z-.09,1.075)]
    add('Aluminium enclosure',loft(W,H,11.1,profile,holes),metal,.73,.32)
    plate('Rear glossy glass',69.42,144.62,10.06,z-.09,z,.035,back,0,.19)
    plate('Front black glass',69.42,144.62,10.06,-z,-z+.09,.035,(9,12,16),.03,.15)
    add('OLED notched active area',extrude(display_shape(),-z-.009,-z+.001),(4,7,10),0,.19)
    if screen=='on':
        m=s.geometry['OLED notched active area'];v=m.vertices;im=wallpaper()
        m.visual=TextureVisuals(uv=np.clip(np.column_stack((.5-v[:,0]/(DW/1000),.5+v[:,2]/(DH/1000))),0,1),material=PBRMaterial(name='Original illuminated display',baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.65]*3,baseColorFactor=[1.]*4,metallicFactor=0,roughnessFactor=.22))
    # Front camera is left of centre viewed from display, i.e. +X in rear coordinates.
    front=(math.pi,[1,0,0]);top=H/2
    ring('Front camera glass',[(0,0),(1.22,0),(1.22,.018),(0,.018)],(15,22,32),8.65,top-5.0,-z-.01,.18,.12,rot=front)
    ring('Front camera pupil',[(0,0),(.52,0),(.50,.015),(0,.026)],(27,41,66),8.65,top-5.0,-z-.029,.12,.1,rot=front)
    plate('Receiver slit',11.7,.70,.34,-z-.014,-z+.004,.007,(2,4,6),0,.6,y=top-1.75)
    # Small grille texture is real repeated geometry rather than a photo.
    for i in range(19):
        ring('Receiver mesh '+str(i),[(0,0),(.09,0),(.09,.006),(0,.006)],(44,49,54),-4.95+i*.55,top-1.75,-z-.015,0,.7,n=12,rot=front)
    # Camera mesa: 31.3 mm wide, offset 1.15 mm from left and top reference.
    cx=-W/2+(3.64+32.48)/2;cy=H/2-(3.64+32.48)/2
    plate('Camera glass plateau',31.35,31.35,9.15,z-.015,z+1.50,.75,back,0,.21,cx,cy)
    for i,(x,y) in enumerate(LENS_CENTERS,1):
        zz=z+1.50
        ring(f'Lens {i} metal rim',[(5.68,0),(6.52,0),(6.845,.22),(6.845,.81),(6.63,1.00),(5.92,1.00),(5.73,.78),(5.73,.17)],metal,x,y,zz,.80,.23)
        ring(f'Lens {i} dark baffle',[(4.72,0),(5.80,0),(5.80,.30),(5.40,.42),(4.78,.42),(4.65,.25)],(10,15,20),x,y,zz+.40,.10,.26)
        ring(f'Lens {i} optical stack',[(0,0),(4.80,0),(4.80,.04),(4.42,.09),(3.6,.15),(2.7,.22),(1.65,.28),(.8,.30),(0,.31)],(17,29,44),x,y,zz+.58,.32,.10)
        ring(f'Lens {i} inner glass',[(0,0),(1.28,0),(1.22,.025),(.8,.060),(.35,.082),(0,.09)],(28,47,78),x,y,zz+.885,.28,.075)
    fx,fy=26.11-W/2,H/2-10.01
    ring('Flash bezel',[(0,0),(3.14,0),(3.14,.11),(2.93,.22),(0,.22)],metal,fx,fy,z+1.44,.5,.28)
    ring('Flash diffuser',[(0,0),(2.82,0),(2.76,.10),(1.8,.18),(0,.19)],(231,228,211),fx,fy,z+1.61,0,.30)
    mx,my=10.43-W/2,H/2-25.69
    ring('Rear microphone',[(0,0),(1.2,0),(1.2,.03),(0,.03)],(38,45,49),mx,my,z+1.5,0,.58)
    for i in range(7):
        a=i*math.tau/6;rr=0 if i==6 else .55
        ring('Rear mic perforation '+str(i),[(0,0),(.12,0),(.12,.008),(0,.008)],(11,14,17),mx+rr*math.cos(a),my+rr*math.sin(a),z+1.531,0,.7,n=12)
    for name,side,yy,length,width in [('Power',-1,top-52.53,18.14,2.65),('Volume up',1,top-45.53,11.64,2.6),('Volume down',1,top-59.53,11.64,2.6)]:
        rot=(side*math.pi/2,[0,1,0])
        plate(name+' seam',width+.22,length+.24,.86,-.018,.032,.02,(24,31,38),0,.55,rot=rot,loc=(side*W/2,yy,0))
        plate(name,width,length,.85,.025,.45,.12,metal,.65,.31,rot=rot,loc=(side*W/2,yy,0))
    rot=(math.pi/2,[0,1,0])
    yy=top-32.22
    plate('Silent switch recess',1.72,6.1,.55,-.03,.025,.022,(20,24,28),0,.62,rot=rot,loc=(W/2,yy,0))
    plate('Silent switch orange mark',1.1,1.6,.38,.023,.04,.007,(190,76,39),0,.4,rot=rot,loc=(W/2,yy+1.8,0))
    plate('Silent switch lever',1.2,3.54,.48,.038,.49,.11,metal,.65,.3,rot=rot,loc=(W/2,yy-.7,0))
    # Nano-SIM tray on left when viewed from the screen, flush perimeter seam.
    yy=top-110.04
    plate('SIM tray perimeter',2.45,16.10,1.17,-.014,.016,.007,(31,39,45),0,.58,rot=rot,loc=(W/2,yy,0))
    plate('SIM tray',2.18,15.78,1.05,.014,.028,.006,metal,.70,.31,rot=rot,loc=(W/2,yy,0))
    ring('SIM eject aperture',[(0,0),(.39,0),(.39,.012),(0,.012)],(18,23,28),W/2,yy-5.65,0,0,.7,24,rot)
    # ring() location is in construction coordinates; place aperture on the outside.
    s.geometry['SIM eject aperture'].apply_translation([.00003,0,0])
    for side in (-1,1):
        for yy in (-58,58):
            plate('Antenna separator '+str(side)+' '+str(yy),5.24,.70,.28,-.022,.013,.012,tuple(round(c*.83) for c in metal),0,.46,rot=(side*math.pi/2,[0,1,0]),loc=(side*W/2,yy,0))
    # Lightning socket has no central tongue; eight small contacts along one wall.
    bottom=(math.pi/2,[1,0,0])
    plate('Lightning cavity floor',6.45,1.75,.84,-.015,.035,.02,(7,10,13),0,.72,rot=bottom,loc=(0,-H/2+2.4,0))
    for i in range(8):
        plate('Lightning contact '+str(i+1),.29,.17,.07,0,.64,.04,(142,111,58),.75,.27,rot=bottom,loc=(-2.1+i*.60,-H/2+2.32,-.69))
    for i,x in enumerate(PORT_X):
        add('Acoustic cavity '+str(i+1),trimesh.creation.cylinder(.67,.05,sections=24),(12,17,20),0,.8,(x,-H/2+.92,0),bottom)
    for i,x in enumerate([-6.39,6.40]):
        add('Bottom fastener '+str(i+1),trimesh.creation.cylinder(.75,.035,sections=32),(145,157,166),.78,.28,(x,-H/2-.01,0),bottom)
        star=Polygon([(math.cos(a)*r,math.sin(a)*r) for a,r in [(k*math.tau/10,.33 if k%2==0 else .19) for k in range(10)]])
        add('Fastener drive '+str(i+1),extrude(star,0,.012),(20,25,30),0,.5,(x,-H/2-.029,0),bottom)
    return s


def glb_scene(scene):
    s=scene.copy()
    for name,m in list(s.geometry.items()):
        shaded=trimesh.graph.smooth_shade(m,angle=math.radians(35),facet_minarea=15)
        uv=None if m.visual.uv is None else np.clip(np.column_stack((.5-shaded.vertices[:,0]/(DW/1000),.5+shaded.vertices[:,2]/(DH/1000))),0,1)
        shaded.visual=TextureVisuals(uv=uv,material=m.visual.material);s.geometry[name]=shaded
    s.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]));return s


def validate(s):
    for name,m in s.geometry.items():
        assert np.isfinite(m.vertices).all() and (m.area_faces>1e-14).all(),name
        assert m.is_watertight and m.is_winding_consistent and m.volume>0,name
    f=s.geometry['Aluminium enclosure'];assert np.allclose(f.extents,[W/1000,(D-.18)/1000,H/1000],atol=1e-8),f.extents
    assert np.isclose(s.geometry['Front black glass'].bounds[1,1]-s.geometry['Rear glossy glass'].bounds[0,1],D/1000)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='blue');p.add_argument('--screen',choices=['off','on'],default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone13.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
