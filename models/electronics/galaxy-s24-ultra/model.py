"""R009C: Galaxy S24 Ultra external visual proxy with separate S Pen.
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
spec=importlib.util.spec_from_file_location('r009_family',ROOT.parent/'galaxy-s24'/'model.py')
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

def pocket_shapes(profile=PROFILE):
    return family.pocket_shapes(profile)+[(translate(family.rr(*PEN_SIZE,1.77),xoff=profile.pen_x),profile.pen_depth)]


def enclosure(profile=PROFILE):
    """Solid outer frame with true pen channel, bottom ports and top holes."""
    W,H,D=profile.dimensions; flat=profile.frame[5][0]
    m=base.loft(W,H,profile.corner,profile.frame,pocket_shapes(profile));t=m.triangles
    mask=np.all(np.isclose(t[:,:,1],H/2,atol=1e-8),axis=1)&np.all(np.abs(t[:,:,2])<=flat+1e-8,axis=1)
    assert mask.sum()==2
    panel=Polygon(t[mask][0][:,[0,2]]*[-1,1]).union(Polygon(t[mask][1][:,[0,2]]*[-1,1]))
    holes=[Point(-x,0).buffer(.56,quad_segs=20) for x in profile.top_holes]
    assert all(panel.contains(p) for p in holes)
    panel=Polygon(panel.exterior.coords,[p.exterior.coords for p in holes]);faces=list(t[~mask])
    def xyz(q,d=0):return [-q[0],H/2-d,q[1]]
    for tri in shapely.constrained_delaunay_triangles(orient(panel,1)).geoms:
        faces.append([xyz(q) for q in list(orient(tri,1).exterior.coords)[:3]])
    for p in holes:
        loop=list(orient(p,1).exterior.coords)
        for a,b in zip(loop,loop[1:]):faces.extend([[xyz(a),xyz(b),xyz(b,.85)],[xyz(a),xyz(b,.85),xyz(a,.85)]])
        for tri in shapely.constrained_delaunay_triangles(p).geoms:faces.append([xyz(q,.85) for q in list(orient(tri,1).exterior.coords)[:3]])
    return base.mesh(faces)


def build(color='titanium-gray',screen='off',*,profile=PROFILE,colors=COLORS):
    W,H,D=profile.dimensions; Z=D/2; PEN_X=profile.pen_x
    LENSES,FLASH=profile.lenses,profile.flash
    SMALL,LASER,MIC=profile.small,profile.laser,profile.mic
    pen_extension=profile.pen_length-104.6
    if color not in colors or screen not in ('off','on'):raise ValueError('invalid color or display state')
    back,metal,_,pen,preset=colors[color]
    s=family.build(preset,screen,profile=profile)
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
        put(name,base.loft(w,h,r,[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]),material,loc,rot)
    def ring(name,p,material,loc,rot=None,n=112):put(name,base.revolved(list(p),n),material,loc,rot)
    for n in list(s.geometry):
        if n.startswith(('Lens ','Flash ')) or n=='Aluminium enclosure':s.delete_geometry(n)
    # Replace materials by geometry role, without mutating shared family presets.
    s.geometry['Rear matte glass'].visual=TextureVisuals(material=mat(back,0,.43))
    for n,m in s.geometry.items():
        if n.startswith('Antenna separator'):m.visual=TextureVisuals(material=mat(tuple(round(v*.76) for v in metal),0,.46))
        elif n in ('Side key','Volume rocker','SIM tray'):m.visual=TextureVisuals(material=mat(metal,.82,.33))
    put('Titanium enclosure',enclosure(profile),mat(metal,.82,.34))
    # Separate large cameras: outer barrel, polished lip, deep optical assembly.
    polished=tuple(min(255,round(.78*v+.22*255)) for v in metal)
    dark=mat((4,6,9),0,.50);black=mat((7,10,14),.12,.20)
    for i,((x,y),pupil) in enumerate(zip(LENSES,(1.72,2.18,2.15)),1):
        loc=(x,y,Z);p=f'Camera {i} '
        ring(p+'titanium barrel',[(6.63,-.03),(7.32,-.03),(7.55,.09),(7.65,.24),(7.65,1.67),(7.54,1.83),(6.75,1.83),(6.62,1.55)],mat(metal,.82,.30),loc)
        ring(p+'polished lip',[(6.73,1.78),(7.56,1.78),(7.53,1.94),(7.38,2.08),(6.94,2.08),(6.76,1.93)],mat(polished,.86,.16),loc)
        ring(p+'dark backing',[(0,1.13),(6.68,1.13),(6.68,1.27),(0,1.27)],dark,loc)
        ring(p+'black surround',[(6.24,1.30),(6.78,1.30),(6.78,1.94),(6.62,2.00),(6.26,1.94)],black,loc)
        opening=3.28 if i!=3 else 3.68
        ring(p+'optical cone',[(opening,1.27),(6.30,1.27),(6.30,1.90),(5.94,1.94),(5.42,1.91),(4.78,1.85),(4.16,1.76),(opening,1.66)],mat((15,22,32),.58,.16),loc)
        if i!=3:
            ring(p+'inner optical cone',[(pupil+.02,1.23),(3.25,1.23),(3.25,1.65),(3.04,1.68),(2.80,1.75),(2.60,1.82),(pupil+.02,1.70)],mat((24,35,49),.72,.12),loc)
            ring(p+'convex pupil',[(0,1.24),(pupil,1.24)]+[(pupil*math.cos(a),1.69+.31*math.sin(a)) for a in np.linspace(0,math.pi/2,24)],mat((29,46,74),.68,.105),loc)
        else:
            # Visible rectangular folded-telephoto pupil inside circular cover.
            q=family.rr(4.65,5.75,1.02)
            ring(p+'periscope base',[(0,1.25),(3.63,1.25),(3.63,1.63),(0,1.63)],black,loc)
            put(p+'rectangular aperture',helper.extrude(Polygon(family.rr(5.35,6.43,1.26).exterior.coords,[q.exterior.coords]),1.62,1.88),mat((15,18,24),.32,.19),loc)
            plate(p+'periscope optical surface',4.55,5.65,.98,1.63,1.89,.12,mat((25,39,62),.65,.12),loc)
    # Smaller 3x camera and separate laser autofocus sensor.
    for name,(x,y),is_camera in [('Camera 4',SMALL,True),('Laser AF',LASER,False)]:
        loc=(x,y,Z);rise=.94 if is_camera else .49
        ring(name+' metal rim',[(3.16,-.02),(3.83,-.02),(3.94,.09),(3.94,rise-.10),(3.80,rise),(3.35,rise),(3.16,rise-.13)],mat(polished,.83,.20),loc)
        ring(name+' dark backing',[(0,0),(3.28,0),(3.28,rise-.16),(0,rise-.16)],black,loc)
        if is_camera:
            ring(name+' optical cone',[(1.34,.10),(3.26,.10),(3.26,.77),(2.80,.82),(2.25,.78),(1.34,.67)],mat((11,18,28),.48,.13),loc)
            ring(name+' convex pupil',[(0,.1),(1.41,.1)]+[(1.41*math.cos(a),.62+.23*math.sin(a)) for a in np.linspace(0,math.pi/2,20)],mat((28,45,73),.68,.10),loc)
        else:
            ring(name+' optical window',[(0,.12),(3.27,.12),(3.27,.39),(0,.39)],mat((11,15,20),.18,.19),loc)
            for k,dx in enumerate((-.96,.96)):
                ring(name+' sensor '+str(k+1),[(0,0),(.57,0),(.57,.015),(0,.015)],mat((26,34,44),.3,.16),(x+dx,y,Z+.39),n=48)
    loc=(*FLASH,Z)
    ring('Flash bezel',[(1.70,-.01),(2.04,-.01),(2.04,.04),(1.95,.075),(1.70,.075)],mat(metal,.6,.30),loc)
    ring('Flash diffuser',[(0,0),(1.75,0),(1.75,.065),(1.64,.09),(0,.09)],mat((235,228,203),0,.30),loc)
    ring('Rear microphone',[(0,-.02),(.37,-.02),(.37,.008),(0,.008)],dark,(*MIC,Z),n=48)
    # Complete seated S Pen; shaft and tip are inside a real 105.1 mm channel.
    axis=(-math.pi/2,[1,0,0]);loc=(PEN_X,-H/2,0)
    plate('S Pen click cap',5.8,4.35,1.66,0,1.35,.13,mat(metal,.68,.30),loc,axis)
    plate('S Pen collar',5.46,4.07,1.57,1.35,3.8,.14,mat(pen,0,.43),loc,axis)
    plate('S Pen shaft',5.40,4.02,1.55,3.8,100.9+pen_extension,.45,mat(pen,0,.43),loc,axis)
    plate('S Pen side key',2.0,10.8,.88,-.08,.14,.08,mat(pen,0,.32),(PEN_X,-H/2+74.+pen_extension,-2.01),(math.pi,[1,0,0]))
    # Tapered nib, oriented toward the internal end of the channel.
    ring('S Pen tapered nib',[(0,0),(1.47,0),(1.30,1.05),(.48,2.85),(.23,3.70),(0,3.70)],mat((38,39,42),0,.43),(PEN_X,-H/2+100.9+pen_extension,0),axis,64)
    return s


def coating_texture():
    """Original radial anti-reflection tint; illumination is left to the renderer."""
    from PIL import Image
    y,x=np.mgrid[-1:1:128j,-1:1:128j];r=np.clip(np.hypot(x,y),0,1)
    t=np.exp(-((r-.56)/.24)**2);edge=np.exp(-((r-.92)/.065)**2)
    bands=.5+.5*np.cos(r*math.pi*5)
    c=np.array([19.,30.,48.])+t[:,:,None]*[12,19,24]+edge[:,:,None]*[7,10,5]+bands[:,:,None]*[2,3,4]
    return Image.fromarray(np.uint8(np.clip(c,0,255)))


def glb_scene(s,*,profile=PROFILE):
    out=family.glb_scene(s,profile=profile)
    im=coating_texture();material=PBRMaterial(name='Procedural optical coating',baseColorTexture=im,baseColorFactor=[1.]*4,metallicFactor=.60,roughnessFactor=.11)
    for name,m in out.geometry.items():
        if name.startswith('Camera ') and (name.endswith('convex pupil') or name.endswith('periscope optical surface')):
            v=m.vertices[:,[0,2]];uv=np.clip((v-v.min(axis=0))/np.ptp(v,axis=0),0,1)
            m.visual=TextureVisuals(uv=uv,material=material)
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
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='titanium-gray');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s24-ultra.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True));print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
