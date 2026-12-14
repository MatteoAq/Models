"""R003 v2.1 optimized exterior revision; preserve the shared 13/14 kernel.
Derived from the verified R002 exterior approach with iPhone 14-specific geometry.
All geometry is procedural. Dimensions in mm; export in metres, Y-up.
"""
import argparse
import math
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Polygon, Point
from shapely.geometry.polygon import orient
from shapely.affinity import translate
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals
import model as legacy
base=legacy.family

P=legacy.PROFILE
W,H,D=P.dimensions
Z=D/2
DW,DH=P.display
GW,GH,GR,GT=P.glass
COLORS=P.colors
FRAME=P.frame_profile
CAMERA_CENTER=(18.525-W/2,H/2-18.525)
CAMERA_BASE=34.75
CAMERA_TOP=30.09
CAMERA_RADIUS=10.7
PORT_X=tuple(x-W/2 for x in P.port_x)
LENS_CENTERS=tuple((x-W/2,H/2-y) for x,y in P.lens_centers)
CONTROLS=tuple((name,side,H/2-pos,length,width) for name,side,pos,length,width in zip(('Power','Volume up','Volume down'),(-1,1,1),P.control_positions,P.control_lengths,(2.65,2.60,2.60)))
SILENT=H/2-P.control_positions[3]
SIM=H/2-P.control_positions[4]


def rounded(w,h,r,x=0,y=0):
    return translate(Polygon(base.outline(w,h,r)),xoff=x,yoff=y)


def mat(name,rgb,metal=0.,rough=.35):
    c=np.asarray(rgb,dtype=float)/255
    linear=np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4)
    return PBRMaterial(name=name,baseColorFactor=[*linear,1],metallicFactor=metal,roughnessFactor=rough)


def camera_uv(vertices):
    # Authored coordinates are X, -depth, Y in metres.
    return np.clip(.5+(vertices[:,[0,2]]*1000-np.array(CAMERA_CENTER))/CAMERA_BASE,0,1)


def camera_surface(color,back,tint):
    """Continuous procedural tint and microfacet roughness over the shoulder.

    No baked lighting: only pigment and roughness maps from the same rounded
    rectangle distance field that defines the projected solid.
    """
    from PIL import Image
    n=512
    yy,xx=np.mgrid[0:n,0:n]
    x=(xx+.5)/n*CAMERA_BASE-CAMERA_BASE/2
    y=(yy+.5)/n*CAMERA_BASE-CAMERA_BASE/2
    qx=np.abs(x)-(CAMERA_BASE/2-CAMERA_RADIUS)
    qy=np.abs(y)-(CAMERA_BASE/2-CAMERA_RADIUS)
    distance=-(np.hypot(np.maximum(qx,0),np.maximum(qy,0))+np.minimum(np.maximum(qx,qy),0)-CAMERA_RADIUS)
    t=np.clip((distance-.25)/2.10,0,1)
    t=t*t*(3-2*t)
    rgb=np.round(np.array(back)[None,None,:]*(1-t[:,:,None])+np.array(tint)[None,None,:]*t[:,:,None]).astype('uint8')
    orm=np.zeros((n,n,3),dtype='uint8');orm[:,:,0]=255;orm[:,:,1]=np.round((.13+.24*t)*255).astype('uint8')
    return PBRMaterial(name=color+'_continuous_camera_glass',baseColorFactor=[1.,1.,1.,1.],baseColorTexture=Image.fromarray(rgb),metallicRoughnessTexture=Image.fromarray(orm),metallicFactor=0.,roughnessFactor=1.)


def flash_uv(vertices):
    center=np.array([P.flash[0]-W/2,H/2-P.flash[1]])
    return np.clip(.5+(vertices[:,[0,2]]*1000-center)/5.56,0,1)


