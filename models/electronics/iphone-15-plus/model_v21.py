"""R004 v2.1 optimized iPhone 15 Plus exterior rebuild, international SIM layout.
Derived from R001 v2.1, with independent measured Plus profile.
Nominal retail dimensions, independent approximate detail geometry, millimetres.
"""
import argparse, math, importlib.util
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Polygon, Point
from shapely.geometry.polygon import orient
from shapely.affinity import translate
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r001_primitives',ROOT.parent/'iphone-15'/'model.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)

W,H,D=77.76,160.89,7.80
DW,DH,DR=71.21,154.34,11.23
GW,GH,GR=75.76,158.89,13.50
CORNER=14.5
ISLAND=H/2-8.19
RECEIVER=H/2-1.43
CENTER=((1.22+37.15)/2-W/2,H/2-(1.22+37.15)/2)
LENSES=tuple((x-W/2,H/2-y) for x,y in ((12.73,12.73),(25.64,25.64)))
FLASH=(27.32-W/2,H/2-11.06)
MIC=(11.47-W/2,H/2-26.9)
# Drawing and international configuration: four front-left, six front-right.
# Outer group centers read from the front-view drawing; interior pitch interpolated.
PORTS=tuple(W/2-x for x in np.linspace(50.60,61.87,6))+tuple(W/2-x for x in np.linspace(27.16,20.39,4))
CONTROLS=(('Power',-1,H/2-52.49,17.70,2.66),('Volume up',1,H/2-45.39,11.2,2.66),('Volume down',1,H/2-59.59,11.2,2.66))
MUTE_Y=H/2-31.94
SIM_Y=H/2-110.72
SIM_L,SIM_W=15.94,2.56
SIM_EJECT_Y=SIM_Y-5.65
FRAME=[(-3.82,.95),(-3.74,.57),(-3.52,.23),(-3.08,.04),(-2.6,0),(2.6,0),(3.08,.04),(3.52,.23),(3.74,.57),(3.82,.95)]
PROFILE=dict(dimensions=(W,H,D),display=(DW,DH,DR),glass=(GW,GH,GR),corner=CORNER,
             ports=PORTS,screws=(-7.4,7.4),island_width=20.76,island_y=ISLAND,front_camera_y=ISLAND,
             receiver_y=RECEIVER,camera_center=CENTER,camera_plateau=(35.93,13.50),lens_centers=LENSES,
             flash=FLASH,microphone=MIC,controls=CONTROLS,
             mute_y=MUTE_Y,mute_indicator_y=MUTE_Y+1.88,mute_lever_y=MUTE_Y-.72)
# Approximate anodized hues under neutral light; not colorimetric measurements.
FINISH={
 'blue':((218,232,238),(177,194,204)),
 'pink':((241,215,222),(204,163,175)),
 'green':((218,232,211),(170,191,163)),
 'yellow':((242,235,203),(203,192,153)),
 'black':((43,46,49),(62,65,68)),
}

def material(name,rgb,metal=0.,rough=.35):
    rgb=np.asarray(rgb,dtype=float)/255
    lin=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    return PBRMaterial(name=name,baseColorFactor=[*lin,1],metallicFactor=metal,roughnessFactor=rough)

def rounded(w,h,r,x=0,y=0):
    return translate(Polygon(base.outline(w,h,r)),xoff=x,yoff=y)

def extrude(poly,z0,z1):
    poly=orient(poly,1)
    faces=list(base.triangulate(poly,z0,True))+list(base.triangulate(poly,z1))
    for ring in [poly.exterior,*poly.interiors]:
        q=np.array(ring.coords)
        for a,b in zip(q[:-1],q[1:]):
            faces.extend([[[*a,z0],[*b,z0],[*b,z1]],[[*a,z0],[*b,z1],[*a,z1]]])
    return base.mesh(faces)

