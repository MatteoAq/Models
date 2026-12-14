"""R010C v2 candidate: Galaxy S25 Ultra exterior, fitted S Pen.
Construction mm; metres Z-up authoring; glTF Y-up, rear +Z.
Isolated audited R009C core, independent S25 Ultra profile and black camera rings.
"""
import argparse
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import trimesh
from shapely.geometry import Polygon
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r010c_v2_ultra',ROOT.parent/'galaxy-s24-ultra'/'model_v2.py')
ultra=importlib.util.module_from_spec(spec);spec.loader.exec_module(ultra)
base,family=ultra.base,ultra.family
W,H,D=77.6,162.8,8.2; Z=D/2
DW,DH=73.4,159.1
PEN_X=30.9; PEN_DEPTH=106.1; PEN_LENGTH=105.6
LENSES=tuple((14.5-W/2,H/2-y) for y in (14.,33.5,53.))
SMALL=(31.2-W/2,H/2-33.5); LASER=(31.2-W/2,H/2-14.)
FLASH=(31.2-W/2,H/2-23.75); MIC=(23.5-W/2,H/2-14.)
FRAME=((-3.96,.70),(-3.92,.40),(-3.83,.19),(-3.66,.065),(-3.42,0),(3.42,0),(3.66,.065),(3.83,.19),(3.92,.40),(3.96,.70))
PROFILE=SimpleNamespace(dimensions=(W,H,D),display=(DW,DH,3.8),glass=(W-1.4,H-1.4),corner=4.5,frame=FRAME,lenses=LENSES,flash=FLASH,selfie_y=H/2-5.,receiver_y=H/2-1.02,speaker_x=16.1,sim_x=-19.2,mic_x=-8.05,top_holes=(-13.4,-19.2),controls=(('Volume rocker',42.,20.5),('Side key',68.,11.)),antennas=((1,0,66),(-1,0,66),(1,0,-66),(-1,0,-66),(0,1,16.),(0,-1,-30.3),(0,-1,25.0)),pen_x=PEN_X,pen_depth=PEN_DEPTH,pen_length=PEN_LENGTH,small=SMALL,laser=LASER,mic=MIC)
COLORS={
 'titanium-silverblue':((151,167,191),(169,175,182),(148,184,222),(137,147,160),'sapphire-blue'),
 'titanium-black':((49,51,54),(133,135,137),(87,106,126),(48,50,53),'onyx-black'),
 'titanium-gray':((169,164,154),(170,164,153),(177,170,152),(123,118,109),'marble-gray'),
 'titanium-whitesilver':((229,231,231),(193,196,198),(199,213,225),(179,183,187),'marble-gray'),
 'titanium-jetblack':((31,33,36),(47,50,54),(68,86,115),(38,40,44),'onyx-black'),
 'titanium-jadegreen':((179,199,184),(155,169,157),(154,196,173),(130,145,133),'jade-green'),
 'titanium-pinkgold':((215,184,173),(190,165,155),(224,180,167),(160,130,121),'sandstone-orange'),
}
RIM_DIAMETER=16.2; RIM_RISE=2.15
ultra.PROFILE=PROFILE
ultra.COLORS=COLORS
family.PROFILE=PROFILE


def wallpaper(color):
    """Original flowing satin ribbons, distinct tint for each finish."""
    from PIL import Image
    y,x=np.mgrid[0:900,0:416];x=x/416-.5;y=y/900
    tint=np.array(COLORS[color][2],float);c=(.25+.35*(1-y))[:,:,None]*tint+[9,14,24]
    for center,phase,width in ((.22,.4,.27),(.51,2.1,.30),(.80,3.7,.32)):
        q=(y-center-.18*np.sin((x+.5)*np.pi*1.35+phase))/width
        r=np.clip(np.abs(q),0,1);a=np.clip((1-np.abs(q))*180,0,1)
        shade=.32+.46*np.sqrt(1-r*r)+.14*(1-q)*.5
        layer=shade[:,:,None]*tint+.18*np.exp(-((q+.91)/.075)**2)[:,:,None]*[220,224,235]+[10,14,23]
        c=c*(1-a[:,:,None])+layer*a[:,:,None]
    return Image.fromarray(np.uint8(np.clip(c,0,255)))


