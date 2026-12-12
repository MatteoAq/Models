"""R010B: Galaxy S25+ exterior visual proxy, international Sub6 variant.
Nominal manufacturer envelope; local dimensions estimated from photographs.
Reuse S25 geometry without scaling lenses, controls or connectors.
"""
import argparse
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import trimesh
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('s25_family',ROOT.parent/'galaxy-s25'/'model.py')
family=importlib.util.module_from_spec(spec);spec.loader.exec_module(family)
COLORS=family.COLORS
W,H,D=75.8,158.4,7.3
# 169.1 mm rectangular diagonal, 3120:1440; approximate rounded active contour.
DW,DH=70.9,153.55
GW,GH=W-1.4,H-1.4
CORNER=9.2
FRAME=tuple((round(z+(.05 if z>0 else -.05),3),i) for z,i in family.FRAME)
LENSES=tuple((13.0-W/2,H/2-y) for y in (13.0,30.1,47.2))
FLASH=(27.9-W/2,H/2-21.6)
LENS_DIAMETER,LENS_RISE=family.LENS_DIAMETER,family.LENS_RISE
PROFILE=SimpleNamespace(dimensions=(W,H,D),display=(DW,DH,7.05),glass=(GW,GH),
    corner=CORNER,frame=FRAME,lenses=LENSES,flash=FLASH,selfie_y=H/2-5.3,
    receiver_y=H/2-1.10,speaker_x=-18.4,sim_x=18.6,mic_x=8.05,top_holes=(-13.4,-17.8),
    controls=(('Volume rocker',38.5,20.),('Side key',63.5,11.)),
    antennas=((1,0,66.5),(-1,0,66.5),(1,0,-65.5),(-1,0,-65.5),(0,1,10.5),(0,-1,-27.6),(0,-1,27.9)))

def build(color='navy',screen='off'):return family.build(color,screen,profile=PROFILE)
def glb_scene(s):return family.glb_scene(s,profile=PROFILE)
def validate(s):return family.validate(s,profile=PROFILE)
def pocket_shapes():return family.family.pocket_shapes(PROFILE)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='navy');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s25-plus.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
