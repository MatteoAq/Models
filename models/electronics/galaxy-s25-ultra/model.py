"""R010C: Galaxy S25 Ultra external visual proxy with fitted S Pen.
Millimetres in construction, metres Z-up authoring, glTF Y-up.
Manufacturer envelope; local dimensions estimated from public photography.
"""
import argparse
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r009_ultra',ROOT.parent/'galaxy-s24-ultra'/'model.py')
ultra=importlib.util.module_from_spec(spec);spec.loader.exec_module(ultra)
base,family=ultra.base,ultra.family
W,H,D=77.6,162.8,8.2; Z=D/2
DW,DH=73.4,159.1
PEN_X=30.9; PEN_DEPTH=106.1; PEN_LENGTH=105.6
LENSES=tuple((14.5-W/2,H/2-y) for y in (14.,33.5,53.))
SMALL=(31.2-W/2,H/2-33.5); LASER=(31.2-W/2,H/2-14.)
FLASH=(31.2-W/2,H/2-23.75); MIC=(23.5-W/2,H/2-14.)
# Flatter rails and softer plan-view corners than S24 Ultra.
FRAME=((-3.96,.70),(-3.92,.40),(-3.83,.19),(-3.66,.065),(-3.42,0),(3.42,0),(3.66,.065),(3.83,.19),(3.92,.40),(3.96,.70))
PROFILE=SimpleNamespace(dimensions=(W,H,D),display=(DW,DH,3.8),glass=(W-1.4,H-1.4),corner=4.5,frame=FRAME,lenses=LENSES,flash=FLASH,selfie_y=H/2-5.,receiver_y=H/2-1.02,speaker_x=16.1,sim_x=-19.2,mic_x=-8.05,top_holes=(-13.4,-19.2),controls=(('Volume rocker',42.,20.5),('Side key',68.,11.)),antennas=((1,0,66),(-1,0,66),(1,0,-66),(-1,0,-66),(0,1,16.),(0,-1,-30.3),(0,-1,25.0)),pen_x=PEN_X,pen_depth=PEN_DEPTH,pen_length=PEN_LENGTH,small=SMALL,laser=LASER,mic=MIC)
# sRGB approximations: matte glass, titanium, accent, stylus and shared wallpaper preset.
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


def build(color='titanium-silverblue',screen='off'):
    if color not in COLORS or screen not in ('off','on'):raise ValueError('invalid color or display state')
    s=ultra.build(color,'off',profile=PROFILE,colors=COLORS)
    metal=COLORS[color][1]
    def mat(name,rgb,m,r):
        linear=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
        return PBRMaterial(name=name,baseColorFactor=[*linear,1],metallicFactor=m,roughnessFactor=r)
    side=mat('S25 Ultra titanium lens sidewall',metal,.86,.27)
    crown=mat('S25 Ultra black polished crown',(35,36,39),.86,.19)
    def replace(name,p,material,center):
        s.delete_geometry(name);m=base.revolved(list(p),112);m.apply_translation((*center,Z))
        m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material);s.add_geometry(m,node_name=name,geom_name=name)
    # Separate dark annular chamfers on top of titanium sidewalls, not painted old rims.
    for i,center in enumerate(LENSES,1):
        p=f'Camera {i} '
        replace(p+'titanium barrel',[(6.63,-.03),(7.65,-.03),(7.97,.08),(8.10,.22),(8.10,1.56),(8.02,1.76),(6.75,1.76),(6.62,1.55)],side,center)
        replace(p+'polished lip',[(5.72,1.68),(8.02,1.70),(8.10,1.80),(7.99,1.97),(7.77,2.15),(6.30,2.15),(5.73,1.91)],crown,center)
        # Narrow the visible optical surround beneath the wider bevel, with clean transitions.
        replace(p+'black surround',[(5.54,1.30),(6.20,1.30),(6.20,1.72),(5.84,1.88),(5.56,1.80)],mat('Dark optical lip',(9,12,16),.32,.19),center)
        opening=3.28 if i!=3 else 3.68
        replace(p+'optical cone',[(opening-.015,1.27),(5.60,1.27),(5.60,1.78),(5.24,1.85),(4.78,1.81),(4.16,1.74),(opening-.015,1.63)],mat('Outer optical baffle',(8,12,20),.34,.16),center)
        if i!=3:
            pupil=(1.72,2.18)[i-1]
            replace(p+'inner optical cone',[(pupil-.035,1.24),(3.30,1.24),(3.30,1.65),(3.04,1.69),(2.80,1.76),(2.60,1.80),(pupil-.035,1.70)],mat('Inner optical baffle',(15,22,32),.58,.13),center)
    # Small camera and laser AF have the same contrasting dark top finish.
    for name,center,rise in [('Camera 4',SMALL,.94),('Laser AF',LASER,.49)]:
        replace(name+' metal rim',[(3.16,-.02),(4.15,-.02),(4.28,.09),(4.28,rise-.10),(4.12,rise),(3.35,rise),(3.16,rise-.13)],side,center)
        # Add separate thin black chamfer, seated into rim with no exterior gap.
        n=name+' black crown';m=base.revolved([(3.25,rise-.09),(4.23,rise-.09),(4.28,rise-.04),(4.15,rise+.035),(3.53,rise+.035),(3.25,rise-.02)],112)
        m.apply_translation((*center,Z));m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=crown);s.add_geometry(m,node_name=n,geom_name=n)
    if screen=='on':
        im=wallpaper(color);m=s.geometry['OLED active area'];v=m.vertices
        m.visual=TextureVisuals(uv=np.clip(np.column_stack((.5-v[:,0]/(DW/1000),.5+v[:,2]/(DH/1000))),0,1),material=PBRMaterial(name='Original illuminated display',baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.6]*3,baseColorFactor=[1.]*4,metallicFactor=0,roughnessFactor=.22))
    return s


def pocket_shapes():return ultra.pocket_shapes(PROFILE)
def glb_scene(s):return ultra.glb_scene(s,profile=PROFILE)
def validate(s):return ultra.validate(s,profile=PROFILE)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='titanium-silverblue');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s25-ultra.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True));print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
