"""R009A v2: individually rebuilt Galaxy S24 exterior, international Sub6.
Construction mm; authoring metres Z-up; GLB Y-up, rear +Z.
Nominal manufacturer envelope; local dimensions estimated from product photos.
"""
import argparse
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import shapely
from shapely.geometry import Polygon, Point
from shapely.geometry.polygon import orient
from shapely.affinity import translate
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r002_helpers',ROOT.parent/'iphone-13'/'model.py')
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
base=helper.base
W,H,D=70.6,147.,7.6
Z=D/2
# 6.2 in full rectangle, 2340:1080; rounded-corner active area approximated.
DW,DH=66.0,143.0
GW,GH=69.2,145.6
CORNER=9.0
FRAME=((-3.66,.70),(-3.60,.40),(-3.44,.19),(-3.22,.065),(-2.95,0),(2.95,0),(3.22,.065),(3.44,.19),(3.60,.40),(3.66,.70))
# Approximate sRGB matte glass, satin aluminium, original display palette.
COLORS={
    'cobalt-violet':((116,110,147),(109,104,144),(157,155,210)),
    'amber-yellow':((239,225,182),(211,193,142),(230,193,119)),
    'marble-gray':((190,192,194),(167,172,175),(169,185,192)),
    'onyx-black':((49,51,53),(73,76,78),(89,111,133)),
    'jade-green':((199,215,193),(154,175,152),(150,201,170)),
    'sapphire-blue':((187,199,221),(153,169,196),(147,184,227)),
    'sandstone-orange':((225,156,106),(197,137,94),(238,165,117)),
}
LENSES=tuple((12.7-W/2,H/2-y) for y in (12.7,28.8,44.9))
LENS_DIAMETER=13.3
LENS_RISE=1.25
FLASH=(26.2-W/2,H/2-20.6)
SELFIE_Y=H/2-5.15
RECEIVER_Y=H/2-1.10
# Front-left SIM, front-right speaker, reverse X in rear coordinates.
SPEAKER_X=-18.7
SIM_X=17.5
MIC_X=8.05
TOP_HOLES=(-11.4,-15.8)
PORT_SIZE=(9.0,2.7)
SPEAKER_SIZE=(10.5,1.20)
SIM_SIZE=(16.0,2.8)

# Explicit family profiles; default preserves R009A byte-level geometry.
PROFILE=SimpleNamespace(dimensions=(W,H,D),display=(DW,DH,6.65),glass=(GW,GH),
    corner=CORNER,frame=FRAME,lenses=LENSES,flash=FLASH,selfie_y=SELFIE_Y,
    receiver_y=RECEIVER_Y,speaker_x=SPEAKER_X,sim_x=SIM_X,mic_x=MIC_X,top_holes=TOP_HOLES,
    controls=(('Volume rocker',36.,20.),('Side key',61.,11.)),
    antennas=((1,0,61),(-1,0,61),(1,0,-60),(-1,0,-60),(0,1,9.5),(0,-1,-26),(0,-1,26.0)))


def rr(w,h,r=None,n=20):
    return Polygon(base.outline(w,h,min(w,h)/2-.005 if r is None else r,n))


def pocket_shapes(profile=PROFILE):
    SPEAKER_X,SIM_X,MIC_X=profile.speaker_x,profile.sim_x,profile.mic_x
    return [(rr(*PORT_SIZE,1.30),2.1),
            (translate(rr(*SPEAKER_SIZE,.595),xoff=SPEAKER_X),1.25),
            (Point(MIC_X,0).buffer(.63,quad_segs=20),.85),
            (translate(rr(*SIM_SIZE,1.36),xoff=SIM_X),.44)]


