"""R008C: iPhone 17 Pro Max, measured international exterior visual proxy.
Shared integral unibody builder; no copied CAD, logos or photographs.
Construction mm; authoring metres Z-up; GLB metres Y-up.
"""
import argparse
import importlib.util
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Point
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r008b',ROOT.parent/'iphone-17-pro'/'model.py')
pro=importlib.util.module_from_spec(spec);spec.loader.exec_module(pro)
W,H,D=77.98,163.43,8.75
DW,DH=72.86,158.31
GW,GH=75.58,161.03
Z=D/2
COLORS=pro.COLORS
LENSES=pro.LENSES
PLATEAU_HEIGHT,RIM_PROTRUSION,POCKET_DEPTH=pro.PLATEAU_HEIGHT,pro.RIM_PROTRUSION,pro.POCKET_DEPTH
# Apple 2025-09-09 drawing, sheet 1. Bottom front-view coordinates reversed in rear X.
PORT_FROM_LEFT=(15.41,17.65,19.90,22.16,24.42,26.67,50.91,53.16,55.42,57.67,59.92,62.17)
PORTS=tuple(W/2-x for x in PORT_FROM_LEFT)
CONTROL_Y=H/2-111.82
SENSOR_X=64.16
# Plate and insert perimeter are photographic estimates, not dimensioned by Apple.
PLATEAU=(75.03,46.8,13.2,0,H/2-24.95)
INSERT=(70.23,H-53.1,11.4,0,(3.8-49.3)/2)
PROFILE=dict(dimensions=(W,H,D),display=(DW,DH),glass=(GW,GH),corner=13.85,display_corner=11.39,
             ports=PORTS,port_radius=.765,grille_radius=.695,plateau=PLATEAU,insert=INSERT,
             sensor_x=SENSOR_X,mic_diameter=1.15,control_y=CONTROL_Y,island_from_top=7.91,
             sim_from_top=127.60,screws=(W/2-32.07,W/2-45.91),
             antennas=((1,0,H/2-16.2),(-1,0,H/2-16.2),(1,0,-H/2+16.2),(-1,0,-H/2+16.2)),rf_width=45.73)
ring_outline=pro.ring_outline

def build(color='orange',screen='off'):return pro.build(color,screen,PROFILE)
def glb_scene(s):return pro.glb_scene(s,(DW,DH))
def validate(s):return pro.validate(s,(W,H,D))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='orange');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone17promax.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
