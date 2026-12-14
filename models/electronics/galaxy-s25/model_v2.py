"""R010A v2 candidate: Galaxy S25 exterior visual proxy, international Sub6.
Authoring millimetres, scene metres; Z-up authoring, glTF Y-up, rear +Z.
Nominal manufacturer envelope, local dimensions estimated from product imagery.
"""
import argparse
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

ROOT = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Isolated instance of the accepted S24 v2 family, without editing its source.
family = load('r010a_v2_family', ROOT.parent/'galaxy-s24'/'model_v2.py')
optics = load('r010a_v2_optics', ROOT/'optics_v2.py')
base = family.base
W, H, D = 70.5, 146.9, 7.2
Z = D/2
DW, DH = 66., 143.
GW, GH = W-1.4, H-1.4
CORNER = 8.6
FRAME = tuple((round(z+(-.20 if z>0 else .20),3), i) for z, i in family.FRAME)
LENSES = tuple((12.6-W/2,H/2-y) for y in (12.6,28.7,44.8))
FLASH = (26.7-W/2,H/2-20.7)
LENS_DIAMETER, LENS_RISE = 14.4, 1.85
PROFILE = SimpleNamespace(dimensions=(W,H,D), display=(DW,DH,6.45), glass=(GW,GH),
    corner=CORNER, frame=FRAME, lenses=LENSES, flash=FLASH, selfie_y=H/2-5.0,
    receiver_y=H/2-1.10, speaker_x=-18.7, sim_x=17.3, mic_x=8.05, top_holes=(-11.4,-15.8),
    controls=(('Volume rocker',36.,20.),('Side key',61.,11.)),
    antennas=((1,0,61),(-1,0,61),(1,0,-60),(-1,0,-60),(0,1,9.5),(0,-1,-26),(0,-1,26)))
COLORS = {
    'navy':((48,70,120),(51,75,126),(94,127,205)),
    'icyblue':((181,198,219),(167,187,209),(163,197,234)),
    'mint':((183,215,201),(158,194,179),(146,209,187)),
    'silver-shadow':((185,187,190),(174,178,184),(184,195,210)),
    'blueblack':((37,43,53),(54,61,73),(76,100,147)),
    'coralred':((214,80,74),(189,70,65),(232,111,105)),
    'pinkgold':((223,190,170),(200,167,147),(235,184,158)),
}


def wallpaper(color):
    """Original flowing layered glass ribbons, no official art copied."""
    from PIL import Image
    h,w=900,416;y,x=np.mgrid[0:h,0:w];x=x/w-.5;y=y/h
    tint=np.array(COLORS[color][2],float)
    t=.30+.37*(1-y)+.07*np.cos(2*np.pi*x)
    c=t[:,:,None]*tint+[17,21,32]
    for i,(center,width,phase) in enumerate(((.30,.26,.7),(.56,.29,2.1),(.82,.31,3.8))):
        curve=center+.17*np.sin((x+.5)*math.pi*1.35+phase)
        q=(y-curve)/width;r=np.clip(np.abs(q),0,1)
        mask=np.clip((1-np.abs(q))*180,0,1)
        shade=.39+.46*np.sqrt(1-r*r)+.19*(1-q)*.5
        edge=.23*np.exp(-((q+.91)/.075)**2)
        layer=shade[:,:,None]*tint+edge[:,:,None]*[220,224,235]+[10,14,23]
        c=c*(1-mask[:,:,None])+layer*mask[:,:,None]
    return Image.fromarray(np.uint8(np.clip(c,0,255)))


def coating_texture():
    """Subtle neutral-indigo pupil tint; no baked light highlights."""
    from PIL import Image
    y,x=np.mgrid[-1:1:128j,-1:1:128j];r=np.clip(np.hypot(x,y),0,1)
    a=np.exp(-((r-.56)/.24)**2);center=np.exp(-(r/.38)**2)
    c=np.array([19.,26.,42.])+a[:,:,None]*[7,12,24]+center[:,:,None]*[3,5,8]
    return Image.fromarray(np.uint8(np.clip(c,0,255)))


def rear_material(color):
    """Deterministic fine pigment/roughness grain; no baked illumination."""
    from PIL import Image
    rng=np.random.default_rng(2510)
    h,w=512,256
    pigment=rng.normal(0,.92,(h,w))
    tint=np.asarray(COLORS[color][0],dtype=float)
    rgb=np.uint8(np.clip(np.rint(tint+pigment[:,:,None]),0,255))
    rough=np.uint8(np.clip(np.rint(105+rng.normal(0,3.8,(h,w))),0,255))
    mr=np.empty((h,w,3),np.uint8);mr[:,:,0]=255;mr[:,:,1]=rough;mr[:,:,2]=0
    return PBRMaterial(name='S25 matte glass pigment and micro-roughness',baseColorTexture=Image.fromarray(rgb),
        metallicRoughnessTexture=Image.fromarray(mr),baseColorFactor=[1.]*4,metallicFactor=0.,roughnessFactor=1.)


