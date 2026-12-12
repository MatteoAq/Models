"""R004: iPhone 15 Plus exterior visual proxy, international SIM-tray layout.
Builds on R001 and the validated aperture/grille helpers of R002/R003.
Construction mm; authoring metres Z-up; GLB metres Y-up. No copied CAD/art.
"""
import argparse
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.affinity import translate
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r002_helpers',ROOT.parent/'iphone-13'/'model.py')
helper=importlib.util.module_from_spec(spec);spec.loader.exec_module(helper)
base=helper.base
W,H,D=77.76,160.89,7.8
DW,DH=71.21,154.34
GW,GH=75.76,158.89
COLORS=base.COLORS
# Public drawing dated 2023-10-10. Outer contour radii and small details approximated.
FRAME=((-3.82,.95),(-3.74,.57),(-3.52,.23),(-3.08,.04),(-2.6,0),(2.6,0),(3.08,.04),(3.52,.23),(3.74,.57),(3.82,.95))
CORNER=14.5
ISLAND_Y=H/2-8.19
RECEIVER_Y=H/2-1.43
# Rear-view X; front-left has 4 ports, front-right has 6. Pitch and screw placement
# estimated from drawing/photo; retain physical USB-C dimensions rather than scaling.
PORTS=tuple(-(10.95+2.5*i) for i in range(6))+tuple(10.95+2.5*i for i in range(4))
LENSES=tuple((x-W/2,H/2-y) for x,y in ((12.73,12.73),(25.64,25.64)))
CX,CY=(1.22+37.15)/2-W/2,H/2-(1.22+37.15)/2
PROFILE=dict(dimensions=(W,H,D),display=(DW,DH,11.23),glass=(GW,GH,13.50),corner=CORNER,
             ports=PORTS,screws=(-7.4,7.4),island_width=20.76,island_y=ISLAND_Y,
             front_camera_y=ISLAND_Y,receiver_y=RECEIVER_Y,camera_center=(CX,CY),
             camera_plateau=(35.93,12.0),lens_centers=LENSES,
             flash=(27.32-W/2,H/2-11.06),microphone=(11.47-W/2,H/2-26.90),
             controls=(('Power',-1,H/2-52.49,17.70,2.66),('Volume up',1,H/2-45.39,11.2,2.66),('Volume down',1,H/2-59.59,11.2,2.66)),
             mute_y=H/2-31.94,mute_indicator_y=H/2-31.94+1.88,mute_lever_y=H/2-31.94-.72)


