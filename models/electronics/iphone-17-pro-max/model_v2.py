"""R008C exterior rebuild: forged aluminum unibody, three recessed optics, integrated Camera Control.
Millimetres in construction; metres, Y-up in GLB. Independently authored visual geometry.
"""
import argparse, math
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image
from shapely.geometry import Polygon, Point
from shapely.geometry.polygon import orient
from shapely.affinity import translate
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals
import model as max_profile
legacy=max_profile.pro
cfg=legacy.profile(max_profile.PROFILE)
base=legacy.base
W,H,D=cfg['dimensions']
DW,DH=cfg['display']
GW,GH=cfg['glass']
CORNER=cfg['corner']
GR=CORNER-1.20
DR=cfg['display_corner']
Z=D/2
PLATEAU=Z+legacy.PLATEAU_HEIGHT
RIM_TOP=Z+legacy.RIM_PROTRUSION
FRAME=legacy.FRAME
PORTS=cfg['ports']
SCREWS=cfg['screws']
LENSES=tuple((x-W/2,H/2-y) for x,y in legacy.LENSES)
ISLAND=H/2-cfg['island_from_top']
RECEIVER=H/2-1.48
FLASH=(cfg['sensor_x']-W/2,H/2-13.82)
LIDAR=(cfg['sensor_x']-W/2,H/2-34.16)
MIC=(cfg['sensor_x']-W/2,H/2-23.99)
CONTROLS=tuple((name,side,H/2-y,length,width) for name,side,y,length,width in cfg['controls'])
SIM_Y=H/2-cfg['sim_from_top']
SIM_L,SIM_W=16.10,2.56
SIM_EJECT_Y=SIM_Y-5.65
CONTROL_Y=cfg['control_y']
CONTROL_W,CONTROL_L,CONTROL_DEPTH=3.03,17.10,.18
CONTROL_CHAMFER=.63
PUPILS=(1.68,2.08,1.45)
SHOULDERS=(3.36,3.72,3.28)
LENS_SCALE=(RIM_TOP-PLATEAU)/1.73
FINISH={
 'orange':((248,151,82),(249,125,48)),
 'silver':((241,241,239),(221,224,225)),
 'deep-blue':((64,80,105),(64,82,111)),
}
INSERT=cfg['insert']
POCKET_DEPTH=legacy.POCKET_DEPTH
RF_WIDTH,RF_HEIGHT,RF_DEPTH=cfg['rf_width'],3.55,.18
SHELL='Aluminum unibody with integral camera plateau'

def satin_maps():
    """Isotropic low-amplitude pigment and roughness; no directional brush."""
    rng=np.random.default_rng(6016)
    noise=rng.normal(0,1,(1024,512))
    soft=.68*noise+.16*np.roll(noise,1,axis=0)+.16*np.roll(noise,1,axis=1)
    lum=np.clip(250+1.6*soft,243,255).astype('uint8')
    pigment=Image.fromarray(np.repeat(lum[:,:,None],3,axis=2))
    mr=np.empty((*lum.shape,3),dtype='uint8');mr[:,:,0]=255;mr[:,:,1]=np.clip(105+3.5*soft,93,119).astype('uint8');mr[:,:,2]=112
    return pigment,Image.fromarray(mr)

def etched_glass_maps():
    """Neutral fine-grain pigment and roughness for etched rear glass.
    No painted directional illumination; surface colour still comes from finish.
    """
    rng=np.random.default_rng(6163)
    noise=rng.normal(0,1,(1536,768))
    soft=.58*noise+.14*np.roll(noise,1,axis=0)+.14*np.roll(noise,1,axis=1)+.14*np.roll(noise,-1,axis=1)
    lum=np.clip(250+2.2*soft,241,255).astype('uint8')
    pigment=Image.fromarray(np.broadcast_to(lum[:,:,None],(*lum.shape,3)).copy())
    mr=np.empty((*lum.shape,3),dtype='uint8');mr[:,:,0]=255;mr[:,:,1]=np.clip(112+4.0*soft,98,126).astype('uint8');mr[:,:,2]=0
    return pigment,Image.fromarray(mr)

