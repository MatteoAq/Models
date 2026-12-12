"""R010A: Galaxy S25 exterior visual proxy, international Sub6 variant.
Construction mm; metres Z-up authoring; glTF Y-up, rear +Z.
Nominal manufacturer envelope, local dimensions estimated from product photos.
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

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('s24_family',ROOT.parent/'galaxy-s24'/'model.py')
family=importlib.util.module_from_spec(spec);spec.loader.exec_module(family)
base=family.base
W,H,D=70.5,146.9,7.2
DW,DH=66.0,143.0
GW,GH=W-1.4,H-1.4
CORNER=8.6
FRAME=tuple((round(z+(-.20 if z>0 else .20),3),i) for z,i in family.FRAME)
LENSES=tuple((12.6-W/2,H/2-y) for y in (12.6,28.7,44.8))
FLASH=(26.7-W/2,H/2-20.7)
LENS_DIAMETER=14.4
LENS_RISE=1.85
PROFILE=SimpleNamespace(dimensions=(W,H,D),display=(DW,DH,6.45),glass=(GW,GH),
    corner=CORNER,frame=FRAME,lenses=LENSES,flash=FLASH,selfie_y=H/2-5.0,
    receiver_y=H/2-1.10,speaker_x=-18.7,sim_x=17.3,mic_x=8.05,top_holes=(-11.4,-15.8),
    controls=(('Volume rocker',36.,20.),('Side key',61.,11.)),
    antennas=((1,0,61),(-1,0,61),(1,0,-60),(-1,0,-60),(0,1,9.5),(0,-1,-26),(0,-1,26)))
# Approximate sRGB matte glass, anodised aluminium and original wallpaper tint.
COLORS={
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
    """Subtle neutral-indigo radial coating; lighting supplied by the renderer."""
    from PIL import Image
    y,x=np.mgrid[-1:1:128j,-1:1:128j];r=np.clip(np.hypot(x,y),0,1)
    a=np.exp(-((r-.62)/.25)**2);b=np.exp(-((r-.94)/.07)**2)
    c=np.array([25.,36.,59.])+a[:,:,None]*[14,21,30]+b[:,:,None]*[4,9,10]
    return Image.fromarray(np.uint8(np.clip(c,0,255)))


def build(color='navy',screen='off',*,profile=PROFILE):
    if color not in COLORS or screen not in ('off','on'):raise ValueError('invalid color or display state')
    W,H,D=profile.dimensions;Z=D/2;DW,DH=profile.display[:2]
    back,metal,_=COLORS[color]
    # Use common Samsung front, frame and port primitives. Replace every camera and finish.
    s=family.build('marble-gray','off',profile=profile);mats={}
    def mat(rgb,metallic=0.,rough=.35):
        key=(rgb,metallic,rough)
        if key not in mats:
            linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
            mats[key]=PBRMaterial(name='s25_'+str(len(mats)),baseColorFactor=[*linear,1],metallicFactor=metallic,roughnessFactor=rough)
        return mats[key]
    def ring(name,p,material,loc,n=112):
        m=base.revolved(list(p),n);m.apply_translation(loc)
        m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material);s.add_geometry(m,node_name=name,geom_name=name)
    for name in list(s.geometry):
        if name.startswith(('Lens ','Flash ')):s.delete_geometry(name)
    for name,m in s.geometry.items():
        if name=='Aluminium enclosure':m.visual=TextureVisuals(material=mat(metal,.78,.29))
        elif name=='Rear matte glass':m.visual=TextureVisuals(material=mat(back,0,.39))
        elif name.startswith('Antenna separator'):m.visual=TextureVisuals(material=mat(tuple(round(v*.78) for v in metal),0,.46))
        elif name in ('Side key','Volume rocker','SIM tray'):m.visual=TextureVisuals(material=mat(metal,.78,.30))
    if screen=='on':
        im=wallpaper(color);m=s.geometry['OLED active area'];v=m.vertices
        m.visual=TextureVisuals(uv=np.clip(np.column_stack((.5-v[:,0]/(DW/1000),.5+v[:,2]/(DH/1000))),0,1),material=PBRMaterial(name='Original illuminated display',baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.6]*3,baseColorFactor=[1.]*4,metallicFactor=0,roughnessFactor=.22))
    # Distinct S25 camera design: coloured thin cylindrical side, broad black annulus.
    black=mat((17,18,21),.55,.27);dark=mat((4,5,7),0,.52)
    for i,((x,y),pupil) in enumerate(zip(profile.lenses,(1.58,2.0,1.44)),1):
        loc=(x,y,Z);p=f'Lens {i} '
        ring(p+'anodised sidewall',[(5.95,-.03),(6.92,-.03),(7.13,.08),(7.20,.20),(7.20,1.30),(7.12,1.43),(6.0,1.43),(5.95,1.10)],mat(metal,.81,.26),loc)
        ring(p+'black crown',[(5.42,1.38),(7.15,1.38),(7.20,1.47),(7.10,1.60),(6.84,1.79),(6.58,1.85),(5.83,1.85),(5.48,1.70)],black,loc)
        ring(p+'polished inner lip',[(5.22,1.40),(5.49,1.40),(5.85,1.84),(5.64,1.83),(5.38,1.62)],mat((33,35,39),.72,.19),loc)
        ring(p+'dark backing',[(0,.82),(5.48,.82),(5.48,1.02),(0,1.02)],dark,loc)
        ring(p+'outer optical cone',[(3.26,1.01),(5.40,1.01),(5.40,1.61),(5.05,1.68),(4.55,1.64),(3.85,1.57),(3.26,1.45)],mat((9,13,19),.38,.17),loc)
        ring(p+'inner optical cone',[(pupil-.045,1.02),(3.29,1.02),(3.29,1.46),(3.04,1.50),(2.77,1.54),(pupil-.045,1.49)],mat((16,24,36),.56,.14),loc)
        ring(p+'convex pupil',[(0,1.03),(pupil,1.03)]+[(pupil*math.cos(a),1.48+.34*math.sin(a)) for a in np.linspace(0,math.pi/2,24)],mat((22,32,49),.57,.105),loc)
    loc=(*profile.flash,Z)
    ring('Flash bezel',[(1.60,-.01),(1.98,-.01),(1.98,.04),(1.90,.075),(1.60,.075)],mat(tuple(round(.65*b+.35*m) for b,m in zip(back,metal)),.30,.27),loc)
    ring('Flash diffuser',[(0,0),(1.67,0),(1.67,.065),(1.55,.09),(0,.09)],mat((234,229,206),0,.32),loc)
    ring('Flash inner emitter',[(0,0),(.77,0),(.74,.008),(0,.008)],mat((226,209,148),0,.40),(*profile.flash,Z+.09),48)
    return s


def glb_scene(s,*,profile=PROFILE):
    out=family.glb_scene(s,profile=profile)
    material=PBRMaterial(name='Procedural optical coating',baseColorTexture=coating_texture(),baseColorFactor=[1.]*4,metallicFactor=.43,roughnessFactor=.09)
    for name,m in out.geometry.items():
        if name.startswith('Lens ') and name.endswith('convex pupil'):
            v=m.vertices[:,[0,2]];uv=np.clip((v-v.min(axis=0))/np.ptp(v,axis=0),0,1)
            m.visual=TextureVisuals(uv=uv,material=material)
    return out


def validate(s,*,profile=PROFILE):return family.validate(s,profile=profile)
def pocket_shapes():return family.pocket_shapes(PROFILE)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='navy');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s25.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
