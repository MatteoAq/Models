"""R010A v2 candidate: Galaxy S25 exterior, international Sub6.
Construction mm; authoring metres/Z-up; glTF Y-up, rear +Z.
Isolated S24 v2 core, S25 profile, original palette and distinct camera crowns.
"""
import argparse
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import trimesh

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r010a_v2_family',ROOT.parent/'galaxy-s24'/'model_v2.py')
family=importlib.util.module_from_spec(spec);spec.loader.exec_module(family)
spec=importlib.util.spec_from_file_location('r010a_v2_optics',ROOT/'optics_v2_assembly.py')
optics=importlib.util.module_from_spec(spec);spec.loader.exec_module(optics)
W,H,D=70.5,146.9,7.2
DW,DH=66.0,143.0
GW,GH=W-1.4,H-1.4
CORNER=8.6
FRAME=tuple((round(z+(-.20 if z>0 else .20),3),i) for z,i in family.FRAME)
LENSES=tuple((12.6-W/2,H/2-y) for y in (12.6,28.7,44.8))
FLASH=(26.7-W/2,H/2-20.7)
PROFILE=SimpleNamespace(dimensions=(W,H,D),display=(DW,DH,6.45),glass=(GW,GH),
    corner=CORNER,frame=FRAME,lenses=LENSES,flash=FLASH,selfie_y=H/2-5.0,
    receiver_y=H/2-1.10,speaker_x=-18.7,sim_x=17.3,mic_x=8.05,top_holes=(-11.4,-15.8),
    controls=(('Volume rocker',36.,20.),('Side key',61.,11.)),
    antennas=((1,0,61),(-1,0,61),(1,0,-60),(-1,0,-60),(0,1,9.5),(0,-1,-26),(0,-1,26)))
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


# This module instance is private; previously imported S24 modules are unchanged.
family.PROFILE=PROFILE
family.COLORS=COLORS
family.wallpaper=wallpaper


def build(color='navy',screen='off',*,dense=False):
    s=family.build(color,screen,dense=dense)
    for name in list(s.geometry):
        if name.startswith('Lens '):s.delete_geometry(name)
    return optics.add_optics(s,PROFILE,COLORS[color][1],dense=dense)


def glb_scene(s):return family.glb_scene(s,profile=PROFILE)
def validate(s):return family.validate(s,profile=PROFILE)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='navy');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--dense',action='store_true');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s25-v2.glb'));a=p.parse_args()
    s=build(a.color,a.screen,dense=a.dense);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
