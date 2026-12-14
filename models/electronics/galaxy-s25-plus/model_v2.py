"""R010B v2: Galaxy S25+ exterior, international Sub6.
Independent dimensional profile; reuse audited R010A v2 assemblies without scaling.
Construction mm, scene metres Z-up, exported glTF Y-up, rear +Z.
"""
import argparse
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import trimesh

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r010b_v2_s25',ROOT.parent/'galaxy-s25'/'model_v2.py')
s25=importlib.util.module_from_spec(spec);spec.loader.exec_module(s25)
COLORS=s25.COLORS
W,H,D=75.8,158.4,7.3
DW,DH=70.9,153.55
GW,GH=W-1.4,H-1.4
CORNER=9.2
FRAME=tuple((round(z+(.05 if z>0 else -.05),3),i) for z,i in s25.FRAME)
LENSES=tuple((13.0-W/2,H/2-y) for y in (13.0,30.1,47.2))
FLASH=(27.9-W/2,H/2-21.6)
LENS_DIAMETER,LENS_RISE=14.4,1.85
PROFILE=SimpleNamespace(dimensions=(W,H,D),display=(DW,DH,7.05),glass=(GW,GH),
    corner=CORNER,frame=FRAME,lenses=LENSES,flash=FLASH,selfie_y=H/2-5.3,
    receiver_y=H/2-1.10,speaker_x=-18.4,sim_x=18.6,mic_x=8.05,top_holes=(-13.4,-17.8),
    controls=(('Volume rocker',38.5,20.),('Side key',63.5,11.)),
    antennas=((1,0,66.5),(-1,0,66.5),(1,0,-65.5),(-1,0,-65.5),(0,1,10.5),(0,-1,-27.6),(0,-1,27.9)))
# Both modules are private instances; no shared source changes or global imports.
s25.PROFILE=PROFILE
s25.family.PROFILE=PROFILE

def build(color='navy',screen='off',*,dense=False):return s25.build(color,screen,dense=dense)
def glb_scene(s):return s25.glb_scene(s)
def validate(s):return s25.validate(s)
def pocket_shapes():return s25.family.pocket_shapes(PROFILE)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='navy');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--dense',action='store_true');p.add_argument('--out',type=Path,default=Path('exports/galaxy-s25-plus-v2.glb'));a=p.parse_args()
    s=build(a.color,a.screen,dense=a.dense);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(len(s.geometry),'parts;',sum(len(m.faces) for m in s.geometry.values()),'triangles;',a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