# Family generator builds the physical body, front, ports, flash and controls;
# skip its S24 optics, which are replaced by the S25-specific camera profiles.
family.PROFILE = SimpleNamespace(**{**vars(PROFILE), 'lenses': ()})
family.COLORS = COLORS
family.wallpaper = wallpaper


def build(color='navy', screen='off', *, dense=False):
    if color not in COLORS or screen not in ('off','on'):
        raise ValueError('invalid color or display state')
    s = family.build(color,screen,dense=dense)
    metal = COLORS[color][1]
    # Match the frame's final outline and angular lattice exactly. The lower
    # glass rim overlaps the cap internally by .005 mm; no exposed cap sliver.
    rear=base.loft(GW,GH,CORNER-.70,((Z-.145,0),(Z-.048,0),(Z-.030,.005),(Z-.014,.019),(Z,.038)))
    rear.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
    v=rear.vertices
    rear.visual=TextureVisuals(uv=np.clip(np.column_stack((.5+v[:,0]/(GW/1000),.5+v[:,2]/(GH/1000))),0,1),material=rear_material(color))
    s.geometry['Rear matte glass']=rear
    def mat(name,rgb,metallic,rough):
        linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
        return PBRMaterial(name='s25_'+name,baseColorFactor=[*linear,1],metallicFactor=metallic,roughnessFactor=rough)
    materials={
        'base gasket': mat('gasket',(43,46,52),0.,.48),
        'anodised sidewall': mat('camera_barrel',metal,.56,.36),
        'black crown': mat('black_crown',(42,43,47),.55,.30),
        'optical backing': mat('backing',(12,14,17),0.,.60),
        'optical stack': mat('stack',(24,27,33),.02,.46),
        'inner optical cone': mat('cone',(31,37,46),.08,.27),
        'convex pupil': mat('pupil',(44,56,78),.14,.115),
    }
    n = optics.angular_segments(dense)
    transform = [[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]]
    for i,((x,y),pupil) in enumerate(zip(PROFILE.lenses,(1.58,2.0,1.44)),1):
        for part,profile in optics.camera_profiles(pupil,dense=dense).items():
            m = base.revolved(profile,n)
            m.apply_translation((x,y,Z));m.apply_transform(transform)
            m.visual = TextureVisuals(material=materials[part])
            name = f'Lens {i} {part}'
            s.add_geometry(m,node_name=name,geom_name=name)
    return s


def glb_scene(s):
    out = family.glb_scene(s,profile=PROFILE)
    material=PBRMaterial(name='S25 procedural optical coating',baseColorTexture=coating_texture(),baseColorFactor=[1.]*4,metallicFactor=.14,roughnessFactor=.115)
    for name,m in out.geometry.items():
        if name=='Rear matte glass':
            v=m.vertices
            m.visual=TextureVisuals(uv=np.clip(np.column_stack((.5+v[:,0]/(GW/1000),.5+v[:,2]/(GH/1000))),0,1),material=m.visual.material)
        if name.startswith('Lens ') and name.endswith('convex pupil'):
            v=m.vertices[:,[0,2]]
            uv=np.clip((v-v.min(axis=0))/np.ptp(v,axis=0),0,1)
            m.visual=TextureVisuals(uv=uv,material=material)
    return out


def validate(s):
    family.validate(s,profile=PROFILE)
    assert sum(name.startswith('Lens ') for name in s.geometry)==21
    for i,(x,y) in enumerate(LENSES,1):
        rim=s.geometry[f'Lens {i} black crown'];bounds=rim.bounds
        assert np.allclose(rim.extents[[0,2]],LENS_DIAMETER/1000,atol=1e-8)
        assert np.allclose((bounds[0]+bounds[1])[[0,2]]/2,[x/1000,y/1000],atol=1e-8)
        assert np.isclose(bounds[0,1],-(Z+LENS_RISE)/1000,atol=1e-8)
        assert s.geometry[f'Lens {i} convex pupil'].bounds[0,1]>bounds[0,1]


def pocket_shapes():
    return family.pocket_shapes(PROFILE)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='navy');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s25.glb'));p.add_argument('--dense',action='store_true',help='Audit only: dense sampling of the same geometry');a=p.parse_args()
    s=build(a.color,a.screen,dense=a.dense);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
