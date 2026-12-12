"""R006B: iPhone 16 Plus external visual proxy. International SIM layout.
Measured Plus profile, shared unchanged camera assembly and geometric primitives.
Construction mm; authoring metres Z-up; exported GLB metres Y-up.
"""
import argparse
import importlib.util
from pathlib import Path
import numpy as np
import trimesh

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r006_family',ROOT.parent/'iphone-16'/'model.py')
family=importlib.util.module_from_spec(spec);spec.loader.exec_module(family)
W,H,D=77.76,160.89,7.81
DW,DH=71.21,154.34
GW,GH=75.76,158.89
COLORS=family.COLORS
# Apple drawing dated 2024-09-19, sheet 1. Bottom viewed front-left to right.
# Intermediate port positions inferred by equal spacing between measured endpoints.
PORTS=tuple(W/2-x for x in (*np.linspace(20.16,26.92,4),*np.linspace(50.83,62.11,6)))
LENSES=tuple((13.62-W/2,H/2-y) for y in (13.62,31.34))
CONTROL_Y=H/2-109.48
CONTROL_WIDTH,CONTROL_LENGTH,CONTROL_DEPTH=family.CONTROL_WIDTH,family.CONTROL_LENGTH,family.CONTROL_DEPTH
PLATEAU=D/2+1.85
PROFILE=dict(dimensions=(W,H,D),display=(DW,DH),glass=(GW,GH),corner=14.5,
             display_corner=11.23,island_width=20.76,ports=PORTS,control_y=CONTROL_Y,
             screws=(W/2-31.95,W/2-45.80),
             antennas=((1,0,61.5),(-1,0,61.5),(1,0,-61.5),(-1,0,-61.5),(0,1,-23.5),(0,-1,23.5)))

def build(color='ultramarine',screen='off'):return family.build(color,screen,PROFILE)
def glb_scene(s):return family.glb_scene(s,(DW,DH))
def validate(s):return family.validate(s,(W,H,D))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='ultramarine');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone16plus.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