def build(color='titanium-silverblue',screen='off',*,dense=False):
    if color not in COLORS or screen not in ('off','on'):raise ValueError('invalid color or display state')
    s=ultra.build(color,'off',dense=dense)
    metal=COLORS[color][1]
    def mat(name,rgb,m,r):
        linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
        return PBRMaterial(name=name,baseColorFactor=[*linear,1],metallicFactor=m,roughnessFactor=r)
    side=mat('S25 Ultra titanium lens sidewall',metal,.70,.34)
    crown=mat('S25 Ultra black polished crown',(23,24,27),.53,.29)
    lip=mat('S25 Ultra inner lip',(33,35,38),.62,.24)
    dark=mat('S25 Ultra optical backing',(8,9,12),0,.56)
    wellmat=mat('S25 Ultra outer optical baffle',(13,13,13),.07,.32)
    innermat=mat('S25 Ultra inner optical baffle',(13,13,16),.12,.19)
    def replace(name,p,material,center,n):
        if name in s.geometry:s.delete_geometry(name)
        m=base.revolved(list(p),n);m.apply_translation((*center,Z))
        m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material);s.add_geometry(m,node_name=name,geom_name=name)
    def curve(p,eps=.0035):return p if dense else family.reduce_profile(p,eps)
    n=144 if dense else 84
    for i,center in enumerate(LENSES,1):
        p=f'Camera {i} '
        # Shared angular sampling and matching contact radii; no decorative floating lip.
        replace(p+'titanium barrel',[(6.63,-.03),(7.65,-.03),(7.97,.08),(8.10,.22),(8.10,1.56),(8.02,1.76),(6.75,1.76),(6.62,1.55)],side,center,n)
        replace(p+'polished lip',[(5.72,1.68),(8.02,1.70),(8.10,1.80),(7.99,1.97),(7.77,2.15),(6.30,2.15),(5.73,1.91)],crown,center,n)
        replace(p+'black surround',[(5.54,1.27),(5.73,1.27),(5.73,1.91),(5.64,1.89),(5.54,1.78)],lip,center,n)
        replace(p+'dark backing',[(0,1.12),(6.75,1.12),(6.75,1.27),(0,1.27)],dark,center,n)
        opening=3.28 if i!=3 else 3.68
        well=[]
        for r in np.linspace(5.54,opening,48):
            t=(r-opening)/(5.54-opening);u=min(1.,t/.85);well.append((r,1.63+.15*u*u*(3-2*u)))
        replace(p+'optical cone',[(opening,1.27),(5.54,1.27)]+curve(well,.0015),wellmat,center,n)
        if i==3:
            # Seat the periscope cover under a slightly overlapping, matte aperture.
            # The opening is smaller than the cover, and the rim shields its outer bevel.
            outer=family.rr(5.18,6.29,1.27);opening_rect=family.rr(4.40,5.50,.90)
            aperture=ultra.helper.extrude(Polygon(outer.exterior.coords,[opening_rect.exterior.coords]),1.62,1.86)
            aperture.apply_translation((*center,Z));aperture.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
            name=p+'rectangular aperture';s.delete_geometry(name)
            aperture.visual=TextureVisuals(material=mat('S25 Ultra periscope mask',(13,13,13),0,.72));s.add_geometry(aperture,node_name=name,geom_name=name)
        if i!=3:
            pupil=(1.72,2.18)[i-1]
            cone=[(r,1.63+.20*((opening-r)/(opening-pupil))**2) for r in np.linspace(opening,pupil,36)]
            replace(p+'inner optical cone',[(pupil,1.27),(opening,1.27)]+curve(cone,.001),innermat,center,n)
            dome=[(r,1.83+.155*(1-(r/pupil)**2)) for r in np.linspace(pupil,0,48)]
            replace(p+'convex pupil',[(0,1.27),(pupil,1.27)]+curve(dome,.001),mat('S25 Ultra pupil',(20,32,49),.22,.095),center,n)
    # Smaller camera and laser AF share their own matched rim/crown lattice.
    n=112 if dense else 64
    for name,center,rise in [('Camera 4',SMALL,.94),('Laser AF',LASER,.49)]:
        replace(name+' metal rim',[(3.16,-.02),(4.15,-.02),(4.28,.09),(4.28,rise-.10),(4.12,rise),(3.35,rise),(3.16,rise-.13)],side,center,n)
        replace(name+' black crown',[(3.35,rise-.09),(4.23,rise-.09),(4.28,rise-.04),(4.15,rise+.035),(3.53,rise+.035),(3.35,rise)],crown,center,n)
        replace(name+' dark backing',[(0,0),(3.35,0),(3.35,rise-.16),(0,rise-.16)],dark,center,n)
        if name=='Camera 4':
            well=[(r,.65+.29*((r-1.41)/(3.35-1.41))**2) for r in np.linspace(3.35,1.41,40)]
            replace(name+' optical cone',[(1.41,.10),(3.35,.10)]+curve(well,.0015),wellmat,center,n)
            dome=[(r,.65+.205*(1-(r/1.41)**2)) for r in np.linspace(1.41,0,40)]
            replace(name+' convex pupil',[(0,.1),(1.41,.1)]+curve(dome,.001),mat('S25 Ultra pupil',(20,32,49),.22,.095),center,n)
        else:
            replace(name+' optical window',[(0,.12),(3.35,.12),(3.35,.45),(0,.45)],mat('S25 Ultra AF window',(20,20,22),.05,.34),center,n)
            for k,dx in enumerate((-.96,.96),1):
                replace(name+' sensor '+str(k),[(0,.43),(.57,.43),(.57,.475),(.51,.49),(0,.49)],mat('S25 Ultra AF sensor',(13,13,13),.06,.27),(center[0]+dx,center[1]),64 if dense else 32)
    if screen=='on':
        im=wallpaper(color);m=s.geometry['OLED active area'];v=m.vertices
        m.visual=TextureVisuals(uv=np.clip(np.column_stack((.5-v[:,0]/(DW/1000),.5+v[:,2]/(DH/1000))),0,1),material=PBRMaterial(name='Original illuminated display',baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.6]*3,baseColorFactor=[1.]*4,metallicFactor=0,roughnessFactor=.22))
    return s


def pocket_shapes():return ultra.pocket_shapes(PROFILE)
def glb_scene(s):return ultra.glb_scene(s,profile=PROFILE)
def validate(s):return ultra.validate(s,profile=PROFILE)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='titanium-silverblue');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--dense',action='store_true');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s25-ultra-v2.glb'));a=p.parse_args()
    s=build(a.color,a.screen,dense=a.dense);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True));print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