def enclosure(profile=PROFILE,*,dense=False):
    """Four real bottom pockets plus two top blind pockets, in one solid mesh."""
    W,H,D=profile.dimensions;TOP_HOLES=profile.top_holes
    m=base.loft(W,H,profile.corner,profile.frame,pocket_shapes(profile));t=m.triangles
    flat=profile.frame[5][0]
    mask=np.all(np.isclose(t[:,:,1],H/2,atol=1e-8),axis=1)&np.all(np.abs(t[:,:,2])<=flat+1e-8,axis=1)
    assert mask.sum()==2
    # (-x,z) parameterization gives outward +Y on the top wall.
    panel=Polygon(t[mask][0][:,[0,2]]*[-1,1]).union(Polygon(t[mask][1][:,[0,2]]*[-1,1]))
    holes=[Point(-x,0).buffer(.56,quad_segs=20) for x in TOP_HOLES]
    assert all(panel.contains(p) for p in holes)
    panel=Polygon(panel.exterior.coords,[p.exterior.coords for p in holes])
    def xyz(q,d=0):return [-q[0],H/2-d,q[1]]
    faces=list(t[~mask])
    for tri in shapely.constrained_delaunay_triangles(orient(panel,1)).geoms:
        faces.append([xyz(q) for q in list(orient(tri,1).exterior.coords)[:3]])
    for p in holes:
        loop=list(orient(p,1).exterior.coords)
        for a,b in zip(loop,loop[1:]):faces.extend([[xyz(a),xyz(b),xyz(b,.85)],[xyz(a),xyz(b,.85),xyz(a,.85)]])
        for tri in shapely.constrained_delaunay_triangles(p).geoms:
            faces.append([xyz(q,.85) for q in list(orient(tri,1).exterior.coords)[:3]])
    # Replace the flat button-side wall with genuine blind pockets.
    m=base.mesh(faces);t=m.triangles
    mask=np.all(np.isclose(t[:,:,0],-W/2,atol=1e-8),axis=1)&np.all(np.abs(t[:,:,2])<=flat+1e-8,axis=1)
    assert mask.sum()==2
    panel=Polygon(t[mask][0][:,[1,2]]*[-1,1]).union(Polygon(t[mask][1][:,[1,2]]*[-1,1]))
    cuts=[translate(rr(length+.26,2.38,1.04,n=20 if dense else 10),xoff=-(H/2-y)) for name,y,length in profile.controls]
    assert all(panel.contains(q) for q in cuts)
    def xyz(q,d=0):return [-W/2+d,-q[0],q[1]]
    faces=list(t[~mask]);panel=Polygon(panel.exterior.coords,[q.exterior.coords for q in cuts])
    for tri in shapely.constrained_delaunay_triangles(orient(panel,1)).geoms:
        faces.append([xyz(q) for q in list(orient(tri,1).exterior.coords)[:3]])
    for p in cuts:
        loop=list(orient(p,1).exterior.coords)
        for a,b in zip(loop,loop[1:]):faces.extend([[xyz(a),xyz(b),xyz(b,.28)],[xyz(a),xyz(b,.28),xyz(a,.28)]])
        for tri in shapely.constrained_delaunay_triangles(p).geoms:
            faces.append([xyz(q,.28) for q in list(orient(tri,1).exterior.coords)[:3]])
    return base.mesh(faces)


def wallpaper(color):
    """Original parametric, softly lit folded elliptical surfaces (not stock art)."""
    from PIL import Image
    h,w=900,416;y,x=np.mgrid[0:h,0:w];x=(x-w/2)/w;y=y/h
    tint=np.array(COLORS[color][2],float)
    c=(.20+.40*(1-y))[:,:,None]*tint+np.array([10,14,22])
    for cx,cy,rx,ry,angle,strength in [(-.30,.26,.88,.26,-.38,1.),(.36,.66,.85,.39,.45,.90),(-.28,1.03,.82,.26,-.40,.75)]:
        a=(x-cx)*math.cos(angle)+(y-cy)*math.sin(angle);b=-(x-cx)*math.sin(angle)+(y-cy)*math.cos(angle)
        r=np.sqrt((a/rx)**2+(b/ry)**2);mask=np.clip((1-r)*170,0,1)
        light=.38+.47*np.sqrt(np.maximum(0,1-r*r))+.22*np.clip(-a/rx,0,1)
        rim=np.exp(-((r-.97)/.045)**2)*.24
        layer=(light[:,:,None]*tint+rim[:,:,None]*[185,190,204]+[12,15,21])*strength
        c=c*(1-mask[:,:,None])+layer*mask[:,:,None]
    return Image.fromarray(np.uint8(np.clip(c,0,255)))


def reduce_profile(points,tolerance=.0035):
    """Adaptive meridian sampling; preserve endpoints, sharp transitions and radius."""
    p=np.asarray(points,float)
    def walk(a,b):
        if b<=a+1:return [a,b]
        v=p[b]-p[a];d=float(v@v);q=p[a+1:b]
        t=np.clip((q-p[a])@v/d,0,1) if d else np.zeros(len(q))
        e=np.linalg.norm(q-p[a]-t[:,None]*v,axis=1);k=int(e.argmax())+a+1
        return walk(a,k)[:-1]+walk(k,b) if e.max()>tolerance else [a,b]
    return [tuple(p[i]) for i in walk(0,len(p)-1)]