def apertured(w,h,r,z0,z1,holes,bevel=.045):
    # Same perimeter/holes on both adjoining components; no coplanar exterior overlap.
    b=min(bevel,(z1-z0)*.49,r*.7)
    prof=[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]
    loops=[base.outline(w-2*i,h-2*i,r-i) for z,i in prof]
    hls=[np.array(orient(q,-1).exterior.coords) for q in holes]
    assert all(Polygon(loops[0]).contains(q) for q in holes)
    faces=list(base.triangulate(Polygon(loops[0],hls),z0,True))
    faces+=list(base.triangulate(Polygon(loops[-1],hls),z1))
    def walls(low,high,a,b):
        for i in range(len(low)):
            j=(i+1)%len(low)
            q=np.array([[*low[i],a],[*low[j],a],[*high[j],b],[*high[i],b]])
            faces.extend([q[[0,1,2]],q[[0,2,3]]])
    for i in range(len(prof)-1): walls(loops[i],loops[i+1],prof[i][0],prof[i+1][0])
    for q in hls: walls(q[:-1],q[:-1],z0,z1)
    return base.mesh(faces)

def grille(radius,pitch=.225,hole=.067):
    holes=[]
    count=math.ceil(radius/pitch)
    for i in range(-count,count+1):
        for j in range(-count,count+1):
            x=(i+.5*(j%2))*pitch;y=j*pitch*math.sqrt(3)/2
            if math.hypot(x,y)<radius-hole-.045:
                holes.append(Point(x,y).buffer(hole,quad_segs=2).exterior.coords)
    return extrude(Polygon(Point(0,0).buffer(radius,quad_segs=12).exterior.coords,holes),0,.065)

def edge_band(nx,ny,centre,width):
    edge=W/2 if nx else H/2
    points=[(edge-i+.008,z) for z,i in FRAME]
    points += [(edge-i-.07,z) for z,i in reversed(FRAME)]
    m=extrude(Polygon(points),-width/2,width/2)
    m.apply_transform([[nx,0,ny,centre if ny else 0],[ny,0,-nx,centre if nx else 0],[0,1,0,0],[0,0,0,1]])
    return m

def frame_mesh():
    """One closed enclosure with blind pockets cut into the flat sidewalls."""
    rings=[base.outline(W-2*i,H-2*i,CORNER-i) for z,i in FRAME]
    faces=list(base.triangulate(Polygon(rings[0]),FRAME[0][0],True))
    faces+=list(base.triangulate(Polygon(rings[-1]),FRAME[-1][0]))
    pockets={(0,-1):[(rounded(8.7,2.65,1.31),2.1)]+[(Point(x,0).buffer(.675,quad_segs=12),.9) for x in PORTS],(-1,0):[],(1,0):[]}
    for name,side,y,length,width in CONTROLS:
        pockets[side,0].append((rounded(length+.28,width+.28,(width+.28)/2-.015,side*y,0),.28))
    pockets[1,0].append((rounded(6.15,2.30,1.10,MUTE_Y,0),.36))
    pockets[1,0].append((rounded(SIM_L+.14,SIM_W+.14,(SIM_W+.14)/2-.015,SIM_Y,0),.32))
    for k,(lo,hi) in enumerate(zip(rings,rings[1:])):
        z0,z1=FRAME[k][0],FRAME[k+1][0]
        for j in range(len(lo)):
            l=(j+1)%len(lo);a,b,c,d=lo[j],lo[l],hi[l],hi[j]
            # Only the constant-section straight central panel gets recesses.
            tangent=(b-a)/np.linalg.norm(b-a)
            n=np.array([tangent[1],-tangent[0]])
            key=tuple(np.round(n).astype(int))
            if k==4 and key in pockets and np.allclose(n,key,atol=1e-8) and np.linalg.norm(b-a)>10:
                origin=n*(W/2 if key[0] else H/2)
                u0,u1=float(a@tangent),float(b@tangent)
                panel=Polygon([(u0,z0),(u1,z0),(u1,z1),(u0,z1)])
                cuts=pockets[key]
                assert all(panel.contains(poly) for poly,dep in cuts),key
                panel=Polygon(panel.exterior.coords,[poly.exterior.coords for poly,dep in cuts])
                def xyz(q,depth=0):return np.array([*(origin+tangent*q[0]-n*depth),q[1]])
                for t in base.shapely.constrained_delaunay_triangles(panel).geoms:
                    faces.append([xyz(q) for q in list(orient(t,1).exterior.coords)[:3]])
                for poly,dep in cuts:
                    loop=list(orient(poly,1).exterior.coords)
                    for u,v in zip(loop,loop[1:]):faces.extend([[xyz(u),xyz(v),xyz(v,dep)],[xyz(u),xyz(v,dep),xyz(u,dep)]])
                    for t in base.shapely.constrained_delaunay_triangles(poly).geoms:faces.append([xyz(q,dep) for q in list(orient(t,1).exterior.coords)[:3]])
            else:
                q=np.array([[*a,z0],[*b,z0],[*c,z1],[*d,z1]])
                faces.extend([q[[0,1,2]],q[[0,2,3]]])
    return base.mesh(faces)