def flash_surface(color):
    """Frosted diffuser pigment, not painted lighting or a pair of exposed LEDs."""
    from PIL import Image
    n=256; yy,xx=np.mgrid[0:n,0:n]
    x=(xx+.5)/n*2-1; y=(yy+.5)/n*2-1; r=np.hypot(x,y)
    center=np.exp(-((r/.29)**2))
    ring=np.cos(2*np.pi*r*10)*np.clip(r/.16,0,1)*np.clip((1-r)/.13,0,1)
    warm=np.exp(-(((x+.17)/.24)**2+(y/.27)**2))
    cool=np.exp(-(((x-.17)/.23)**2+(y/.27)**2))
    rgb=np.broadcast_to(np.array([227.,225.,217.]),(n,n,3)).copy()
    rgb+=center[:,:,None]*np.array([3.,1.,-5.])+ring[:,:,None]*1.45
    rgb+=warm[:,:,None]*np.array([5.,1.,-10.])+cool[:,:,None]*np.array([-2.,2.,5.])
    return PBRMaterial(name=color+'_frosted_flash_diffuser',baseColorFactor=[1.,1.,1.,1.],baseColorTexture=Image.fromarray(np.round(np.clip(rgb,0,255)).astype('uint8')),metallicFactor=0.,roughnessFactor=.31)


def frame_mesh():
    """Closed metal enclosure, with actual blind recesses in the straight walls."""
    rings=[base.outline(W-2*i,H-2*i,P.corner-i) for z,i in FRAME]
    faces=list(base.triangulate(Polygon(rings[0]),FRAME[0][0],True))
    faces+=list(base.triangulate(Polygon(rings[-1]),FRAME[-1][0]))
    pw,ph,pr,dep=P.connector
    pockets={(0,-1):[(rounded(pw,ph,pr),dep)]+[(Point(x,0).buffer(P.acoustic_radius,quad_segs=12),.95) for x in PORT_X],(-1,0):[],(1,0):[]}
    for name,side,y,length,width in CONTROLS:
        pockets[side,0].append((rounded(length+.28,width+.26,(width+.26)/2-.02,side*y,0),.29))
    pockets[1,0].extend([(rounded(P.control_lengths[3]+.20,2.42,1.18,SILENT,0),.36),(rounded(P.control_lengths[4],2.45,1.18,SIM,0),.24)])
    for k,(lo,hi) in enumerate(zip(rings,rings[1:])):
        z0,z1=FRAME[k][0],FRAME[k+1][0]
        for j in range(len(lo)):
            l=(j+1)%len(lo);a,b,c,d=lo[j],lo[l],hi[l],hi[j]
            tangent=(b-a)/np.linalg.norm(b-a);n=np.array([tangent[1],-tangent[0]])
            key=tuple(np.round(n).astype(int))
            if k==4 and key in pockets and np.allclose(n,key,atol=1e-8) and np.linalg.norm(b-a)>10:
                origin=n*(W/2 if key[0] else H/2)
                u0,u1=float(a@tangent),float(b@tangent)
                panel=Polygon([(u0,z0),(u1,z0),(u1,z1),(u0,z1)])
                cuts=pockets[key]
                assert all(panel.contains(poly) for poly,depth in cuts),key
                panel=Polygon(panel.exterior.coords,[poly.exterior.coords for poly,depth in cuts])
                assert panel.is_valid
                def xyz(q,depth=0):return np.array([*(origin+tangent*q[0]-n*depth),q[1]])
                for t in base.shapely.constrained_delaunay_triangles(panel).geoms:
                    faces.append([xyz(q) for q in list(orient(t,1).exterior.coords)[:3]])
                for poly,depth in cuts:
                    loop=list(orient(poly,1).exterior.coords)
                    for u,v in zip(loop,loop[1:]):faces.extend([[xyz(u),xyz(v),xyz(v,depth)],[xyz(u),xyz(v,depth),xyz(u,depth)]])
                    for t in base.shapely.constrained_delaunay_triangles(poly).geoms:faces.append([xyz(q,depth) for q in list(orient(t,1).exterior.coords)[:3]])
            else:
                q=np.array([[*a,z0],[*b,z0],[*c,z1],[*d,z1]])
                faces.extend([q[[0,1,2]],q[[0,2,3]]])
    return base.mesh(faces)


def acoustic_grille(radius):
    holes=[]
    for i in range(-3,4):
        for j in range(-3,4):
            x=(i+.5*(j%2))*.225;y=j*.225*math.sqrt(3)/2
            if math.hypot(x,y)<radius-.115:
                holes.append(Point(x,y).buffer(.067,quad_segs=2).exterior.coords)
    poly=Polygon(Point(0,0).buffer(radius,quad_segs=12).exterior.coords,holes)
    return base.extrude(poly,0,.07)