def build(color='blue',screen='off'):
    s=base.build(color,screen,profile=PROFILE)
    back,metal=COLORS[color]
    def mat(rgb,metallic=0.,rough=.35):
        lin=[((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
        return PBRMaterial(name='plus_'+str(rgb)+'_'+str(metallic)+'_'+str(rough),baseColorFactor=[*lin,1],metallicFactor=metallic,roughnessFactor=rough)
    def put(name,m,material,loc=(0,0,0),rot=None):
        if rot is not None:m.apply_transform(trimesh.transformations.rotation_matrix(*rot))
        m.apply_translation(loc);m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material)
        if name in s.geometry:s.geometry[name]=m
        else:s.add_geometry(m,node_name=name,geom_name=name)
    def plate(name,w,h,r,z0,z1,b,material,loc=(0,0,0),rot=None):
        b=min(b,(z1-z0)*.49,r*.7)
        put(name,base.loft(w,h,r,[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]),material,loc,rot)
    def ring(name,p,material,loc,rot=None,n=96):put(name,base.revolved(list(p),n),material,loc,rot)
    # The front surface is partitioned into three non-overlapping regions.
    # Sensor mask is a real hole in the active display, flush with the cover.
    outer=Polygon(base.outline(DW,DH,11.23));island=translate(Polygon(base.outline(20.76,6.07,3.025)),yoff=ISLAND_Y)
    slit=translate(Polygon(base.outline(14.20,.36,.175)),yoff=RECEIVER_Y)
    glass=s.geometry['Front black glass'].visual.material
    active=s.geometry['OLED inactive surface'].visual.material if screen=='on' else glass
    put('Front black glass',helper.apertured_glass(GW,GH,13.50,-3.9,-3.77,[outer,slit]),glass)
    put('OLED inactive surface',helper.extrude(outer.difference(island),-3.9,-3.77),active)
    if screen=='on':
        m=s.geometry['OLED inactive surface'];v=m.vertices
        m.visual=TextureVisuals(uv=np.clip(np.column_stack((.5-v[:,0]/(DW/1000),.5+v[:,2]/(DH/1000))),0,1),material=active)
    put('Dynamic Island sensor mask',helper.extrude(island,-3.9,-3.77),glass if screen=='off' else mat((2,3,5),0,.19))
    front=(math.pi,[1,0,0])
    ring('Front camera optical glass',[(0,0),(1.05,0),(1.05,.006),(0,.006)],mat((12,19,29),.20,.13),(7.1,ISLAND_Y,-3.9),front)
    ring('Front camera pupil',[(0,0),(.46,0),(.44,.008),(0,.009)],mat((26,42,66),.25,.085),(7.1,ISLAND_Y,-3.906),front)
    plate('Receiver slit',14.18,.34,.165,-3.855,-3.835,.007,mat((2,4,6),0,.62),(0,RECEIVER_Y,0))
    for i in range(25):
        ring('Receiver mesh '+str(i),[(0,0),(.073,0),(.073,.007),(0,.007)],mat((44,49,54),0,.7),(-6+i*.5,RECEIVER_Y,-3.86),front,12)
    # Plateau rises 1.85 mm; contour slopes inward to the lens support surface.
    put('Camera glass plateau',base.loft(35.93,35.93,12.,[(3.88,.08),(3.92,0),(4.08,.32),(4.44,.95),(4.91,1.67),(5.38,2.29),(5.65,2.61),(5.75,2.68)]),mat(back,0,.32),(CX,CY,0))
    # 15.07 mm outer rim; 3.48 mm maximum rear projection over glass.
    for i,(x,y) in enumerate(LENSES,1):
        prefix=f'Lens {i} '
        ring(prefix+'aluminium rim',[(6.63,0),(7.16,0),(7.46,.18),(7.535,.38),(7.535,1.33),(7.38,1.51),(7.20,1.63),(6.75,1.63),(6.61,1.43),(6.59,.18)],mat(metal,.82,.22),(x,y,5.75))
        ring(prefix+'dark baffle',[(6.07,0),(6.66,0),(6.77,.12),(6.73,.35),(6.53,.46),(6.28,.46),(6.10,.28)],mat((8,12,17),.16,.27),(x,y,6.62))
        pupil=1.8 if i==1 else 1.34
        ring(prefix+'optical stack',[(pupil,0),(6.31,0),(6.31,.04),(6.18,.12),(5.7,.19),(4.75,.25),(3.6,.30),(2.5,.345),(pupil,.36)],mat((13,21,32),.25,.115),(x,y,6.80))
        ring(prefix+'inner lens',[(0,0),(pupil,0),(pupil,.36),(pupil*.76,.37),(pupil*.4,.38),(0,.385)],mat((27,47,78),.22,.085),(x,y,6.80))
        # Low-contrast coaxial optical lip: separates aperture and cover glass.
        ring(prefix+'inner aperture lip',[(pupil,0),(pupil+.60,0),(pupil+.60,.009),(pupil+.28,.035),(pupil,.035)],mat((9,13,21),.34,.16),(x,y,7.165))
    # Full bevel-following dielectric strips rather than flat overlays.
    for name in list(s.geometry):
        if name.startswith('Antenna '):s.delete_geometry(name)
    frame=SimpleNamespace(dimensions=(W,H,D),frame_profile=FRAME)
    for i,(nx,ny,centre) in enumerate(((1,0,61.5),(-1,0,61.5),(1,0,-61.5),(-1,0,-61.5),(0,1,-23.5),(0,-1,23.5)),1):
        put('Antenna separator '+str(i),helper.edge_band(frame,nx,ny,centre,.78),mat(tuple(round(c*.79) for c in metal),0,.46))
    # International SIM-tray outline and small eject mark; not a functioning tray.
    side=(math.pi/2,[0,1,0]);yy=H/2-110.72
    plate('SIM tray perimeter',2.45,16.10,1.17,-.014,.016,.007,mat((31,39,45),0,.58),(W/2,yy,0),side)
    plate('SIM tray',2.18,15.78,1.05,.014,.028,.006,mat(metal,.70,.31),(W/2,yy,0),side)
    ring('SIM eject mark',[(0,0),(.39,0),(.39,.012),(0,.012)],mat((18,23,28),0,.7),(W/2+.03,yy-5.65,0),side,24)
    bottom=(math.pi/2,[1,0,0])
    for i,x in enumerate(PORTS,1):
        put('Acoustic grille '+str(i),helper.acoustic_grille(.61),mat((45,50,54),.32,.56),(x,-H/2+.24,0),bottom)
    # Metal inner sleeve of the USB-C receptacle, with a genuine empty annular cross-section.
    socket=Polygon(base.outline(8.61,2.56,1.265),[base.outline(7.85,1.83,.9)])
    put('USB connector inner sleeve',helper.extrude(socket,0,.92),mat((110,117,123),.75,.27),(0,-H/2+1.0,0),bottom)
    return s


def glb_scene(s):return base.glb_scene(s,display_m=(DW/1000,DH/1000))
def validate(s):return base.validate(s,dimensions=(W,H,D))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='blue');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone15plus.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
