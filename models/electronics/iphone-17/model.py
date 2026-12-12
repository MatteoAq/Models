"""R008A: iPhone 17 external product proxy; measured envelope, local estimates.
Uses the shared dual-camera family. No copied meshes, images or wallpapers.
"""
import argparse
import importlib.util
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r006_dual',ROOT.parent/'iphone-16'/'model.py')
family=importlib.util.module_from_spec(spec);spec.loader.exec_module(family)
W,H,D=71.45,149.61,7.95
DW,DH=66.57,144.79
GW,GH=69.45,147.61
COLORS={
    'sage':((164,179,156),(121,142,117),(90,117,86)),
    'mist-blue':((174,194,225),(133,158,198),(104,141,195)),
    'lavender':((204,196,226),(167,153,196),(140,119,178)),
    'white':((238,237,235),(215,216,218),(223,225,225)),
    'black':((43,44,47),(52,54,57),(37,39,43)),
}
# Section B interpreted from drawing: keep flat middle wall for port machining.
FRAME=((-3.84,.96),(-3.78,.70),(-3.39,.27),(-2.85,.05),(-2.27,0),(2.27,0),(2.85,.05),(3.39,.27),(3.78,.70),(3.84,.96))
PORTS=tuple(W/2-x for x in (*np.linspace(19.71,24.22,3),*np.linspace(47.23,56.25,5)))
CONTROL_Y=H/2-98.20
LENSES=tuple((13.62-W/2,H/2-y) for y in (13.62,31.34))

def wallpaper(color):
    """Original flowing bands, independent of manufacturer's artwork."""
    h,w=768,354;y,x=np.mgrid[0:h,0:w];x=x/w;y=y/h
    tint=np.array(COLORS[color][0],float);dark=np.array([13,19,27.]);c=np.broadcast_to(dark,(h,w,3)).copy()
    for offset in (0,.31,.62):
        d=y-(offset+.23+.26*np.sin((x-.19)*2.6))
        a=np.exp(-(d/.125)**2);edge=np.exp(-((d+.085)/.026)**2)
        c=c*(1-a[:,:,None]*.88)+(tint*.52+20)*a[:,:,None]*.88+edge[:,:,None]*tint*.20
    return Image.fromarray(np.clip(c,0,255).astype('uint8'))

def optical_finish(name,shape,material,mat):
    """Dark optical surfaces with curved relief and an overlapped internal backing.
    Only the external surfaces are visual approximations; no ray-traced transmission.
    """
    if name.endswith('optical stack'):
        shape=[(3.36,0),(7.05,0),(7.05,.05),(6.96,.14),(6.50,.24),(5.75,.315),(4.80,.29),(3.90,.21),(3.36,.15)]
        material=mat((11,16,24),.68,.125)
    elif name.endswith('inner optical cone'):
        material=mat((17,27,42),.72,.12)
    elif name.endswith('inner lens'):
        pupil=shape[1][0]
        shape=[(0,0),(pupil+.21,0),(pupil+.21,.21)]+[(pupil*np.cos(t),.27+.33*np.sin(t)) for t in np.linspace(0,np.pi/2,23)]
        material=mat((26,45,75),.88,.075)
    elif name.endswith('aperture lip'):
        shape=[(r+.018,z) for r,z in shape]
        material=mat((6,9,15),.44,.15)
    return shape,material


PROFILE=dict(dimensions=(W,H,D),display=(DW,DH),glass=(GW,GH),corner=13.0,
             display_corner=10.4,island_width=20.74,island_from_top=7.79,
             receiver_from_top=1.43,frame=FRAME,flat=2.27,chamfer=.63,
             ports=PORTS,screws=(W/2-28.89,W/2-42.65),control_y=CONTROL_Y,
             plateau_height=1.78,plateau_bounds=(1.18,26.06,1.34,43.62),
             plateau_width=24.88,plateau_length=42.28,plateau_radius=12.4,
             rim_height=1.67,optical_finish=optical_finish,flash_x=30.41,power_from_top=55.32,sim_from_top=105.66,
             colors=COLORS,finish={'frame':(.93,.34),'back':(0,.35),'plateau':(0,.17),'rim':(.95,.18)},
             antennas=((1,0,56.0),(-1,0,56.0),(1,0,-56.0),(-1,0,-56.0),(0,1,-20.3),(0,-1,22.0)))

def build(color='sage',screen='off'):
    if color not in COLORS:raise ValueError('invalid color')
    return family.build(color,screen,{**PROFILE,'wallpaper':lambda:wallpaper(color)})

def glb_scene(s):return family.glb_scene(s,(DW,DH))

def validate(s):
    for name,m in s.geometry.items():
        assert np.isfinite(m.vertices).all() and (m.area_faces>1e-14).all(),name
        assert m.is_watertight and m.is_winding_consistent and m.volume>0,name
    assert np.allclose(s.geometry['Aluminium enclosure'].extents,[W/1000,7.68/1000,H/1000],atol=1e-8)
    assert np.isclose(s.geometry['Front black glass'].bounds[1,1]-s.geometry['Rear matte glass'].bounds[0,1],D/1000)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='sage');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone17.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(len(s.geometry),sum(len(m.faces) for m in s.geometry.values()),a.out,a.out.stat().st_size)

if __name__=='__main__':main()
