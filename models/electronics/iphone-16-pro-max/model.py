"""R007B: iPhone 16 Pro Max external visual proxy, international SIM layout.
Measured Max profile; the R007A optical assembly and frame construction are reused.
Construction mm; authoring metres Z-up; GLB metres Y-up. No copied CAD or art.
"""
import argparse
import importlib.util
from pathlib import Path
import numpy as np
import trimesh

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r007a',ROOT.parent/'iphone-16-pro'/'model.py')
pro=importlib.util.module_from_spec(spec);spec.loader.exec_module(pro)
family=pro.family
W,H,D=77.58,163.03,8.25
DW,DH=72.86,158.31
GW,GH=75.58,161.03
COLORS=pro.COLORS
# Bottom coordinates from left of the front-facing drawing; rear X is reversed.
PORT_FROM_LEFT=(20.11,22.37,24.62,26.88,50.70,52.95,55.21,57.46,59.72,61.97)
PORTS=tuple(W/2-x for x in PORT_FROM_LEFT)
LENSES=tuple((x-W/2,H/2-y) for x,y in ((14.17,14.17),(14.17,33.41),(32.16,23.79)))
CONTROL_Y=H/2-111.62
CONTROL_WIDTH,CONTROL_LENGTH,CONTROL_DEPTH=pro.CONTROL_WIDTH,pro.CONTROL_LENGTH,pro.CONTROL_DEPTH
PLATEAU=D/2+2.05
RIM_PROTRUSION=pro.RIM_PROTRUSION
# Exact envelope and port/control locations; corner and antenna contours estimated.
# Camera, Action/power/volume, SIM, and USB-C dimensions are unchanged.
PROFILE=dict(pro.PROFILE,dimensions=(W,H,D),display=(DW,DH),glass=(GW,GH),
             corner=13.75,display_corner=11.39,island_width=20.76,ports=PORTS,
             control_y=CONTROL_Y,screws=(W/2-31.86,W/2-45.71),
             antennas=((1,0,62.3),(-1,0,62.3),(1,0,-62.3),(-1,0,-62.3),(0,1,-23.4),(0,-1,25.0)))


def build(color='desert',screen='off'):return family.build(color,screen,PROFILE)
def glb_scene(s):return family.glb_scene(s,(DW,DH),(H,D))
def validate(s):return family.validate(s,(W,H,D))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='desert');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone16promax.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
