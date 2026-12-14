"""R009C v2: Galaxy S24 Ultra external visual proxy with separate S Pen.
Construction mm; authoring metres Z-up; GLB Y-up, rear +Z.
Nominal manufacturer envelope; local dimensions estimated from public imagery.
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
spec=importlib.util.spec_from_file_location('r009_family',ROOT.parent/'galaxy-s24'/'model_v2.py')
family=importlib.util.module_from_spec(spec);spec.loader.exec_module(family)
base,helper=family.base,family.helper
W,H,D=79.,162.3,8.6; Z=D/2
DW,DH=72.60,157.30
PEN_X=32.3; PEN_DEPTH=105.1; PEN_SIZE=(6.1,4.65)
# Rear-view positions estimated from photographs; pen is on front-left (rear +X).
LENSES=tuple((14.9-W/2,H/2-y) for y in (13.7,33.2,52.7))
SMALL=(31.2-W/2,H/2-33.2); LASER=(31.2-W/2,H/2-13.7)
FLASH=(31.2-W/2,H/2-23.45)
MIC=(23.2-W/2,H/2-13.7)
FRAME=((-4.16,.70),(-4.06,.47),(-3.85,.25),(-3.45,.09),(-2.95,0),(2.95,0),(3.45,.09),(3.85,.25),(4.06,.47),(4.16,.70))
PROFILE=SimpleNamespace(dimensions=(W,H,D),display=(DW,DH,1.3),glass=(W-1.4,H-1.4),corner=2.2,frame=FRAME,lenses=LENSES,flash=FLASH,selfie_y=H/2-5.0,receiver_y=H/2-1.08,speaker_x=16.5,sim_x=-19.5,mic_x=-8.05,top_holes=(-13.4,-19.2),controls=(('Volume rocker',42.,20.5),('Side key',68.,11.0)),antennas=((1,0,66),(-1,0,66),(1,0,-66),(-1,0,-66),(0,1,16.0),(0,-1,-30.3),(0,-1,25.9)))
# Base glass, satin titanium frame, display accent, stylus shaft. Not measured reflectance.
COLORS={
 'titanium-gray':((171,165,153),(172,166,154),(173,169,152),(100,98,93),'marble-gray'),
 'titanium-black':((44,47,50),(88,89,87),(85,104,121),(40,42,45),'onyx-black'),
 'titanium-violet':((77,78,100),(176,171,162),(129,135,198),(67,67,85),'cobalt-violet'),
 'titanium-yellow':((239,225,182),(202,188,153),(235,202,135),(132,121,95),'amber-yellow'),
 'titanium-blue':((172,185,208),(91,94,100),(147,184,227),(57,64,78),'sapphire-blue'),
 'titanium-green':((190,205,186),(95,104,96),(150,201,170),(64,74,63),'jade-green'),
 'titanium-orange':((196,139,112),(99,89,80),(238,165,117),(90,72,61),'sandstone-orange'),
}

PROFILE.pen_x=PEN_X; PROFILE.pen_depth=PEN_DEPTH; PROFILE.pen_length=104.6
PROFILE.small=SMALL; PROFILE.laser=LASER; PROFILE.mic=MIC

original_pockets=family.pocket_shapes

def pocket_shapes(profile=PROFILE):
    return original_pockets(profile)+[(translate(family.rr(*PEN_SIZE,1.77),xoff=profile.pen_x),profile.pen_depth)]


# Isolated S24 v2 module: preserve Ultra's pen channel while reusing
# the optically matched front, true control recesses and connector assemblies.
family.PROFILE=PROFILE
family.pocket_shapes=pocket_shapes

def enclosure(profile=PROFILE,*,dense=False):
    return family.enclosure(profile,dense=dense)


def build(color='titanium-gray',screen='off',*,dense=False):
    profile=PROFILE;colors=COLORS
    W,H,D=profile.dimensions; Z=D/2; PEN_X=profile.pen_x
    LENSES,FLASH=profile.lenses,profile.flash
    SMALL,LASER,MIC=profile.small,profile.laser,profile.mic
    pen_extension=profile.pen_length-104.6
    if color not in colors or screen not in ('off','on'):raise ValueError('invalid color or display state')
    back,metal,_,pen,preset=colors[color]
    s=family.build(preset,screen,dense=dense)
    # Reuse tested front/connector primitives but not the S24 cameras or enclosure.
    mats={}
    def mat(rgb,metallic=0.,rough=.35):
        key=(rgb,metallic,rough)
        if key not in mats:
            linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
            mats[key]=PBRMaterial(name='ultra_'+str(len(mats)),baseColorFactor=[*linear,1],metallicFactor=metallic,roughnessFactor=rough)
        return mats[key]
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
    def ring(name,p,material,loc,rot=None,n=None):
        n=(144 if dense else 84) if n is None else n
        put(name,base.revolved(list(p),n),material,loc,rot)
    def adapt(p,eps=.0035):return p if dense else p[:2]+family.reduce_profile(p[2:],eps)
    for n in list(s.geometry):
        if n.startswith(('Lens ','Flash ')) or n=='Aluminium enclosure':s.delete_geometry(n)
    # Replace materials by geometry role, without mutating shared family presets.
    s.geometry['Rear matte glass'].visual=TextureVisuals(material=mat(back,0,.43))
    for n,m in s.geometry.items():
        if n.startswith('Antenna separator'):m.visual=TextureVisuals(material=mat(tuple(round(v*.76) for v in metal),0,.46))
        elif n in ('Side key','Volume rocker','SIM tray'):m.visual=TextureVisuals(material=mat(metal,.72,.36))
    put('Titanium enclosure',enclosure(profile,dense=dense),mat(metal,.82,.36))
    # Continuous mating radii on a shared angular lattice, polished thin crowns,
    # dark optical wells and curved pupils. The folded telephoto has its own aperture.
    polished=tuple(min(255,round(.53*v+.47*255)) for v in metal)
    dark=mat((4,6,9),0,.50);black=mat((7,10,14),.08,.24)
    for i,((x,y),pupil) in enumerate(zip(LENSES,(1.72,2.18,2.15)),1):
        loc=(x,y,Z);p=f'Camera {i} '
        ring(p+'titanium barrel',[(6.63,-.03),(7.32,-.03),(7.46,.025),(7.56,.105),(7.62,.17),(7.65,.24),(7.65,1.67),(7.60,1.76),(7.54,1.83),(6.75,1.83),(6.63,1.55)],mat(metal,.73,.34),loc)
        ring(p+'polished lip',[(6.75,1.83),(7.54,1.83),(7.53,1.94),(7.46,2.03),(7.38,2.08),(6.94,2.08),(6.85,2.04),(6.76,1.93)],mat(polished,.86,.19),loc)
        ring(p+'dark backing',[(0,1.13),(6.75,1.13),(6.75,1.27),(0,1.27)],dark,loc)
        ring(p+'black surround',[(6.30,1.27),(6.75,1.27),(6.75,1.83),(6.76,1.93),(6.94,2.08),(6.70,2.04),(6.46,1.98),(6.30,1.94)],black,loc)
        opening=3.28 if i!=3 else 3.68
        well=[(opening,1.27),(6.30,1.27)]
        for r in np.linspace(6.30,opening,48):
            t=(r-opening)/(6.30-opening);u=min(1.,t/.85);well.append((r,1.63+.31*u*u*(3-2*u)))
        ring(p+'optical cone',adapt(well,.0015),mat((5,8,11),.06,.34),loc)
        if i!=3:
            cone=[(pupil,1.27),(opening,1.27)]+[(r,1.63+.20*((opening-r)/(opening-pupil))**2) for r in np.linspace(opening,pupil,36)]
            ring(p+'inner optical cone',adapt(cone,.0008),mat((13,20,29),.14,.18),loc)
            dome=[(0,1.27),(pupil,1.27)]+[(r,1.83+.155*(1-(r/pupil)**2)) for r in np.linspace(pupil,0,48)]
            ring(p+'convex pupil',adapt(dome,.0005),mat((20,32,49),.22,.095),loc)
        else:
            q=family.rr(4.55,5.65,.98)
            ring(p+'periscope base',[(0,1.25),(3.68,1.25),(3.68,1.63),(0,1.63)],black,loc)
            put(p+'rectangular aperture',helper.extrude(Polygon(family.rr(5.18,6.29,1.27).exterior.coords,[q.exterior.coords]),1.62,1.74),mat((6,8,11),0,.62),loc)
            plate(p+'periscope optical surface',4.55,5.65,.98,1.63,1.83,.08,mat((18,30,49),.24,.17),loc)
    n=112 if dense else 60
    for name,(x,y),is_camera in [('Camera 4',SMALL,True),('Laser AF',LASER,False)]:
        loc=(x,y,Z);rise=.94 if is_camera else .49
        ring(name+' metal rim',[(3.16,-.02),(3.83,-.02),(3.94,.09),(3.94,rise-.10),(3.87,rise-.035),(3.80,rise),(3.35,rise),(3.16,rise-.13)],mat(polished,.83,.20),loc,n=n)
        ring(name+' dark backing',[(0,0),(3.35,0),(3.35,rise-.16),(0,rise-.16)],black,loc,n=n)
        if is_camera:
            well=[(1.41,.10),(3.35,.10)]+[(r,.65+.29*((r-1.41)/(3.35-1.41))**2) for r in np.linspace(3.35,1.41,40)]
            ring(name+' optical cone',adapt(well,.0015),mat((9,13,20),.10,.24),loc,n=n)
            dome=[(0,.1),(1.41,.1)]+[(r,.65+.205*(1-(r/1.41)**2)) for r in np.linspace(1.41,0,40)]
            ring(name+' convex pupil',adapt(dome,.0005),mat((20,34,52),.20,.10),loc,n=n)
        else:
            ring(name+' optical window',[(0,.12),(3.35,.12),(3.35,.49),(0,.49)],mat((9,12,16),.09,.24),loc,n=n)
            for k,dx in enumerate((-.96,.96)):
                ring(name+' sensor '+str(k+1),[(0,0),(.57,0),(.57,.012),(0,.012)],mat((4,7,10),.12,.18),(x+dx,y,Z+.49),n=64 if dense else 32)
    loc=(*FLASH,Z);n=96 if dense else 48
    ring('Flash bezel',[(1.70,-.01),(2.04,-.01),(2.04,.04),(1.95,.075),(1.70,.075)],mat(tuple(round(.65*b+.35*m) for b,m in zip(back,metal)),.18,.38),loc,n=n)
    ring('Flash diffuser',[(.77,0),(1.75,0),(1.75,.065),(1.64,.09),(1.25,.102),(.77,.112)],mat((229,225,209),0,.39),loc,n=n)
    ring('Flash inner emitter',[(0,0),(.77,0),(.77,.112),(.66,.115),(.40,.118),(0,.12)],mat((230,217,179),0,.43),loc,n=n)
    ring('Rear microphone',[(0,-.02),(.37,-.02),(.37,.008),(0,.008)],dark,(*MIC,Z),n=48 if dense else 24)
    # Complete seated S Pen; shaft and tip are inside a real 105.1 mm channel.
    axis=(-math.pi/2,[1,0,0]);loc=(PEN_X,-H/2,0)
    plate('S Pen click cap',5.8,4.35,1.66,0,1.35,.13,mat(metal,.68,.30),loc,axis)
    plate('S Pen collar',5.46,4.07,1.57,1.35,3.8,.14,mat(pen,0,.43),loc,axis)
    plate('S Pen shaft',5.40,4.02,1.55,3.8,100.9+pen_extension,.45,mat(pen,0,.43),loc,axis)
    plate('S Pen side key',2.0,10.8,.88,-.08,.14,.08,mat(pen,0,.32),(PEN_X,-H/2+74.+pen_extension,-2.01),(math.pi,[1,0,0]))
    # Tapered nib, oriented toward the internal end of the channel.
    ring('S Pen tapered nib',[(0,0),(1.47,0),(1.30,1.05),(.48,2.85),(.23,3.70),(0,3.70)],mat((38,39,42),0,.43),(PEN_X,-H/2+100.9+pen_extension,0),axis,64 if dense else 32)
    return s


def coating_texture():
    """Original radial anti-reflection tint; illumination is left to the renderer."""
    from PIL import Image
    y,x=np.mgrid[-1:1:128j,-1:1:128j];r=np.clip(np.hypot(x,y),0,1)
    t=np.exp(-((r-.56)/.24)**2);edge=np.exp(-((r-.92)/.065)**2)
    bands=.5+.5*np.cos(r*math.pi*5)
    c=np.array([12.,18.,26.])+t[:,:,None]*[5,8,13]+edge[:,:,None]*[3,5,4]+bands[:,:,None]*[1,1,2]
    return Image.fromarray(np.uint8(np.clip(c,0,255)))


def glb_scene(s,*,profile=PROFILE):
    out=family.glb_scene(s,profile=profile)
    im=coating_texture();material=PBRMaterial(name='Procedural optical coating',baseColorTexture=im,baseColorFactor=[1.]*4,metallicFactor=.20,roughnessFactor=.10)
    for name,m in out.geometry.items():
        if name.startswith('Camera ') and (name.endswith('convex pupil') or name.endswith('periscope optical surface')):
            v=m.vertices[:,[0,2]];uv=np.clip((v-v.min(axis=0))/np.ptp(v,axis=0),0,1)
            m.visual=TextureVisuals(uv=uv,material=(PBRMaterial(name='Procedural periscope coating',baseColorTexture=im,baseColorFactor=[1.]*4,metallicFactor=.14,roughnessFactor=.18) if name.endswith('periscope optical surface') else material))
    return out


def validate(s,*,profile=PROFILE):
    W,H,D=profile.dimensions
    for n,m in s.geometry.items():
        assert np.isfinite(m.vertices).all() and (m.area_faces>1e-14).all(),n
        assert m.is_watertight and m.is_winding_consistent and m.volume>0,n
    f=s.geometry['Titanium enclosure'];assert np.allclose(f.extents,[W/1000,(D-.28)/1000,H/1000],atol=1e-8)
    assert len(f.split(only_watertight=False))==1
    assert np.isclose(s.geometry['Front black glass'].bounds[1,1]-s.geometry['Rear matte glass'].bounds[0,1],D/1000)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='titanium-gray');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s24-ultra.glb'));p.add_argument('--dense',action='store_true');a=p.parse_args()
    s=build(a.color,a.screen,dense=a.dense);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True));print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
