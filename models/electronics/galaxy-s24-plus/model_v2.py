"""R009B v2: Galaxy S24+ exterior proxy, international Sub6 variant.
Manufacturer envelope; local proportions interpreted from independent photographs.
Reuse the S24 family builder without scaling the optical or connector assemblies.
"""
import argparse
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import trimesh
import numpy as np
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('s24_plus_v2_family',ROOT.parent/'galaxy-s24'/'model_v2.py')
family=importlib.util.module_from_spec(spec);spec.loader.exec_module(family)
COLORS=family.COLORS
W,H,D=75.9,158.5,7.7
# Samsung 169.1 mm rectangular diagonal, 3120:1440; approximate active contour.
DW,DH=70.9,153.55
GW,GH=W-1.4,H-1.4
CORNER=9.6
# Preserve bevel widths, expand the flat side by the extra 0.1 mm thickness.
FRAME=tuple((round(z+(.05 if z>0 else -.05),3),i) for z,i in family.FRAME)
LENSES=tuple((13.5-W/2,H/2-y) for y in (13.5,30.9,48.3))
FLASH=(28.0-W/2,H/2-22.2)
SELFIE_Y=H/2-5.3
RECEIVER_Y=H/2-1.10
SPEAKER_X=-20.8;SIM_X=19.2;MIC_X=9.0;TOP_HOLES=(-13.4,-17.8)
PROFILE=SimpleNamespace(dimensions=(W,H,D),display=(DW,DH,7.25),glass=(GW,GH),
    corner=CORNER,frame=FRAME,lenses=LENSES,flash=FLASH,selfie_y=SELFIE_Y,
    receiver_y=RECEIVER_Y,speaker_x=SPEAKER_X,sim_x=SIM_X,mic_x=MIC_X,top_holes=TOP_HOLES,
    controls=(('Volume rocker',39.,20.),('Side key',64.,11.)),
    antennas=((1,0,66.5),(-1,0,66.5),(1,0,-65.5),(-1,0,-65.5),(0,1,10.5),(0,-1,-27.7),(0,-1,27.9)))

# Isolated module instance; the accepted S24 generator reads its own PROFILE.
# This does not mutate any other imported model or historical generator.
family.PROFILE=PROFILE
Z=D/2
LENS_DIAMETER,LENS_RISE=family.LENS_DIAMETER,family.LENS_RISE
def build(color='cobalt-violet',screen='off',*,dense=False):return family.build(color,screen,dense=dense)
def glb_scene(s):return family.glb_scene(s,profile=PROFILE)
def validate(s):return family.validate(s,profile=PROFILE)
def pocket_shapes():return family.pocket_shapes(PROFILE)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='cobalt-violet');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s24-plus.glb'));p.add_argument('--dense',action='store_true',help='Audit only: dense sampling');a=p.parse_args()
    s=build(a.color,a.screen,dense=a.dense);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