def build(color='cobalt-violet',screen='off',*,dense=False):
    profile=PROFILE
    W,H,D=profile.dimensions;Z=D/2;DW,DH,display_radius=profile.display;GW,GH=profile.glass
    CORNER,FRAME=profile.corner,profile.frame;LENSES,FLASH=profile.lenses,profile.flash
    SELFIE_Y,RECEIVER_Y=profile.selfie_y,profile.receiver_y
    SPEAKER_X,SIM_X,MIC_X,TOP_HOLES=profile.speaker_x,profile.sim_x,profile.mic_x,profile.top_holes
    if color not in COLORS or screen not in ('off','on'):raise ValueError('invalid color or display state')
    back,metal,_=COLORS[color];s=trimesh.Scene();materials={}
    def mat(rgb,metallic=0.,rough=.35):
        key=(rgb,metallic,rough)
        if key not in materials:
            linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
            materials[key]=PBRMaterial(name='s24_'+str(len(materials)),baseColorFactor=[*linear,1],metallicFactor=metallic,roughnessFactor=rough)
        return materials[key]
    def put(name,m,material,loc=(0,0,0),rot=None):
        if rot is not None:m.apply_transform(trimesh.transformations.rotation_matrix(*rot))
        m.apply_translation(loc);m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material);s.add_geometry(m,node_name=name,geom_name=name)
    def plate(name,w,h,r,z0,z1,b,material,loc=(0,0,0),rot=None):
        b=min(b,(z1-z0)*.49,r*.7)
        profiles=[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]
        n=20 if dense else max(4,math.ceil(math.pi/4/math.acos(1-min(.005,r*.1)/r)))
        loops=[base.outline(w-2*d,h-2*d,r-d,n) for z,d in profiles]
        faces=list(base.triangulate(Polygon(loops[0]),z0,True))+list(base.triangulate(Polygon(loops[-1]),z1))
        for (a,bb),(lo,hi) in zip(zip(profiles,profiles[1:]),zip(loops,loops[1:])):
            for i in range(len(lo)):
                j=(i+1)%len(lo);q=np.array([[*lo[i],a[0]],[*lo[j],a[0]],[*hi[j],bb[0]],[*hi[i],bb[0]]]);faces.extend([q[[0,1,2]],q[[0,2,3]]])
        put(name,base.mesh(faces),material,loc,rot)
    def ring(name,p,material,loc,rot=None,n=96):put(name,base.revolved(list(p),n),material,loc,rot)
    # One angular lattice on all mating surfaces of each objective.
    lens_n=144 if dense else 84
    dark=mat((10,12,16),0,.60);glass=mat((10,13,17),.03,.17)
    put('Aluminium enclosure',enclosure(profile,dense=dense),mat(metal,.52,.37))
    plate('Rear matte glass',GW,GH,CORNER-.70,Z-.16,Z,.045,mat(back,0,.40))
    # Coplanar glass and OLED regions, with separate round camera aperture and earpiece.
    display=rr(DW,DH,display_radius);selfie=Point(0,SELFIE_Y).buffer(1.70,quad_segs=28)
    slit=translate(rr(13.2,.30,.145),yoff=RECEIVER_Y)
    put('Front black glass',helper.apertured_glass(GW,GH,CORNER-.70,-Z,-Z+.16,[display,slit]),glass)
    put('OLED active area',helper.extrude(display.difference(selfie),-Z,-Z+.16),glass)
    if screen=='on':
        im=wallpaper(color);m=s.geometry['OLED active area'];v=m.vertices
        m.visual=TextureVisuals(uv=np.clip(np.column_stack((.5-v[:,0]/(DW/1000),.5+v[:,2]/(DH/1000))),0,1),material=PBRMaterial(name='Original illuminated display',baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.6]*3,baseColorFactor=[1.]*4,metallicFactor=0,roughnessFactor=.22))
    front=(math.pi,[1,0,0]);loc=(0,SELFIE_Y,-Z)
    ring('Selfie black aperture',[(.92,-.16),(1.70,-.16),(1.70,0),(.92,-.020)],mat((3,4,6),0,.19),loc,front,112)
    ring('Selfie cover glass',[(.48,-.15),(.92,-.15),(.92,-.020),(.70,-.027),(.48,-.035)],mat((9,13,20),.05,.14),loc,front,112)
    ring('Selfie pupil',[(0,-.15),(.48,-.15),(.48,-.035),(.34,-.024),(.20,-.018),(0,-.015)],mat((17,27,42),.20,.09),loc,front,112)
    plate('Receiver recess floor',13.18,.28,.135,-Z+.06,-Z+.10,.008,dark,(0,RECEIVER_Y,0))
    receiver=Polygon(base.outline(13.04,.245,.12),[Point(-6+i*.5,0).buffer(.064,quad_segs=5 if dense else 2).exterior.coords for i in range(25)])
    put('Receiver perforated grille',helper.extrude(receiver,0,.022),mat((36,39,42),.20,.60),(0,RECEIVER_Y,-Z+.04),front)
    # Three individual camera rings on flat glass, no common raised camera island.
    polished=tuple(min(255,round(.32*m+.27*b+.41*255)) for m,b in zip(metal,back))
    for i,((x,y),pupil) in enumerate(zip(LENSES,(1.48,1.85,1.38)),1):
        loc=(x,y,Z);p=f'Lens {i} '
        def lens(name,profile,material):ring(p+name,profile,material,loc,n=lens_n)
        # Smooth machined shoulder, narrow silver crown, continuous radial joins.
        lens('satin aluminium barrel',[(5.74,-.03),(6.36,-.03),(6.47,.01),(6.56,.075),(6.62,.16),(6.65,.24),(6.65,.96),(6.63,1.035),(6.58,1.08),(5.85,1.08),(5.74,.79)],mat(metal,.58,.35))
        lens('polished rim',[(5.85,1.08),(6.58,1.08),(6.58,1.105),(6.54,1.18),(6.49,1.23),(6.43,1.25),(6.08,1.25),(6.00,1.23),(5.94,1.17)],mat(polished,.80,.20))
        lens('optical backing',[(0,.49),(5.85,.49),(5.85,.59),(0,.59)],mat((3,4,6),0,.55))
        lens('black surround',[(5.64,.59),(5.85,.59),(5.85,1.08),(5.94,1.17),(5.85,1.19),(5.72,1.16),(5.64,1.10)],mat((8,10,13),.08,.24))
        shoulder=3.0
        well=[(shoulder,.59),(5.64,.59)]
        for r in np.linspace(5.64,shoulder,48):
            t=(r-shoulder)/(5.64-shoulder);u=min(1.,t/.70)
            well.append((r,.76+.34*(u*u*(3-2*u))))
        lens('optical stack',well if dense else well[:2]+reduce_profile(well[2:]),mat((5,7,10),.035,.39))
        cone=[(pupil,.59),(shoulder,.59)]
        for r in np.linspace(shoulder,pupil,36):
            t=(shoulder-r)/(shoulder-pupil);cone.append((r,.76+.29*t*t+.06*t))
        lens('inner optical cone',cone if dense else cone[:2]+reduce_profile(cone[2:]),mat((16,21,30),.10,.17))
        dome=[(0,.59),(pupil,.59)]+[(r,1.11+.135*(1-(r/pupil)**2)) for r in np.linspace(pupil,0,48)]
        lens('convex pupil',dome if dense else dome[:2]+reduce_profile(dome[2:],.002),mat((21,35,55),.18,.085))
    fx,fy=FLASH
    # Flash: flush shallow diffuser with a softly warm phosphor centre.
    ring('Flash bezel',[(1.60,-.01),(1.98,-.01),(1.98,.04),(1.90,.075),(1.60,.075)],mat(tuple(round(.65*b+.35*m) for b,m in zip(back,metal)),.18,.38),(fx,fy,Z),n=112 if dense else 64)
    n=112 if dense else 64
    ring('Flash diffuser',[(.77,0),(1.67,0),(1.67,.065),(1.55,.09),(1.25,.102),(.77,.112)],mat((229,225,209),0,.39),(fx,fy,Z),n=n)
    ring('Flash inner emitter',[(0,0),(.77,0),(.77,.112),(.66,.115),(.40,.118),(0,.12)],mat((230,217,179),0,.43),(fx,fy,Z),n=n)
    # One volume rocker and one side key, on front-right = rear-left.
    side=(-math.pi/2,[0,1,0])
    for name,y,length in profile.controls:
        loc=(-W/2,H/2-y,0)
        n=20 if dense else 10
        gasket=rr(2.38,length+.26,1.04,n=n).difference(rr(2.19,length+.08,.82,n=n))
        put(name+' seam',helper.extrude(gasket,-.26,-.04),dark,loc,side)
        plate(name,2.13,length,.73,-.12,.38,.10,mat(metal,.53,.36),loc,side)
    frame_profile=SimpleNamespace(dimensions=(W,H,D),frame_profile=FRAME)
    for i,(nx,ny,c) in enumerate(profile.antennas,1):
        put('Antenna separator '+str(i),helper.edge_band(frame_profile,nx,ny,c,.80),mat(tuple(round(v*.77) for v in metal),0,.46))
    bottom=(math.pi/2,[1,0,0]);top=(-math.pi/2,[1,0,0])
    # USB-C receptacle: metal sleeve, insulating tongue, recessed backing and contacts.
    plate('USB dark recess floor',8.7,2.4,1.17,-.015,.035,.016,dark,(0,-H/2+2.10,0),bottom)
    sleeve=Polygon(base.outline(8.76,2.48,1.20),[base.outline(7.80,1.74,.84)])
    put('USB connector inner sleeve',helper.extrude(sleeve,0,.85),mat((128,132,137),.79,.24),(0,-H/2+1.01,0),bottom)
    plate('USB tongue',6.5,.57,.27,-.015,1.42,.075,mat((39,41,44),0,.47),(0,-H/2+2.04,0),bottom)
    for i in range(12):
        x=(i-5.5)*.49
        plate('USB contact '+str(i),.19,.12,.055,0,.65,.025,mat((182,151,80),.75,.28),(x,-H/2+1.52,-.30),bottom)
    # A single recessed speaker slit, not iPhone-style separate holes.
    loc=(SPEAKER_X,-H/2+1.25,0)
    plate('Speaker slot backing',10.26,1.03,.51,-.015,.03,.016,dark,loc,bottom)
    # Genuine perforated insert inside the slot, visible under close lighting.
    outer=rr(10.20,1.02,.505);holes=[]
    for i in range(-19,20):
        for j in (-1,0,1):
            p=Point(i*.25+(j%2)*.12,j*.28).buffer(.081,quad_segs=4 if dense else 2)
            if outer.contains(p):holes.append(p.exterior.coords)
    put('Speaker perforated grille',helper.extrude(Polygon(outer.exterior.coords,holes),0,.06),mat((29,32,35),.20,.60),(SPEAKER_X,-H/2+.39,0),bottom)
    # SIM tray seated inside actual bottom pocket, with genuine eject aperture.
    tray=rr(15.74,2.55,1.24);eject=Point(6.46,0).buffer(.48,quad_segs=20 if dense else 8)
    put('SIM tray',helper.extrude(tray.difference(eject),.04,.33),mat(metal,.73,.34),(SIM_X,-H/2+.37,0),bottom)
    plate('SIM recess backing',15.83,2.66,1.30,-.015,.035,.02,dark,(SIM_X,-H/2+.44,0),bottom)
    for name,x,loc,rot,r in [('Bottom microphone',MIC_X,-H/2+.85,bottom,.58)]+[(name,x,H/2-.85,top,.51) for name,x in zip(('Top microphone','Top air vent'),TOP_HOLES)]:
        ring(name+' backing',[(0,-.015),(r,-.015),(r,.035),(0,.035)],dark,(x,loc,0),rot,48)
    return s


def glb_scene(s,*,profile=PROFILE):return base.glb_scene(s,display_m=tuple(v/1000 for v in profile.display[:2]))


def validate(s,*,profile=PROFILE):
    W,H,D=profile.dimensions
    for n,m in s.geometry.items():
        assert np.isfinite(m.vertices).all() and (m.area_faces>1e-14).all(),n
        assert m.is_watertight and m.is_winding_consistent and m.volume>0,n
    f=s.geometry['Aluminium enclosure'];assert np.allclose(f.extents,[W/1000,(D-.28)/1000,H/1000],atol=1e-8)
    assert len(f.split(only_watertight=False))==1
    assert np.isclose(s.geometry['Front black glass'].bounds[1,1]-s.geometry['Rear matte glass'].bounds[0,1],D/1000)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='cobalt-violet');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s24.glb'));p.add_argument('--dense',action='store_true',help='Audit only: dense sampling of the same geometry');a=p.parse_args()
    s=build(a.color,a.screen,dense=a.dense);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
