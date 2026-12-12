"""R007A: iPhone 16 Pro exterior visual proxy, international SIM layout.
Measured profile plus shared Pro optical assembly; construction mm, metres Z-up.
No external images, mesh or CAD. Local contours and finish are visual estimates.
"""
import argparse
import importlib.util
import math
from pathlib import Path
import numpy as np
import shapely
import trimesh
from PIL import Image
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r005_pro',ROOT.parent/'iphone-15-pro'/'model.py')
family=importlib.util.module_from_spec(spec);spec.loader.exec_module(family)
base=family.base
W,H,D=71.45,149.61,8.25
DW,DH=66.57,144.79
GW,GH=69.45,147.61
COLORS={
    'desert':((216,191,164),(175,139,105)),
    'natural':((177,173,165),(163,159,148)),
    'white':((238,237,232),(207,208,206)),
    'black':((40,41,43),(48,49,51)),
}
# Apple drawing 2024-09-19, sheet 1, front-left to front-right bottom view.
PORTS=tuple(W/2-x for x in (*np.linspace(19.70,24.21,3),*np.linspace(47.23,56.25,5)))
LENSES=tuple((x-W/2,H/2-y) for x,y in ((14.17,14.17),(14.17,33.41),(32.16,23.79)))
CONTROL_Y=H/2-98.19
CONTROL_WIDTH,CONTROL_LENGTH,CONTROL_DEPTH=3.03,17.10,.18
CHAMFER=.63
PLATEAU=D/2+2.05
RIM_PROTRUSION=4.28


def satin_texture():
    """Neutral, isotropic fine micrograin, not the 15 Pro's directional brush."""
    rng=np.random.default_rng(6016)
    lum=np.clip(250+rng.normal(0,1.7,(256,256)),241,255).astype('uint8')
    return Image.fromarray(np.repeat(lum[:,:,None],3,axis=2))


def wallpaper(color):
    """Original sculptural gradients, coordinated with the metal finish."""
    from PIL import Image
    h,w=768,354
    y,x=np.mgrid[0:h,0:w];x=(x-w*.5)/w;y=y/h
    palettes={
        'desert':((23,17,14),(182,108,66),(246,203,149)),
        'natural':((18,20,23),(113,122,128),(220,229,229)),
        'white':((27,32,39),(130,156,176),(236,240,240)),
        'black':((10,12,17),(46,58,77),(128,150,185)),
    }
    bg,mid,hi=map(np.array,palettes[color]);c=np.broadcast_to(bg,(h,w,3)).copy().astype(float)
    for cx,cy,rx,ry in ((-.36,.22,.75,.66),(.53,.73,.80,.62),(-.39,1.10,.64,.46)):
        d=np.sqrt(((x-cx)/rx)**2+((y-cy)/ry)**2)
        alpha=np.clip((1-d)*190,0,1)
        shade=np.clip(.26+.44*(1-d)+.32*(cx-x)/rx,0,1)
        glow=.72*np.exp(-((d-.93)/.065)**2)
        layer=bg+shade[:,:,None]*(mid-bg)+glow[:,:,None]*(hi-mid*.45)
        c=c*(1-alpha[:,:,None])+layer*alpha[:,:,None]
    return Image.fromarray(np.clip(c,0,255).astype('uint8'))


def optical_finish(name,shape,material,mat):
    """Deeper optical relief, with disjoint pupil and aperture lip boundaries."""
    if name.endswith('optical stack'):
        shape=[(3.36,0),(7.08,0),(7.08,.08),(6.96,.14),(6.5,.20),(5.75,.245),(4.8,.22),(3.90,.17),(3.36,.14)]
        material=mat((8,12,19),.65,.105)
    elif name.endswith('inner optical cone'):
        material=mat((19,31,53),.73,.12)
    elif name.endswith('inner lens'):
        pupil=shape[1][0]
        shape=[(0,0),(pupil+.21,0),(pupil+.21,.21)]+[(pupil*math.cos(t),.27+.33*math.sin(t)) for t in np.linspace(0,math.pi/2,23)]
        material=mat((30,52,87),.86,.065)
    elif name.endswith('aperture lip'):
        shape=[(r+.018,z) for r,z in shape]
        material=mat((5,8,14),.44,.15)
    return shape,material