def small_loft(w,h,r,profiles):
    n=max(6,min(20,math.ceil((math.pi/2)/math.acos(1-min(.005/r,.5))/2)))
    loops=[base.outline(w-2*i,h-2*i,r-i,n=n) for z,i in profiles]
    faces=list(base.triangulate(Polygon(loops[0]),profiles[0][0],True))
    faces+=list(base.triangulate(Polygon(loops[-1]),profiles[-1][0]))
    for (low,high),((z0,_),(z1,_)) in zip(zip(loops,loops[1:]),zip(profiles,profiles[1:])):
        for j in range(len(low)):
            k=(j+1)%len(low)
            q=np.array([[*low[j],z0],[*low[k],z0],[*high[k],z1],[*high[j],z1]])
            faces.extend([q[[0,1,2]],q[[0,2,3]]])
    return base.mesh(faces)

def build(color='blue',screen='off'):
    if color not in FINISH or screen not in ('off','on'): raise ValueError('invalid variant')
    s=base.build(color,screen,profile=PROFILE)
    back,metal=FINISH[color]
    mat=lambda name,rgb,m=0.,r=.35:material(color+'_'+name,rgb,m,r)
    frame=mat('satin_anodized_aluminium',metal,.84,.41)
    glass=mat('colour_infused_matte_glass',back,0.,.43)
    # Subtly tinted polished raised glass; same underlying color family.
    camera_tint=tuple(round(c*.965) for c in back)
    plateau=mat('smooth_camera_glass',camera_tint,0.,.23)
    rim=mat('machined_camera_ring',metal,.88,.25)
    frontglass=mat('ceramic_shield_dark',(7,10,14),0.,.115)
    sensor=mat('sensor_mask',(3,5,8),0.,.15)
    dark=mat('recess',(12,15,19),0.,.60)
    def put(name,m,material,loc=(0,0,0),rot=None):
        if rot is not None:m.apply_transform(trimesh.transformations.rotation_matrix(*rot))
        m.apply_translation(loc)
        m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material)
        if name in s.geometry:s.geometry[name]=m
        else:s.add_geometry(m,node_name=name,geom_name=name)
    def ring(name,p,material,loc,rot=None,n=64):put(name,base.revolved(list(p),n),material,loc,rot)
    def plate(name,w,h,r,z0,z1,b,material,loc=(0,0,0),rot=None):
        b=min(b,(z1-z0)*.49,r*.7)
        put(name,small_loft(w,h,r,[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]),material,loc,rot)
    put('Aluminium enclosure',frame_mesh(),frame)
    for name,side,y,length,width in CONTROLS:
        rotation=(side*math.pi/2,[0,1,0]);loc=(side*W/2,y,0)
        gasket=rounded(width+.25,length+.25,(width+.25)/2-.015).difference(rounded(width+.06,length+.06,(width+.06)/2-.015))
        put(name+' gasket',extrude(gasket,-.26,-.035),mat('button_gasket',(43,49,54),0,.55),loc,rotation)
        plate(name,width,length,width/2-.025,-.12,.45,.16,frame,loc,rotation)
    rotation=(math.pi/2,[0,1,0]);loc=(W/2,MUTE_Y,0)
    plate('Mute switch pocket',2.24,6.09,1.06,-.34,-.23,.035,dark,loc,rotation)
    plate('Mute switch orange indicator',1.18,1.55,.56,-.225,-.16,.025,mat('mute_orange',(190,80,40),0,.42),(W/2,MUTE_Y+1.88,0),rotation)
    plate('Mute switch lever',1.36,3.54,.65,-.22,.37,.11,frame,(W/2,MUTE_Y-.72,0),rotation)
    # Camera plateau shares the precise footprint with the rear glass cap.
    # The opening at the exterior is matched by a second, sloped solid.
    cx,cy=CENTER
    footprint=rounded(35.93,35.93,13.50,cx,cy)
    put('Rear matte glass',apertured(GW,GH,GR,3.77,3.9,[footprint]),glass)
    put('Camera glass plateau',base.loft(35.93,35.93,13.50,[(3.77,0)]+[(3.9+1.85*(.5-.5*math.cos(math.pi*t/16)),2.68*t/16) for t in range(17)]),plateau,(cx,cy,0))
    # Separate, contiguous front panel regions at the same depth.
    active=rounded(DW,DH,DR)
    island=rounded(20.76,6.07,3.025,0,ISLAND)
    slit=rounded(14.20,.36,.175,0,RECEIVER)
    litmat=s.geometry['OLED inactive surface'].visual.material if screen=='on' else frontglass
    put('Front black glass',apertured(GW,GH,GR,-3.9,-3.77,[active,slit]),frontglass)
    put('OLED inactive surface',extrude(active.difference(island),-3.9,-3.77),litmat)
    if screen=='on':
        m=s.geometry['OLED inactive surface'];v=m.vertices
        m.visual=TextureVisuals(uv=np.clip(np.column_stack((.5-v[:,0]/(DW/1000),.5+v[:,2]/(DH/1000))),0,1),material=litmat)
    # Camera is seated inside an actual aperture in the mask. Shared radial
    # boundaries avoid overlay artifacts on the nearly coplanar black surfaces.
    selfie=Point(7.1,ISLAND).buffer(1.05,quad_segs=24)
    put('Dynamic Island sensor mask',extrude(island.difference(selfie),-3.9,-3.77),frontglass if screen=='off' else sensor)
    front=(math.pi,[1,0,0])
    ring('Front camera optical glass',[(.42,0),(1.05,0),(1.05,.13),(.96,.119),(.72,.106),(.42,.095)],mat('selfie_glass',(9,15,23),0.,.12),(7.1,ISLAND,-3.77),front,96)
    ring('Front camera pupil',[(0,0),(.42,0),(.42,.095),(.36,.106),(.22,.116),(0,.122)],mat('selfie_pupil',(16,27,42),0.,.07),(7.1,ISLAND,-3.77),front,96)
    plate('Receiver slit',14.14,.32,.155,-3.85,-3.83,.007,dark,(0,RECEIVER,0))
    receiver_mesh=Polygon(base.outline(14.08,.29,.14),[Point(-6.72+i*.48,0).buffer(.065,quad_segs=2).exterior.coords for i in range(29)])
    put('Receiver perforated grille',extrude(receiver_mesh,0,.025),mat('receiver_mesh',(45,49,54),.25,.60),(0,RECEIVER,-3.856),front)
    for i,(x,y) in enumerate(LENSES,1):
        prefix=f'Lens {i} '
        # A narrow base gasket, curved anodized rim, recessed black annulus.
        ring(prefix+'base seal',[(6.85,0),(7.31,0),(7.38,.08),(7.36,.15),(6.85,.15)],mat('camera_seal',(32,37,42),0,.39),(x,y,5.75))
        ring(prefix+'aluminium rim',[(6.65,0),(7.14,0),(7.39,.12),(7.535,.32),(7.535,1.28),(7.47,1.42),(7.33,1.57),(7.19,1.63),(6.91,1.63),(6.76,1.53),(6.65,1.34)],rim,(x,y,5.75))
        # Baffle and optical well meet at radius 6.39 and rear depth 7.20.
        ring(prefix+'dark baffle',[(6.39,0),(6.70,0),(6.78,.70),(6.77,.89),(6.50,.93),(6.39,.90)],mat('black_optical_baffle',(9,12,16),.10,.28),(x,y,6.30))
        # Recessed optical well, curved inner glass and central objective.
        # Visible-depth proxy: no claim of transmissive optical ray tracing.
        pupil=1.84 if i==1 else 1.27
        shoulder=3.45 if i==1 else 3.05
        zbase=6.30
        # Outer black mask bends into a continuous concave annular well.
        well=[(shoulder,0),(6.39,0)]
        for r in np.linspace(6.39,shoulder,11):
            t=(r-shoulder)/(6.39-shoulder)
            well.append((r,.38+.52*(t*t*(3-2*t))))
        ring(prefix+'optical stack',well,mat('optical_well',(14,16,21),.12,.19),(x,y,zbase))
        # Inner objective is a dome, with a colour coating subtly different
        # from the surrounding dark mask. All adjoining surfaces meet at
        # exactly the same radius and depth; no overlapping exterior caps.
        inner=[(pupil,0),(shoulder,0)]
        for r in np.linspace(shoulder,pupil,9):
            t=(shoulder-r)/(shoulder-pupil)
            inner.append((r,.38+.16*t+.12*t*t))
        ring(prefix+'inner optical glass',inner,mat('coated_objective_'+str(i),(22,31,49) if i==1 else (20,29,44),.10,.115),(x,y,zbase))
        dome=[(0,0),(pupil,0)]
        for r in np.linspace(pupil,0,9):
            dome.append((r,.66+.24*(1-(r/pupil)**2)))
        ring(prefix+'inner lens',dome,mat('lens_pupil_'+str(i),(30,40,61) if i==1 else (27,37,57),.15,.075),(x,y,zbase))
    fx,fy=FLASH
    ring('Flash bezel',[(2.66,0),(3.02,0),(3.14,.11),(3.10,.22),(2.83,.27),(2.66,.25)],mat('flash_ring',metal,.68,.26),(fx,fy,5.75),n=96)
    diffuser=[(0,0),(2.78,0)]
    for r in np.linspace(2.78,0,49):
        t=r/2.78
        # Fine low-relief concentric micro-optic structure, blended into one dome.
        z=.06+.15*(1-t*t)+.0065*(math.sin(math.pi*t)**2)*math.sin(2*math.pi*r/.37)
        diffuser.append((r,z))
    ring('Flash diffuser',diffuser,mat('flash_frosted_diffuser',(225,225,214),0,.34),(fx,fy,5.93),n=48)
    # One uninterrupted diffuser; no separate painted emitter discs.
    s.delete_geometry('Flash center')
    mx,my=MIC
    for name in list(s.geometry):
        if name.startswith('Rear grille perforation') or name.startswith('Antenna '):s.delete_geometry(name)
    ring('Rear microphone',[(0,0),(1.04,0),(1.04,.024),(0,.024)],dark,(mx,my,5.75),n=96)
    put('Rear microphone perforated mesh',grille(.94,.19,.053),mat('microphone_mesh',(70,78,83),.54,.50),(mx,my,5.783))
    # Antenna skin follows actual curved frame section rather than floating slab.
    dielectric=mat('antenna_dielectric',tuple(round(c*.79) for c in metal),0.,.48)
    for i,(nx,ny,c) in enumerate(((1,0,61.5),(-1,0,61.5),(1,0,-61.5),(-1,0,-61.5),(0,1,-23.5),(0,-1,23.5)),1):
        put('Antenna separator '+str(i),edge_band(nx,ny,c,.72),dielectric)
    # International SIM: matching pocket and actual eject hole; not a moving mechanism.
    side=(math.pi/2,[0,1,0]);loc=(W/2,SIM_Y,0)
    outer=rounded(SIM_W+.10,SIM_L+.10,(SIM_W+.10)/2-.015)
    tray=rounded(SIM_W-.12,SIM_L-.12,(SIM_W-.12)/2-.015)
    put('SIM tray gasket',extrude(outer.difference(tray),-.29,-.055),dark,loc,side)
    hole=Point(0,SIM_EJECT_Y-SIM_Y).buffer(.37,quad_segs=16)
    put('SIM tray',extrude(tray.difference(hole),-.19,-.018),frame,loc,side)
    ring('SIM eject recess',[(0,0),(.35,0),(.35,.023),(0,.023)],dark,(W/2-.29,SIM_EJECT_Y,0),side,48)
    bottom=(math.pi/2,[1,0,0])
    for i,x in enumerate(PORTS,1):
        put('Acoustic grille '+str(i),grille(.60),mat('acoustic_mesh',(46,51,55),.45,.52),(x,-H/2+.24,0),bottom)
    socket=Polygon(base.outline(8.61,2.56,1.265),[base.outline(7.85,1.83,.9)])
    put('USB connector inner sleeve',extrude(socket,0,.92),mat('usb_steel',(126,133,141),.94,.27),(0,-H/2+1.,0),bottom)
    return s


def glb_scene(s):return base.glb_scene(s,display_m=(DW/1000,DH/1000))
def validate(s):return base.validate(s,dimensions=(W,H,D))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=FINISH,default='blue');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone15plus-v21.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