def small_loft(w,h,r,profiles):
    rings=[base.base.outline(w-2*i,h-2*i,r-i,n=10) for z,i in profiles]
    faces=list(base.triangulate(Polygon(rings[0]),profiles[0][0],True))
    faces+=list(base.triangulate(Polygon(rings[-1]),profiles[-1][0]))
    for k,(lo,hi) in enumerate(zip(rings,rings[1:])):
        z0,z1=profiles[k][0],profiles[k+1][0]
        for j in range(len(lo)):
            l=(j+1)%len(lo);a,b,c,d=lo[j],lo[l],hi[l],hi[j]
            q=np.array([[*a,z0],[*b,z0],[*c,z1],[*d,z1]])
            faces.extend([q[[0,1,2]],q[[0,2,3]]])
    return base.mesh(faces)


def build(color='purple',screen='off'):
    s=base.build(color,screen,profile=P)
    back,metal=COLORS[color]
    material=lambda name,rgb,m=0.,r=.35:mat(color+'_'+name,rgb,m,r)
    frame=material('satin_anodized_aluminium',metal,.80,.36)
    glass=material('polished_tinted_rear_glass',back,0.,.12)
    # The upper mesa has a more diffuse finish than the polished back/shoulder.
    tint={'purple':(231,225,238),'blue':(187,207,225),'midnight':(33,39,47),
          'starlight':(238,234,228),'red':(213,44,55),'yellow':(249,231,145)}[color]
    camera=camera_surface(color,back,tint)
    frontglass=material('front_cover_glass',(7,10,14),0.,.115)
    dark=material('machined_recess',(10,13,16),0.,.58)
    rim=material('machined_camera_ring',metal,.88,.25)
    def put(name,m,material,loc=(0,0,0),rot=None):
        if rot is not None:m.apply_transform(trimesh.transformations.rotation_matrix(*rot))
        m.apply_translation(loc)
        m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        m.visual=TextureVisuals(material=material)
        if name in s.geometry:s.geometry[name]=m
        else:s.add_geometry(m,node_name=name,geom_name=name)
    def ring(name,p,m,loc,rot=None,n=128):
        # Preserve angular alignment at shared optical boundaries. Smaller
        # features have a separate, radius-appropriate angular budget.
        if name.startswith('Lens '):n=72
        elif name=='Flash diffuser':n=64
        elif n==96:n=64
        elif n==64:n=40
        put(name,base.revolved(list(p),n),m,loc,rot)
    def plate(name,w,h,r,z0,z1,b,m,loc=(0,0,0),rot=None):
        b=min(b,(z1-z0)*.49,r*.7)
        put(name,small_loft(w,h,r,[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]),m,loc,rot)
    put('Aluminium enclosure',frame_mesh(),frame)
    # Contiguous back glass and camera shoulder, matching the outer and inner
    # camera-island bounds in the public dimensional drawing, not scaled from 15.
    cx,cy=CAMERA_CENTER
    footprint=rounded(CAMERA_BASE,CAMERA_BASE,CAMERA_RADIUS,cx,cy)
    put('Rear glossy glass',base.apertured_glass(GW,GH,GR,Z-GT-.028,Z,[footprint]),glass)
    inset=(CAMERA_BASE-CAMERA_TOP)/2
    prof=[(Z-GT-.028,0)]+[(Z+P.camera_height*(.5-.5*math.cos(math.pi*t/14)),inset*t/14) for t in range(15)]
    put('Camera glass plateau',base.loft(CAMERA_BASE,CAMERA_BASE,CAMERA_RADIUS,prof),camera,(cx,cy,0))
    m=s.geometry['Camera glass plateau'];m.visual=TextureVisuals(uv=camera_uv(m.vertices),material=camera)
    # A single flush exterior at the front. The panel retains the real notch.
    active=base.display_shape(P)
    rw,rh,ry,rr=P.receiver
    slit=rounded(rw,rh,min(.34,rh*.49),0,H/2-ry)
    litmat=s.geometry['OLED notched active area'].visual.material if screen=='on' else frontglass
    put('Front black glass',base.apertured_glass(GW,GH,GR,-Z,-Z+GT+.028,[active,slit]),frontglass)
    put('OLED notched active area',base.extrude(active,-Z,-Z+GT+.028),litmat)
    if screen=='on':
        m=s.geometry['OLED notched active area'];v=m.vertices
        m.visual=TextureVisuals(uv=np.clip(np.column_stack((.5-v[:,0]/(DW/1000),.5+v[:,2]/(DH/1000))),0,1),material=litmat)
    front=(math.pi,[1,0,0])
    ring('Front camera glass',[(0,0),(1.22,0),(1.22,.004),(.65,.006),(0,.008)],material('selfie_cover',(11,17,25),0,.085),(8.65,H/2-5,-Z),front,96)
    ring('Front camera pupil',[(0,0),(.49,0),(.48,.006),(0,.010)],material('selfie_pupil',(20,33,49),.04,.08),(8.65,H/2-5,-Z-.008),front,64)
    for name in list(s.geometry):
        if name.startswith('Receiver mesh ') or name.startswith('Rear mic perforation ') or name.startswith('Antenna separator '):s.delete_geometry(name)
    plate('Receiver slit',rw-.02,rh-.02,min(.33,(rh-.02)*.49),-Z+.052,-Z+.072,.007,dark,(0,H/2-ry,0))
    receiver=Polygon(base.outline(rw-.06,rh-.06,(rh-.06)/2-.005),[Point(-5.55+i*.30,0).buffer(.065,quad_segs=3).exterior.coords for i in range(38)])
    put('Receiver perforated grille',base.extrude(receiver,0,.027),material('receiver_mesh',(42,47,51),.32,.56),(0,H/2-ry,-Z+.044),front)
    # iPhone 14 lens rims (14.38 mm diameter), 1.57mm rim height and distinct pupil
    # proportions. Annular well and dome share their radial boundaries.
    for i,(x,y) in enumerate(LENS_CENTERS,1):
        prefix=f'Lens {i} ';z=Z+P.camera_height
        ring(prefix+'metal rim',[(6.30,0),(6.84,0),(7.05,.12),(7.19,.28),(7.19,1.30),(7.10,1.46),(6.92,1.57),(6.51,1.57),(6.35,1.47),(6.30,1.25)],rim,(x,y,z))
        ring(prefix+'dark baffle',[(6.03,0),(6.35,0),(6.35,1.47),(6.19,1.39),(6.03,1.23)],material('baffle',(8,12,16),.10,.28),(x,y,z))
        shoulder=3.35 if i==1 else 3.05
        pupil=1.82 if i==1 else 1.26
        depth=z+.46
        well=[(shoulder,0),(6.03,0)]+[(r,.26+.51*((r-shoulder)/(6.03-shoulder))**2*(3-2*(r-shoulder)/(6.03-shoulder))) for r in np.linspace(6.03,shoulder,12)]
        ring(prefix+'optical stack',well,material('optical_well',(7,10,14),.08,.16),(x,y,depth))
        inner=[(pupil,0),(shoulder,0)]+[(r,.26+.18*((shoulder-r)/(shoulder-pupil))+.10*((shoulder-r)/(shoulder-pupil))**2) for r in np.linspace(shoulder,pupil,10)]
        ring(prefix+'inner optical glass',inner,material('coated_objective_'+str(i),(15,22,32) if i==1 else (13,20,30),.10,.115),(x,y,depth))
        dome=[(0,0),(pupil,0)]+[(r,.54+.24*(1-(r/pupil)**2)) for r in np.linspace(pupil,0,10)]
        ring(prefix+'inner glass',dome,material('objective_'+str(i),(20,36,65) if i==1 else (17,30,53),.14,.085),(x,y,depth))
    fx,fy=P.flash[0]-W/2,H/2-P.flash[1]
    ring('Flash bezel',[(2.66,0),(3.04,0),(3.14,.11),(3.08,.22),(2.83,.27),(2.66,.25)],material('flash_ring',metal,.62,.27),(fx,fy,Z+P.camera_height-.06),n=96)
    flashprofile=[(0,0),(2.78,0)]+[(r,.045+.14*max(0.,1-(r/2.78)**2)**.78) for r in np.linspace(2.78,0,16)]
    flashmat=flash_surface(color)
    ring('Flash diffuser',flashprofile,flashmat,(fx,fy,Z+P.camera_height+.10),n=128)
    m=s.geometry['Flash diffuser'];m.visual=TextureVisuals(uv=flash_uv(m.vertices),material=flashmat)
    mx,my=P.microphone[0]-W/2,H/2-P.microphone[1]
    ring('Rear microphone',[(0,0),(P.microphone[2],0),(P.microphone[2],.025),(0,.025)],dark,(mx,my,Z+P.camera_height),n=96)
    put('Rear microphone perforated mesh',acoustic_grille(.94),material('microphone_mesh',(62,70,76),.44,.51),(mx,my,Z+P.camera_height+.025))
    for name,side,y,length,width in CONTROLS:
        rot=(side*math.pi/2,[0,1,0]);loc=(side*W/2,y,0)
        outer=rounded(width+.24,length+.26,(width+.24)/2-.02)
        inner=rounded(width+.045,length+.05,(width+.045)/2-.02)
        put(name+' seam',base.extrude(outer.difference(inner),-.27,-.035),material('button_gasket',(31,38,44),0,.56),loc,rot)
        plate(name,width,length,width/2-.025,-.13,.45,.12,frame,loc,rot)
    rot=(math.pi/2,[0,1,0]);loc=(W/2,SILENT,0)
    plate('Silent switch recess',2.36,P.control_lengths[3]+.14,1.13,-.34,-.23,.035,dark,loc,rot)
    plate('Silent switch orange mark',1.18,1.55,.56,-.225,-.16,.025,material('silent_indicator',(190,76,39),0,.42),(W/2,SILENT+1.8,0),rot)
    plate('Silent switch lever',1.36,3.54,.65,-.22,.49,.11,frame,(W/2,SILENT-.7,0),rot)
    # Actual SIM pocket and eject aperture in the tray insert.
    outer=rounded(2.40,P.control_lengths[4]-.05,1.15)
    tray=rounded(2.18,P.control_lengths[4]-.30,1.05)
    put('SIM tray perimeter',base.extrude(outer.difference(tray),-.23,-.025),dark,(W/2,SIM,0),rot)
    hole=Point(0,-5.65).buffer(.34,quad_segs=16)
    put('SIM tray',base.extrude(tray.difference(hole),-.20,.006),frame,(W/2,SIM,0),rot)
    ring('SIM eject aperture',[(0,0),(.32,0),(.32,.008),(0,.008)],dark,(W/2-.195,SIM-5.65,0),rot,64)
    dielectric=material('antenna_dielectric',tuple(round(c*.79) for c in metal),0,.48)
    for j,(nx,ny,c,width) in enumerate(P.antenna_bands,1):
        put('Antenna separator '+str(j),base.edge_band(P,nx,ny,c,width),dielectric)
    bottom=(math.pi/2,[1,0,0]);pw,ph,pr,dep=P.connector
    # Metal socket sleeve with a clear annular opening; Lightning has no tongue.
    sleeve=rounded(pw-.08,ph-.08,pr-.04).difference(rounded(pw-.50,ph-.49,pr-.245))
    put('Lightning connector sleeve',base.extrude(sleeve,0,1.40),material('connector_steel',(124,134,144),.92,.28),(0,-H/2+1.75,0),bottom)
    for i,x in enumerate(PORT_X,1):
        put('Acoustic grille '+str(i),acoustic_grille(.68),material('acoustic_mesh',(46,51,55),.45,.52),(x,-H/2+.24,0),bottom)
    return s


def glb_scene(scene):
    s=scene.copy()
    for name,m in list(s.geometry.items()):
        shaded=trimesh.graph.smooth_shade(m,angle=math.radians(35),facet_minarea=15)
        if name=='Camera glass plateau':uv=camera_uv(shaded.vertices)
        elif name=='Flash diffuser':uv=flash_uv(shaded.vertices)
        elif m.visual.uv is not None:uv=np.clip(np.column_stack((.5-shaded.vertices[:,0]/(DW/1000),.5+shaded.vertices[:,2]/(DH/1000))),0,1)
        else:uv=None
        shaded.visual=TextureVisuals(uv=uv,material=m.visual.material);s.geometry[name]=shaded
    s.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]))
    return s
def validate(s):return base.validate(s,profile=P)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--color',choices=COLORS,default='purple');p.add_argument('--screen',choices=('off','on'),default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone14-v2.glb'));a=p.parse_args()
    s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene');assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