def cut_control(frame,profile):
    """Replace the flat -X side wall with a closed blind, bevelled recess.
    Wall triangulation is rebuilt around the opening; no coplanar sticker.
    """
    w,_,_=profile['dimensions'];y=profile['control_y']
    t=frame.triangles
    flat=profile['frame'][4][0]
    mask=np.all(np.isclose(t[:,:,0],-w/2,atol=1e-8),axis=1)&np.all(np.abs(t[:,:,2])<=abs(flat)+1e-8,axis=1)
    assert mask.sum()==2,mask.sum()
    wall=Polygon(t[mask][0][:,[2,1]]).union(Polygon(t[mask][1][:,[2,1]]))
    outer=base.outline(CONTROL_WIDTH+2*CHAMFER,CONTROL_LENGTH+2*CHAMFER,CONTROL_WIDTH/2+CHAMFER-.005,20)+[0,y]
    inner=base.outline(CONTROL_WIDTH,CONTROL_LENGTH,CONTROL_WIDTH/2-.005,20)+[0,y]
    assert wall.contains(Polygon(outer))
    def xyz(q,d=0):return [-w/2+d,q[1],q[0]]
    faces=list(t[~mask])
    panel=Polygon(wall.exterior.coords,[outer])
    for tri in shapely.constrained_delaunay_triangles(orient(panel,1)).geoms:
        faces.append([xyz(q) for q in list(orient(tri,1).exterior.coords)[:3]])
    for j in range(len(outer)):
        k=(j+1)%len(outer)
        a,b,c,d=xyz(outer[j]),xyz(outer[k]),xyz(inner[k],CONTROL_DEPTH),xyz(inner[j],CONTROL_DEPTH)
        faces.extend([[a,b,c],[a,c,d]])
    for tri in shapely.constrained_delaunay_triangles(Polygon(inner)).geoms:
        faces.append([xyz(q,CONTROL_DEPTH) for q in list(orient(tri,1).exterior.coords)[:3]])
    return base.mesh(faces)


def control_parts(profile,back,metal,mat,put,plate):
    w,_,_=profile['dimensions'];loc=(-w/2,profile['control_y'],0);rot=(-math.pi/2,[0,1,0])
    rings=[]
    for pad,z in ((CHAMFER-.05,-.012),(.055,-.155),(.055,-.18),(CHAMFER-.05,-.04)):
        width,length=CONTROL_WIDTH+2*pad,CONTROL_LENGTH+2*pad
        rings.append(np.column_stack((base.outline(width,length,width/2-.005,20),np.full(84,z))))
    faces=[]
    for a,b in zip(rings,rings[1:]+rings[:1]):
        for j in range(len(a)):
            k=(j+1)%len(a);faces.extend([[a[j],a[k],b[k]],[a[j],b[k],b[j]]])
    put('Camera Control polished chamfer',base.mesh(faces),mat(tuple(min(255,round(.7*m+.3*b+10)) for m,b in zip(metal,back)),.82,.18),loc,rot)
    plate('Camera Control gasket',3.01,17.08,1.50,-.177,-.06,.025,mat((24,23,23),0,.55),loc,rot)
    plate('Camera Control sapphire',2.76,16.83,1.375,-.062,-.008,.018,mat(tuple(round(.78*m+.22*b) for m,b in zip(metal,back)),.22,.19),loc,rot)


PROFILE=dict(dimensions=(W,H,D),display=(DW,DH),glass=(GW,GH),corner=13.75,
             display_corner=11.31,colors=COLORS,ports=PORTS,
             island_width=20.73,island_from_top=7.71,receiver_from_top=1.42,
             frame=family.FRAME,frame_material_name='Satin titanium',frame_texture=satin_texture,frame_roughness=.28,
             frame_cutout=cut_control,control_parts=control_parts,control_y=CONTROL_Y,
             wallpaper=wallpaper,optical_finish=optical_finish,
             lens_scale=(4.28-2.05)/1.73,pupils=(1.68,2.08,1.45),
             lidar_from_top=38.14,mic_x=38.00,mic_y=34.14,
             controls=(('Power',-1,55.33,17.70,2.66),('Action',1,34.08,6.90,2.66),('Volume up',1,48.23,11.20,2.66),('Volume down',1,62.43,11.20,2.66)),
             sim_from_top=90.17,screws=(W/2-28.79,W/2-42.64),
             antennas=((1,0,55.6),(-1,0,55.6),(1,0,-55.6),(-1,0,-55.6),(0,1,-20.3),(0,-1,22.0)))


def build(color='desert',screen='off'):return family.build(color,screen,PROFILE)
def glb_scene(s):return family.glb_scene(s,(DW,DH),(H,D))
def validate(s):return family.validate(s,(W,H,D))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=COLORS,default='desert');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone16pro.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7);print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