def flash_pigment():
    """Approximate warm phosphor visible through the frosted flash cover.
    Neutral procedural colour only; no painted specular highlight or photograph.
    """
    y,x=np.mgrid[-1:1:128j,-1:1:128j]
    r=np.hypot(x,y)
    t=np.exp(-((r/.54)**2))
    cream=np.array([237,235,229],dtype=float)
    warm=np.array([0,-7,-22],dtype=float)
    tone=cream+t[:,:,None]*warm
    return Image.fromarray(np.uint8(np.clip(np.round(tone),0,255)))


def flash_uv(vertices):
    x,y=FLASH
    return np.clip(np.column_stack((.5+(vertices[:,0]*1000-x)/6.02,.5+(vertices[:,2]*1000-y)/6.02)),0,1)

def material(name,rgb,metal=0.,rough=.35):
    rgb=np.asarray(rgb,dtype=float)/255
    lin=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
    return PBRMaterial(name=name,baseColorFactor=[*lin,1],metallicFactor=metal,roughnessFactor=rough)

def rounded(w,h,r,x=0,y=0):
    n=max(5,radial_segments(r)//4)
    return translate(Polygon(base.outline(w,h,r,n)),xoff=x,yoff=y)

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
    count=3
    for i in range(-count,count+1):
        for j in range(-count,count+1):
            x=(i+.5*(j%2))*pitch;y=j*pitch*math.sqrt(3)/2
            if math.hypot(x,y)<radius-.115:
                holes.append(Point(x,y).buffer(hole,quad_segs=2).exterior.coords)
    return extrude(Polygon(Point(0,0).buffer(radius,quad_segs=8).exterior.coords,holes),0,.07)

def edge_band(nx,ny,centre,width):
    edge=W/2 if nx else H/2
    points=[(edge-i+.008,z) for z,i in FRAME]
    points += [(edge-i-.07,z) for z,i in reversed(FRAME)]
    m=extrude(Polygon(points),-width/2,width/2)
    m.apply_transform([[nx,0,ny,centre if ny else 0],[ny,0,-nx,centre if nx else 0],[0,1,0,0],[0,0,0,1]])
    return m

def control_loop(pad):
    # Local tangent coordinate on the -X side = -body height coordinate.
    return base.outline(CONTROL_L+2*pad,CONTROL_W+2*pad,CONTROL_W/2+pad-.005,20)+[-CONTROL_Y,0]


def frame_mesh():
    """Closed enclosure, true side and bottom pockets, machined Camera Control.
    The chamfer is part of the enclosure mesh, not a bright overlay polygon.
    """
    rings=[base.outline(W-2*i,H-2*i,CORNER-i) for z,i in FRAME]
    faces=list(base.triangulate(Polygon(rings[0]),FRAME[0][0],True))
    # The back is closed by the integral shoulder and inset glass seat below.
    plateau=legacy.ring_outline(cfg['plateau']);seat=legacy.ring_outline(INSERT)
    outer=Polygon(rings[-1]);assert outer.contains(Polygon(plateau)) and outer.contains(Polygon(seat))
    faces+=list(base.triangulate(Polygon(rings[-1],[plateau,seat]),Z))
    pockets={(0,-1):[(rounded(8.7,2.65,1.31),2.1)]+[(Point(x,0).buffer(cfg['port_radius'],quad_segs=16),.9) for x in PORTS],(-1,0):[],(1,0):[],(0,1):[(rounded(RF_WIDTH,RF_HEIGHT,RF_HEIGHT/2-.02),RF_DEPTH)]}
    for name,side,y,length,width in CONTROLS:
        pockets[side,0].append((rounded(length+.28,width+.28,(width+.28)/2-.015,side*y,0),.28))
    pockets[1,0].append((rounded(SIM_L+.14,SIM_W+.14,(SIM_W+.14)/2-.015,SIM_Y,0),.32))
    outer=control_loop(CONTROL_CHAMFER)
    # A shallow near-linear 16-degree chamfer with eased ends, not a step.
    control_profiles=[(outer,0),(control_loop(.58),.008),(control_loop(.08),.156),(control_loop(0),CONTROL_DEPTH)]
    for k,(lo,hi) in enumerate(zip(rings,rings[1:])):
        z0,z1=FRAME[k][0],FRAME[k+1][0]
        for j in range(len(lo)):
            l=(j+1)%len(lo);a,b,c,d=lo[j],lo[l],hi[l],hi[j]
            tangent=(b-a)/np.linalg.norm(b-a)
            n=np.array([tangent[1],-tangent[0]])
            key=tuple(np.round(n).astype(int))
            if k==4 and key in pockets and np.allclose(n,key,atol=1e-8) and np.linalg.norm(b-a)>10:
                origin=n*(W/2 if key[0] else H/2)
                u0,u1=float(a@tangent),float(b@tangent)
                panel=Polygon([(u0,z0),(u1,z0),(u1,z1),(u0,z1)])
                cuts=pockets[key];paths=[poly.exterior.coords for poly,dep in cuts]
                assert all(panel.contains(poly) for poly,dep in cuts),key
                if key==(-1,0):
                    assert panel.contains(Polygon(outer)) and all(not poly.intersects(Polygon(outer)) for poly,dep in cuts)
                    paths.append(outer)
                panel=Polygon(panel.exterior.coords,paths)
                def xyz(q,depth=0):return np.array([*(origin+tangent*q[0]-n*depth),q[1]])
                for t in base.shapely.constrained_delaunay_triangles(panel).geoms:
                    faces.append([xyz(q) for q in list(orient(t,1).exterior.coords)[:3]])
                for poly,dep in cuts:
                    loop=list(orient(poly,1).exterior.coords)
                    for u,v in zip(loop,loop[1:]):faces.extend([[xyz(u),xyz(v),xyz(v,dep)],[xyz(u),xyz(v,dep),xyz(u,dep)]])
                    for t in base.shapely.constrained_delaunay_triangles(poly).geoms:faces.append([xyz(q,dep) for q in list(orient(t,1).exterior.coords)[:3]])
                if key==(-1,0):
                    for (aa,dep0),(bb,dep1) in zip(control_profiles,control_profiles[1:]):
                        for j in range(len(aa)):
                            l=(j+1)%len(aa);p,q,r,t=xyz(aa[j],dep0),xyz(aa[l],dep0),xyz(bb[l],dep1),xyz(bb[j],dep1)
                            faces.extend([[p,q,r],[p,r,t]])
                    for t in base.shapely.constrained_delaunay_triangles(Polygon(control_profiles[-1][0])).geoms:
                        faces.append([xyz(q,CONTROL_DEPTH) for q in list(orient(t,1).exterior.coords)[:3]])
            else:
                q=np.array([[*a,z0],[*b,z0],[*c,z1],[*d,z1]])
                faces.extend([q[[0,1,2]],q[[0,2,3]]])
    # Single continuous unibody: two back apertures connect to the plateau
    # shoulder and blind seat. Shared boundaries, no overlapping rear slab.
    def join(a,b,za,zb):
        for j in range(len(a)):
            k=(j+1)%len(a);q=np.array([[*a[j],za],[*a[k],za],[*b[k],zb],[*b[j],zb]])
            faces.extend([q[[0,1,2]],q[[0,2,3]]])
    prev=plateau;last=Z
    for u in np.linspace(1/16,1,16):
        q=legacy.ring_outline(cfg['plateau'],3.8*u)
        z=Z+legacy.PLATEAU_HEIGHT*(.5-.5*math.cos(math.pi*u))
        join(prev,q,last,z);prev,last=q,z
    cuts=[(Point(*FLASH).buffer(3.40,quad_segs=32),.34),
          (Point(*LIDAR).buffer(3.325,quad_segs=32),.22),
          (Point(*MIC).buffer(cfg['mic_diameter']/2,quad_segs=32),.25)]
    assert all(Polygon(prev).contains(q) for q,d in cuts)
    faces+=list(base.triangulate(Polygon(prev,[q.exterior.coords for q,d in cuts]),last))
    for q,d in cuts:
        ring=np.array(orient(q,-1).exterior.coords)[:-1]
        join(ring,ring,PLATEAU-d,PLATEAU)
        faces.extend(base.triangulate(q,PLATEAU-d))
    floor=legacy.ring_outline(INSERT,.075);join(seat,floor,Z,Z-POCKET_DEPTH)
    faces+=list(base.triangulate(Polygon(floor),Z-POCKET_DEPTH))
    return base.mesh(faces)


def radial_profile(points,tolerance=.006):
    """Simplify only meridian curves, preserving endpoints and sharp corners.
    Maximum sampled point-to-chord error is measured in construction mm.
    """
    p=np.asarray(points,float)
    def reduce(a,b):
        if b<=a+1:return [a,b]
        v=p[b]-p[a];d=float(v@v)
        q=p[a+1:b];t=np.clip((q-p[a])@v/d,0,1) if d else np.zeros(len(q))
        err=np.linalg.norm(q-p[a]-t[:,None]*v,axis=1);i=int(np.argmax(err))+a+1
        if err.max()>tolerance:return reduce(a,i)[:-1]+reduce(i,b)
        return [a,b]
    return [tuple(p[i]) for i in reduce(0,len(p)-1)]


def radial_segments(radius,error=.008):
    # Inscribed polygon sagitta <= error; multiples of 4 preserve extents.
    return max(16,4*math.ceil(math.pi/math.acos(1-min(error/radius,.9))/4))


def build(color='orange',screen='off'):
    if color not in FINISH or screen not in ('off','on'):raise ValueError('invalid variant')
    # Keep unaffected port interiors, fasteners, and structural parts from the exact previous profile.
    s=max_profile.build(color,screen)
    back,metal=FINISH[color]
    mat=lambda name,rgb,m=0.,r=.35:material(color+'_'+name,rgb,m,r)
    frame=mat('satin_anodized_aluminum',metal,.44,.41)
    albedo,mr=satin_maps();frame.baseColorTexture=albedo;frame.metallicRoughnessTexture=mr;frame.metallicFactor=1.;frame.roughnessFactor=1.
    button=mat('aluminum_controls',metal,.44,.40)
    glass=mat('matte_rear_glass',back,0.,.43)
    pigment,glass_mr=etched_glass_maps();glass.baseColorTexture=pigment;glass.metallicRoughnessTexture=glass_mr;glass.roughnessFactor=1.
    rim=mat('machined_aluminum_rims',metal,.64,.27)
    frontglass=mat('ceramic_shield',(8,11,15),0.,.12)
    sensor=mat('sensor_mask',(3,5,8),0.,.16)
    dark=mat('recess',(12,14,18),0.,.62)
    def put(name,m,material,loc=(0,0,0),rot=None):
        if rot is not None:m.apply_transform(trimesh.transformations.rotation_matrix(*rot))
        m.apply_translation(loc);m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material)
        if name in s.geometry:s.geometry[name]=m
        else:s.add_geometry(m,node_name=name,geom_name=name)
    def ring(name,p,material,loc,rot=None,n=128):
        # Shared angular lattice prevents gaps between mated optical rings.
        if name.startswith('Lens '):
            p=radial_profile(p);n=72
        elif name=='Flash diffuser':
            n=48  # preserve fine concentric relief, not merely its envelope
        else:
            p=radial_profile(p);n=min(n,radial_segments(max(r for r,z in p)))
        put(name,base.revolved(p,n),material,loc,rot)
    def plate(name,w,h,r,z0,z1,b,material,loc=(0,0,0),rot=None):
        b=min(b,(z1-z0)*.49,r*.7)
        profiles=[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]
        n=max(5,radial_segments(r)//4);loops=[base.outline(w-2*d,h-2*d,r-d,n) for z,d in profiles]
        faces=list(base.triangulate(Polygon(loops[0]),z0,True))+list(base.triangulate(Polygon(loops[-1]),z1))
        for (a,bb),(lo,hi) in zip(zip(profiles,profiles[1:]),zip(loops,loops[1:])):
            for i in range(len(lo)):
                j=(i+1)%len(lo);q=np.array([[*lo[i],a[0]],[*lo[j],a[0]],[*hi[j],bb[0]],[*hi[i],bb[0]]]);faces.extend([q[[0,1,2]],q[[0,2,3]]])
        put(name,base.mesh(faces),material,loc,rot)
    put(SHELL,frame_mesh(),frame)
    for i,x in enumerate(PORTS,1):
        put('Acoustic grille '+str(i),grille(cfg['grille_radius']),mat('acoustic_mesh',(38,41,43),.35,.53),(x,-H/2+.24,0),(math.pi/2,[1,0,0]))
    m=s.geometry[SHELL];m.visual=TextureVisuals(uv=body_uv(m.vertices),material=frame)
    for name,side,y,length,width in CONTROLS:
        rot=(side*math.pi/2,[0,1,0]);loc=(side*W/2,y,0)
        gasket=rounded(width+.25,length+.25,(width+.25)/2-.015).difference(rounded(width+.06,length+.06,(width+.06)/2-.015))
        put(name+' gasket',extrude(gasket,-.26,-.035),mat('button_gasket',(43,44,45),0,.55),loc,rot)
        plate(name,width,length,width/2-.025,-.12,.45,.16,button,loc,rot)
    w,h,r,x,y=INSERT
    put('Rear Ceramic Shield insert',base.loft(w-.20,h-.20,r-.10,[(Z-POCKET_DEPTH+.03,.07),(Z-POCKET_DEPTH+.09,0),(Z-.09,0),(Z-.025,.065)]),glass,(x,y,0))
    m=s.geometry['Rear Ceramic Shield insert'];m.visual=TextureVisuals(uv=legacy.family.display_uv(m.vertices,(GW,GH)),material=glass)
    # Top window fits a real blind recess instead of a surface overlay.
    put('Top RF window',extrude(rounded(RF_WIDTH-.10,RF_HEIGHT-.10,(RF_HEIGHT-.10)/2-.02),-.17,-.014),mat('rf_dielectric',tuple(round(c*.85) for c in metal),0,.45),(0,H/2,0),(-math.pi/2,[1,0,0]))
    active=rounded(DW,DH,DR);island=rounded(20.76,6.07,3.025,0,ISLAND);slit=rounded(14.20,.36,.175,0,RECEIVER)
    litmat=s.geometry['OLED active area'].visual.material if screen=='on' else frontglass
    put('Front black glass',apertured(GW,GH,GR,-Z,-Z+.135,[active,slit]),frontglass)
    put('OLED active area',extrude(active.difference(island),-Z,-Z+.135),litmat)
    if screen=='on':
        m=s.geometry['OLED active area'];m.visual=TextureVisuals(uv=legacy.family.display_uv(m.vertices,(DW,DH)),material=litmat)
    selfie=Point(7.1,ISLAND).buffer(1.05,quad_segs=24)
    put('Dynamic Island sensor mask',extrude(island.difference(selfie),-Z,-Z+.135),frontglass if screen=='off' else sensor)
    front=(math.pi,[1,0,0])
    ring('Front camera optical glass',[(.42,0),(1.05,0),(1.05,.135),(.96,.119),(.72,.106),(.42,.095)],mat('selfie_glass',(9,15,23),0,.12),(7.1,ISLAND,-Z+.135),front,96)
    ring('Front camera pupil',[(0,0),(.42,0),(.42,.095),(.36,.106),(.22,.116),(0,.122)],mat('selfie_pupil',(16,27,42),0,.07),(7.1,ISLAND,-Z+.135),front,96)
    plate('Receiver slit',14.18,.34,.165,-Z+.045,-Z+.065,.007,dark,(0,RECEIVER,0))
    for name in list(s.geometry):
        if name.startswith('Receiver mesh ') or name.startswith('Lens ') or name.startswith('Flash Fresnel lip '):s.delete_geometry(name)
    receiver_mesh=Polygon(base.outline(14.08,.29,.14),[Point(-6.72+i*.48,0).buffer(.065,quad_segs=2).exterior.coords for i in range(29)])
    put('Receiver perforated grille',extrude(receiver_mesh,0,.025),mat('receiver_mesh',(45,49,54),.25,.60),(0,RECEIVER,-Z+.04),front)
    for i,((x,y),pupil,shoulder) in enumerate(zip(LENSES,PUPILS,SHOULDERS),1):
        p=f'Lens {i} '
        # Shared boundary radii/depths on the rim, baffle, well and objective.
        # Machined rim and well are taller than on 15 Pro, but not wider.
        # Smooth eased shoulders, shared adjacent radial boundaries.
        def scaled(p):return [(r,z*LENS_SCALE) for r,z in p]
        ring(p+'aluminum rim',scaled([(7.16,0),(7.68,0),(7.78,.025),(7.91,.09),(8.03,.19),(8.085,.27),(8.10,.36),(8.10,1.38),(8.085,1.45),(8.04,1.52),(7.96,1.60),(7.88,1.67),(7.79,1.73),(7.35,1.73),(7.29,1.70),(7.22,1.64),(7.14,1.54),(7.08,.22)]),rim,(x,y,PLATEAU))
        zbase=PLATEAU+.40*LENS_SCALE
        outer=6.98
        ring(p+'black surround',scaled([(outer,0),(7.088181818,0),(7.14,1.14),(outer,1.09)]),mat('optical_baffle',(8,10,14),.12,.28),(x,y,zbase))
        well=[(shoulder,0),(outer,0)]
        for r in np.linspace(outer,shoulder,36):
            t=(r-shoulder)/(outer-shoulder);q=min(1.,t/.44)
            well.append((r,.28+.79*q*q*(3-2*q)+.02*t))
        ring(p+'optical well',scaled(well),mat('optical_well',(4,6,9),.012,.55),(x,y,zbase))
        inner=[(pupil,0),(shoulder,0)]
        for r in np.linspace(shoulder,pupil,28):
            t=(shoulder-r)/(shoulder-pupil);inner.append((r,.28+.22*t+.18*t*t))
        ring(p+'coated objective',scaled(inner),mat('coated_objective_'+str(i),(18,25,39),.16,.13),(x,y,zbase))
        dome=[(0,0),(pupil,0)]+[(r,.68+.34*(1-(r/pupil)**2)) for r in np.linspace(pupil,0,32)]
        ring(p+'inner lens',scaled(dome),mat('lens_'+str(i),(25,36,55),.22,.085),(x,y,zbase))
    fx,fy=FLASH
    # Flush machined seat, thin bezel and single shallow optical diffuser.
    for name in list(s.geometry):
        if name.startswith(('Flash ','LiDAR ','Rear microphone ')):s.delete_geometry(name)
    ring('Flash bezel',[(3.01,0),(3.40,0),(3.40,.34),(3.28,.365),(3.01,.35)],mat('flash_ring',tuple(min(255,round(c*1.10)) for c in back),.15,.29),(fx,fy,PLATEAU-.34))
    diffuser=[(0,0),(3.01,0)]
    for r in np.linspace(3.01,0,57):
        t=r/3.01;diffuser.append((r,.35+.085*(1-t*t)+.002*math.sin(math.pi*t)**2*math.sin(2*math.pi*r/.37)))
    flash_mat=mat('frosted_flash',(255,255,255),0,.34);flash_mat.baseColorTexture=flash_pigment()
    ring('Flash diffuser',diffuser,flash_mat,(fx,fy,PLATEAU-.34),n=128)
    m=s.geometry['Flash diffuser'];m.visual=TextureVisuals(uv=flash_uv(m.vertices),material=flash_mat)
    lx,ly=LIDAR
    ring('LiDAR surround',[(3.11,0),(3.325,0),(3.325,.22),(3.23,.219),(3.11,.202)],mat('lidar_seal',(39,37,35),.10,.37),(lx,ly,PLATEAU-.22))
    ring('LiDAR cover',[(0,0),(3.11,0),(3.11,.202),(2.80,.205),(0,.208)],mat('lidar_dark_window',(12,11,15),.03,.22),(lx,ly,PLATEAU-.22))
    mx,my=MIC
    ring('Rear microphone rim',[(.30,0),(cfg['mic_diameter']/2,0),(cfg['mic_diameter']/2,.25),(.49,.235),(.30,.20)],mat('mic_rim',metal,.65,.30),(mx,my,PLATEAU-.25))
    ring('Rear microphone aperture',[(0,0),(.30,0),(.30,.025),(0,.025)],dark,(mx,my,PLATEAU-.25),n=128)
    # Camera Control: the frame itself owns the chamfer; only a fitted seal
    # and sapphire body occupy the blind pocket. No floating polished overlay.
    s.delete_geometry('Camera Control polished chamfer')
    loc=(-W/2,CONTROL_Y,0);rot=(-math.pi/2,[0,1,0])
    outline=rounded(CONTROL_W-.018,CONTROL_L-.018,(CONTROL_W-.018)/2-.005)
    insert=rounded(CONTROL_W-.14,CONTROL_L-.14,(CONTROL_W-.14)/2-.005)
    put('Camera Control gasket',extrude(outline.difference(insert),-.172,-.075),mat('control_seal',(21,24,29),0,.58),loc,rot)
    plate('Camera Control sapphire',CONTROL_W-.14,CONTROL_L-.14,(CONTROL_W-.14)/2-.015,-.172,-.004,.045,mat('control_sapphire',tuple(round(.78*m+.22*b) for m,b in zip(metal,back)),.10,.20),loc,rot)
    # Eject port seats in a real tray aperture, not a painted point.
    for n in ('SIM tray perimeter','SIM eject mark'):s.delete_geometry(n)
    side=(math.pi/2,[0,1,0]);loc=(W/2,SIM_Y,0)
    outer=rounded(SIM_W+.10,SIM_L+.10,(SIM_W+.10)/2-.015)
    tray=rounded(SIM_W-.12,SIM_L-.12,(SIM_W-.12)/2-.015)
    put('SIM tray gasket',extrude(outer.difference(tray),-.29,-.055),dark,loc,side)
    hole=Point(0,SIM_EJECT_Y-SIM_Y).buffer(.37,quad_segs=16)
    put('SIM tray',extrude(tray.difference(hole),-.19,-.018),button,loc,side)
    ring('SIM eject recess',[(0,0),(.35,0),(.35,.023),(0,.023)],dark,(W/2-.29,SIM_EJECT_Y,0),side,48)
    dielectric=mat('antenna_dielectric',tuple(round(c*.79) for c in metal),0,.48)
    for i,(nx,ny,c) in enumerate(cfg['antennas'],1):
        put('Antenna separator '+str(i),edge_band(nx,ny,c,.72),dielectric)
    # Color-matched connector interior and fasteners, not exposed silver on orange.
    s.geometry['USB connector inner sleeve'].visual=TextureVisuals(material=mat('usb_anodized_sleeve',tuple(round(c*.83) for c in metal),.58,.34))
    s.geometry['USB tongue'].visual=TextureVisuals(material=mat('usb_polymer_tongue',tuple(round(c*.55) for c in metal),0,.45))
    for name in s.geometry:
        if name.startswith('Bottom fastener '):
            s.geometry[name].visual=TextureVisuals(material=mat('color_matched_fastener',metal,.59,.36))
    return s


def body_uv(v):
    # Rear and side share a neutral grain; planar projection across unibody.
    return np.clip(np.column_stack((.5+v[:,0]/(W/1000),.5+v[:,2]/(H/1000))),0,1)


def glb_scene(s):
    t=s.copy()
    for name,m in list(t.geometry.items()):
        shaded=trimesh.graph.smooth_shade(m,angle=math.radians(35),facet_minarea=15)
        uv=flash_uv(shaded.vertices) if name=='Flash diffuser' else body_uv(shaded.vertices) if name==SHELL else legacy.family.display_uv(shaded.vertices,(GW,GH) if name=='Rear Ceramic Shield insert' else (DW,DH)) if m.visual.uv is not None else None
        shaded.visual=TextureVisuals(uv=uv,material=m.visual.material);t.geometry[name]=shaded
    t.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]));return t
def validate(s):return max_profile.validate(s)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=FINISH,default='orange');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone17promax-v2.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
