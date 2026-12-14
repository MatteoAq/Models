"""R008A v2.1 optimized exterior: vertical dual optics, Camera Control, international SIM.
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
import model as legacy
base=legacy.family.base
W,H,D=legacy.W,legacy.H,legacy.D
DW,DH=legacy.DW,legacy.DH
GW,GH=legacy.GW,legacy.GH
CORNER=legacy.PROFILE["corner"]
GR=CORNER-1
DR=legacy.PROFILE["display_corner"]
Z=D/2
PLATEAU=Z+1.78
RIM_TOP=Z+3.45
FRAME=legacy.FRAME
PORTS=legacy.PORTS
SCREWS=legacy.PROFILE["screws"]
LENSES=legacy.LENSES
ISLAND=H/2-legacy.PROFILE["island_from_top"]
RECEIVER=H/2-legacy.PROFILE["receiver_from_top"]
CENTER=((1.18+26.06)/2-W/2,H/2-(1.34+43.62)/2)
FOOTPRINT=(24.88,42.28,12.4)
INSET=2.70
FLASH=(30.41-W/2,H/2-22.48)
MIC=(20.54-W/2,H/2-22.48)
CONTROLS=tuple((name,side,H/2-y,length,width) for name,side,y,length,width in (('Power',-1,55.32,17.70,2.66),('Action',1,34.08,6.90,2.66),('Volume up',1,48.23,11.20,2.66),('Volume down',1,62.43,11.20,2.66)))
SIM_Y=H/2-105.66
SIM_L,SIM_W=19.64,2.56
SIM_EJECT_Y=SIM_Y-7.65
CONTROL_Y=legacy.CONTROL_Y
CONTROL_W,CONTROL_L,CONTROL_DEPTH=3.03,17.10,.18
CONTROL_CHAMFER=.63 # 4.54 mm flat band
PUPILS=(1.90,1.45)
SHOULDERS=(3.45,3.10)
FINISH=legacy.COLORS

def etched_glass_maps():
    """Neutral fine-grain pigment and roughness for etched rear glass.
    No painted directional illumination; surface colour still comes from finish.
    """
    rng=np.random.default_rng(1606)
    noise=rng.normal(0,1,(1024,512))
    soft=.58*noise+.14*np.roll(noise,1,axis=0)+.14*np.roll(noise,1,axis=1)+.14*np.roll(noise,-1,axis=1)
    lum=np.clip(252+1.5*soft,245,255).astype('uint8')
    pigment=Image.fromarray(np.broadcast_to(lum[:,:,None],(*lum.shape,3)).copy())
    mr=np.empty((*lum.shape,3),dtype='uint8');mr[:,:,0]=255;mr[:,:,1]=np.clip(112+3.0*soft,103,122).astype('uint8');mr[:,:,2]=0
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
    return np.clip(np.column_stack((.5+(vertices[:,0]*1000-x)/5.64,.5+(vertices[:,2]*1000-y)/5.64)),0,1)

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
    faces+=list(base.triangulate(Polygon(rings[-1]),FRAME[-1][0]))
    pockets={(0,-1):[(rounded(8.7,2.65,1.31),2.1)]+[(Point(x,0).buffer(.675,quad_segs=12),.9) for x in PORTS],(-1,0):[],(1,0):[]}
    for name,side,y,length,width in CONTROLS:
        pockets[side,0].append((rounded(length+.28,width+.28,(width+.28)/2-.015,side*y,0),.28))
    pockets[1,0].append((rounded(SIM_L+.14,SIM_W+.14,(SIM_W+.14)/2-.015,SIM_Y,0),.32))
    outer=control_loop(CONTROL_CHAMFER)
    # A shallow near-linear 16-degree chamfer with eased ends, not a step.
    control_profiles=[(outer,0),(control_loop(.54),.008),(control_loop(.08),.156),(control_loop(0),CONTROL_DEPTH)]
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
    return base.mesh(faces)


def plateau_mesh():
    """One smooth shoulder with real blind seat for the rear microphone."""
    w,h,r=FOOTPRINT
    prof=[(Z-.135,0)]+[(Z+1.78*(.5-.5*math.cos(math.pi*t/20)),INSET*t/20) for t in range(21)]
    loops=[base.outline(w-2*d,h-2*d,r-d) for z,d in prof]
    cx,cy=CENTER
    cuts=[(Point(MIC[0]-cx,MIC[1]-cy).buffer(.50,quad_segs=radial_segments(.50)//4),.20)]
    top=Polygon(loops[-1]);assert all(top.contains(q) for q,d in cuts)
    cap=Polygon(top.exterior.coords,[q.exterior.coords for q,d in cuts])
    assert cap.is_valid
    faces=list(base.triangulate(Polygon(loops[0]),prof[0][0],True))+list(base.triangulate(cap,PLATEAU))
    def walls(low,high,a,b):
        for i in range(len(low)):
            j=(i+1)%len(low);q=np.array([[*low[i],a],[*low[j],a],[*high[j],b],[*high[i],b]])
            faces.extend([q[[0,1,2]],q[[0,2,3]]])
    for i in range(len(prof)-1):walls(loops[i],loops[i+1],prof[i][0],prof[i+1][0])
    for q,d in cuts:
        ring=np.array(orient(q,-1).exterior.coords)[:-1]
        walls(ring,ring,PLATEAU-d,PLATEAU)
        faces.extend(base.triangulate(q,PLATEAU-d))
    return base.mesh(faces)


def radial_segments(radius,error=.008):
    return max(16,4*math.ceil(math.pi/math.acos(1-min(error/radius,.9))/4))


def small_loft(w,h,r,profiles):
    n=max(6,min(20,radial_segments(r,.005)//4))
    loops=[base.outline(w-2*i,h-2*i,r-i,n=n) for z,i in profiles]
    faces=list(base.triangulate(Polygon(loops[0]),profiles[0][0],True))
    faces+=list(base.triangulate(Polygon(loops[-1]),profiles[-1][0]))
    for (low,high),((z0,_),(z1,_)) in zip(zip(loops,loops[1:]),zip(profiles,profiles[1:])):
        for j in range(len(low)):
            k=(j+1)%len(low)
            q=np.array([[*low[j],z0],[*low[k],z0],[*high[k],z1],[*high[j],z1]])
            faces.extend([q[[0,1,2]],q[[0,2,3]]])
    return base.mesh(faces)


def simplify_profile(points,tolerance=.004):
    # Retain sharp transitions and all boundary endpoints via bounded chord error.
    a=np.asarray(points,dtype=float)
    def reduce(p):
        if len(p)<3:return p
        d=p[-1]-p[0];den=float(d@d)
        q=p[0]+np.clip((p-p[0])@d/den,0,1)[:,None]*d if den else p[0]
        e=np.linalg.norm(p-q,axis=1);i=int(e.argmax())
        if e[i]<=tolerance:return p[[0,-1]]
        return np.concatenate([reduce(p[:i+1])[:-1],reduce(p[i:])])
    return [tuple(x) for x in reduce(a)]


def optimized_acoustic_grille(radius=.61):
    holes=[]
    for i in range(-3,4):
        for j in range(-3,4):
            x=(i+.5*(j%2))*.225;y=j*.225*math.sqrt(3)/2
            if math.hypot(x,y)<radius-.115:
                holes.append(Point(x,y).buffer(.067,quad_segs=2).exterior.coords)
    return extrude(Polygon(Point(0,0).buffer(radius,quad_segs=12).exterior.coords,holes),0,.07)


def build(color='sage',screen='off'):
    if color not in FINISH or screen not in ('off','on'):raise ValueError('invalid variant')
    # Keep unaffected port interiors, fasteners, and structural parts from the exact previous profile.
    s=legacy.build(color,screen)
    back,metal,mesa=FINISH[color]
    mesa=tuple(round(.50*a+.50*b) for a,b in zip(mesa,back))
    mat=lambda name,rgb,m=0.,r=.35:material(color+'_'+name,rgb,m,r)
    frame=mat('satin_anodized_aluminium',metal,.82,.38)
    button=mat('aluminium_controls',metal,.80,.36)
    glass=mat('colour_infused_matte_glass',back,0.,.43)
    pigment,glass_mr=etched_glass_maps();glass.baseColorTexture=pigment;glass.metallicRoughnessTexture=glass_mr;glass.roughnessFactor=1.
    plateau=mat('tinted_camera_glass',mesa,0.,.255)
    rim_color=tuple(round(.48*m+.52*b) for m,b in zip(metal,back))
    rim=mat('machined_aluminium_rims',rim_color,.83,.24)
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
        if name.startswith('Lens ') and name.endswith('aluminium rim'):p=[(r,z+.04*max(0.,(z-1.45)/.18)) for r,z in p]
        if name.startswith('Lens '):n=radial_segments(8.)
        elif name.startswith('Front camera '):n=96
        elif name.startswith('Flash '):n=radial_segments(3.14)
        elif name.startswith('Rear microphone '):n=radial_segments(.50)
        else:n=min(n,radial_segments(max(r for r,z in p)))
        put(name,base.revolved(list(p),n),material,loc,rot)
    def plate(name,w,h,r,z0,z1,b,material,loc=(0,0,0),rot=None):
        b=min(b,(z1-z0)*.49,r*.7)
        put(name,small_loft(w,h,r,[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]),material,loc,rot)
    put('Aluminium enclosure',frame_mesh(),frame)
    for name,side,y,length,width in CONTROLS:
        rot=(side*math.pi/2,[0,1,0]);loc=(side*W/2,y,0)
        gasket=rounded(width+.25,length+.25,(width+.25)/2-.015).difference(rounded(width+.06,length+.06,(width+.06)/2-.015))
        put(name+' gasket',extrude(gasket,-.26,-.035),mat('button_gasket',(43,44,45),0,.55),loc,rot)
        plate(name,width,length,width/2-.025,-.12,.45,.16,button,loc,rot)
    cx,cy=CENTER
    footprint=rounded(*FOOTPRINT,cx,cy)
    # Matching aperture, not a second plate covering an intact rear panel.
    flash_hole=Point(*FLASH).buffer(3.14,quad_segs=radial_segments(3.14)//4)
    put('Rear matte glass',apertured(GW,GH,GR,Z-.135,Z,[footprint,flash_hole],bevel=.025),glass)
    m=s.geometry['Rear matte glass'];m.visual=TextureVisuals(uv=legacy.family.display_uv(m.vertices,(GW,GH)),material=glass)
    put('Vertical camera glass plateau',plateau_mesh(),plateau,(cx,cy,0))
    active=rounded(DW,DH,DR);island=rounded(20.74,6.07,3.025,0,ISLAND);slit=rounded(14.20,.36,.175,0,RECEIVER)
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
        ring(p+'aluminium rim',[(7.16,0),(7.63,0),(7.73,.02),(7.84,.06),(7.92,.13),(7.975,.22),(8.0,.34),(8.0,1.30),(7.996,1.36),(7.976,1.42),(7.94,1.49),(7.89,1.55),(7.82,1.60),(7.75,1.63),(7.32,1.63),(7.26,1.61),(7.20,1.56),(7.15,1.49),(7.13,1.45),(7.09,.22)],rim,(x,y,PLATEAU))
        # The same radius/depth is used by each neighboring exterior profile.
        zbase=PLATEAU+.40
        outer=6.98
        rbase=7.09+(7.13-7.09)*(.40-.22)/(1.45-.22)
        ring(p+'black surround',[(outer,0),(rbase,0),(7.13,1.05),(outer,1.00)],mat('optical_baffle',(8,10,14),.12,.28),(x,y,zbase))
        well=[(shoulder,0),(outer,0)]
        for r in np.linspace(outer,shoulder,36):
            t=(r-shoulder)/(outer-shoulder);q=min(1.,t/.57)
            well.append((r,.24+.72*q*q*(3-2*q)+.04*t))
        ring(p+'optical well',well[:2]+simplify_profile(well[2:]),mat('optical_well',(6,8,11),.015,.43),(x,y,zbase))
        inner=[(pupil,0),(shoulder,0)]
        for r in np.linspace(shoulder,pupil,28):
            t=(shoulder-r)/(shoulder-pupil);inner.append((r,.24+.18*t+.20*t*t))
        ring(p+'coated objective',inner[:2]+simplify_profile(inner[2:]),mat('coated_objective_'+str(i),(15,22,33),.16,.14),(x,y,zbase))
        dome=[(0,0),(pupil,0)]+[(r,.62+.40*(1-(r/pupil)**2)) for r in np.linspace(pupil,0,32)]
        ring(p+'inner lens',dome[:2]+simplify_profile(dome[2:]),mat('lens_'+str(i),(24,35,53),.24,.085),(x,y,zbase))
    fx,fy=FLASH
    # The flash sits outside the capsule, in its own matched glass aperture.
    ring('Flash bezel',[(2.82,0),(3.14,0),(3.14,.135),(3.06,.153),(2.82,.145)],mat('flash_ring',tuple(round(.60*b+.40*m) for b,m in zip(back,metal)),.35,.27),(fx,fy,Z-.135))
    diffuser=[(0,0),(2.82,0)]
    for r in np.linspace(2.82,0,113):
        t=r/2.82;diffuser.append((r,.145+.065*(1-t*t)+.0028*math.sin(math.pi*t)**2*math.sin(2*math.pi*r/.37)))
    flash_mat=mat('frosted_flash',(255,255,255),0,.34)
    flash_mat.baseColorTexture=flash_pigment()
    ring('Flash diffuser',diffuser[:2]+simplify_profile(diffuser[2:],.00025),flash_mat,(fx,fy,Z-.135),n=128)
    m=s.geometry['Flash diffuser'];m.visual=TextureVisuals(uv=flash_uv(m.vertices),material=flash_mat)
    mx,my=MIC
    ring('Rear microphone rim',[(.29,0),(.50,0),(.50,.20),(.40,.19),(.29,.15)],mat('mic_rim',mesa,.25,.30),(mx,my,PLATEAU-.20))
    ring('Rear microphone aperture',[(0,0),(.29,0),(.29,.025),(0,.025)],dark,(mx,my,PLATEAU-.20),n=128)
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
    for i,(nx,ny,c) in enumerate(legacy.PROFILE["antennas"],1):
        put('Antenna separator '+str(i),edge_band(nx,ny,c,.72),dielectric)
    # Same perforation positions and material; reduced circle sampling.
    for i,x in enumerate(PORTS,1):
        name='Acoustic grille '+str(i)
        put(name,optimized_acoustic_grille(),s.geometry[name].visual.material,(x,-H/2+.24,0),(math.pi/2,[1,0,0]))
    return s


def glb_scene(s):
    t=s.copy()
    for name,m in list(t.geometry.items()):
        shaded=trimesh.graph.smooth_shade(m,angle=math.radians(35),facet_minarea=15)
        uv=flash_uv(shaded.vertices) if name=='Flash diffuser' else legacy.family.display_uv(shaded.vertices,(GW,GH) if name=='Rear matte glass' else (DW,DH)) if m.visual.uv is not None else None
        shaded.visual=TextureVisuals(uv=uv,material=m.visual.material);t.geometry[name]=shaded
    t.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]));return t
def validate(s):return legacy.validate(s)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--color',choices=FINISH,default='sage');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone17-v21.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
