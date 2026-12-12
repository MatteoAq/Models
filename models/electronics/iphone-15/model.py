"""R001: procedural iPhone 15 visual proxy, no copied mesh, logo or texture.
Python 3.13; NumPy 2.3.5, Shapely 2.1.2, trimesh 4.11.1.
Millimetres in construction, metres and Z-up in the returned scene.
"""
import argparse
import math
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import Polygon, Point
from shapely.geometry.polygon import orient
import trimesh
from trimesh.visual.material import PBRMaterial
from trimesh.visual.texture import TextureVisuals

W, H, D = 71.6, 147.6, 7.8
COLORS = {
    'blue': ((218, 232, 238), (161, 181, 193)),
    'pink': ((238, 210, 216), (190, 149, 158)),
    'green': ((212, 229, 208), (155, 181, 151)),
    'yellow': ((240, 233, 201), (192, 180, 138)),
    'black': ((47, 49, 51), (52, 54, 57)),
}


def outline(w, h, r, n=20):
    """CCW rounded rectangle; each straight segment has exact endpoints."""
    points = []
    for x, y, a in [(w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90),
                    (-w/2+r, -h/2+r, 180), (w/2-r, -h/2+r, 270)]:
        for t in np.linspace(a, a+90, n+1)*math.pi/180:
            points.append((x+r*math.cos(t), y+r*math.sin(t)))
    return np.array(points)


def triangulate(poly, z, flip=False):
    for tri in shapely.constrained_delaunay_triangles(orient(poly, 1)).geoms:
        q = np.array(orient(tri, 1).exterior.coords)[:3]
        if flip: q = q[::-1]
        yield np.column_stack((q, np.full(3, z)))


def mesh(triangles):
    v = np.asarray(triangles).reshape(-1, 3)
    m = trimesh.Trimesh(v, np.arange(len(v)).reshape(-1, 3), process=True)
    if not m.is_winding_consistent: raise ValueError('inconsistent winding')
    return m


def loft(w, h, r, profiles, recesses=()):
    """Bevel rings (z, inset). Blind cutouts replace straight bottom wall.
    Recesses: (CCW polygon in bottom wall x/z, positive depth into body).
    """
    rings = [outline(w-2*i, h-2*i, r-i) for z, i in profiles]
    faces = list(triangulate(Polygon(rings[0]), profiles[0][0], True))
    faces += list(triangulate(Polygon(rings[-1]), profiles[-1][0]))
    for k, (low, high) in enumerate(zip(rings, rings[1:])):
        z0, z1 = profiles[k][0], profiles[k+1][0]
        for j in range(len(low)):
            l = (j+1) % len(low)
            a,b = low[j],low[l]; c,d = high[l],high[j]
            if recesses and abs(a[1]+h/2)<1e-8 and abs(b[1]+h/2)<1e-8 and np.allclose(low,high):
                # x/z plane, outward normal -Y. Bottom edge travels left to right.
                panel = Polygon([(a[0],z0),(b[0],z0),(b[0],z1),(a[0],z1)])
                holes = [p for p, dep in recesses]
                if not all(panel.contains(p) for p in holes): raise ValueError('recess outside panel')
                panel = Polygon(panel.exterior.coords, [p.exterior.coords for p in holes])
                def xyz(q, depth=0): return np.array([q[0], -h/2+depth, q[1]])
                for t in shapely.constrained_delaunay_triangles(panel).geoms:
                    faces.append([xyz(q) for q in list(orient(t,1).exterior.coords)[:3]])
                for p, dep in recesses:
                    loop = list(orient(p,1).exterior.coords)
                    for u,v in zip(loop,loop[1:]):
                        faces.extend([[xyz(u),xyz(v),xyz(v,dep)], [xyz(u),xyz(v,dep),xyz(u,dep)]])
                    for t in shapely.constrained_delaunay_triangles(p).geoms:
                        faces.append([xyz(q,dep) for q in list(orient(t,1).exterior.coords)[:3]])
            else:
                q = np.array([[*a,z0],[*b,z0],[*c,z1],[*d,z1]])
                faces.extend([q[[0,1,2]],q[[0,2,3]]])
    return mesh(faces)


def revolved(profile, n=64):
    """Closed lathe surface from a CCW profile in radius/depth space."""
    return trimesh.creation.revolve(np.asarray(profile + [profile[0]]), sections=n)


def wallpaper():
    """Original mathematical wallpaper, generated only for a lit display."""
    from PIL import Image
    h,w=768,354
    y,x=np.mgrid[0:h,0:w];x=(x-w/2)/w;y=y/h
    c=np.empty((h,w,3));c[:]=[12,25,48]
    c+=np.exp(-((x+.48)**2/.25+(y-.10)**2/.16))[:,:,None]*[52,103,147]
    # Layered ellipsoids with broad rim light, not a copied system wallpaper.
    for cx,cy,rx,ry,col in [(.29,.83,.80,.52,(24,91,126)),(-.47,.60,.77,.38,(15,52,84)),(.53,.19,.68,.44,(46,132,165))]:
        r=np.sqrt(((x-cx)/rx)**2+((y-cy)/ry)**2)
        edge=np.clip((1-r)*90,0,1);shade=np.clip(.52+.70*(1-r)+.22*(cx-x)/rx,0,1.3)
        rim=np.exp(-((r-.94)/.045)**2)*.30
        layer=np.array(col)[None,None,:]*shade[:,:,None]+rim[:,:,None]*[95,149,169]
        c=c*(1-edge[:,:,None])+layer*edge[:,:,None]
    return Image.fromarray(np.clip(c,0,255).astype('uint8'),'RGB')


def build(color='blue',screen='off',*,profile=None):
    # Optional Plus profile; default parameters preserve R001 exactly.
    cfg = {} if profile is None else profile
    W,H,D = cfg.get('dimensions',(71.6,147.6,7.8))
    DW,DH,DR = cfg.get('display',(65.08,141.09,8.05))
    GW,GH,GR = cfg.get('glass',(69.5,145.5,10.05))
    ports = cfg.get('ports',(-16.2,-13.7,-11.2,11.7,14.2,16.7,19.2,21.7))
    island_y = cfg.get('island_y',68.66-4.9)
    front_camera_y = cfg.get('front_camera_y',63.76)
    flash_x,flash_y = cfg.get('flash',(-8.5,62.8))
    mic_x,mic_y = cfg.get('microphone',(-24.3,46.9))
    mute_y = cfg.get('mute_y',40.97)
    if screen not in ('off','on'): raise ValueError('invalid screen state')
    back, metal = COLORS[color]
    scene = trimesh.Scene()
    mat = {}
    def add(name, m, rgb, metallic=0., rough=.35, loc=(0,0,0), rot=None):
        if rot is not None: m.apply_transform(trimesh.transformations.rotation_matrix(*rot))
        m.apply_translation(loc)
        # (x, height, rear) -> (x, -rear, height), right-handed Z-up.
        m.apply_transform([[.001,0,0,0],[0,0,-.001,0],[0,.001,0,0],[0,0,0,1]])
        key = (tuple(rgb), metallic, rough)
        if key not in mat:
            linear = [((c/255+.055)/1.055)**2.4 if c>10 else c/3294.6 for c in rgb]
            mat[key] = PBRMaterial(name='material_'+str(len(mat)), baseColorFactor=[*linear,1], metallicFactor=metallic,roughnessFactor=rough)
        m.visual = TextureVisuals(material=mat[key]); m.metadata['rgb']=list(rgb)
        m.metadata['metallic']=metallic; m.metadata['roughness']=rough
        scene.add_geometry(m, node_name=name, geom_name=name)
    def plate(name,w,h,r,z0,z1,b,rgb,metallic=0.,rough=.35,x=0,y=0,rot=None,loc=None):
        b=min(b,(z1-z0)*.49,r*.7)
        prof=[(z0,b),(z0+b*.293,b*.293),(z0+b,0),(z1-b,0),(z1-b*.293,b*.293),(z1,b)]
        add(name,loft(w,h,r,prof),rgb,metallic,rough,loc or (x,y,0),rot)
    def ring(name, profile, rgb, x,y,z=0,metallic=0.,rough=.35,n=64,rot=None):
        add(name,revolved(profile,n),rgb,metallic,rough,(x,y,z),rot)
    # Bottom: true recessed USB-C opening and eight acoustic ports, not decals.
    port=Polygon(outline(8.7,2.65,1.31,12))
    holes=[(port,2.1)]
    for x in ports:
        holes.append((Point(x,0).buffer(.675,quad_segs=12),.9))
    prof=[(-3.82,.95),(-3.74,.57),(-3.52,.23),(-3.08,.04),(-2.6,0),(2.6,0),(3.08,.04),(3.52,.23),(3.74,.57),(3.82,.95)]
    add('Aluminium enclosure',loft(W,H,cfg.get('corner',11.1),prof,holes),metal,.73,.32)
    # End faces are overlaid by separate glass with matching contour, no floating slabs.
    plate('Rear matte glass',GW,GH,GR,3.77,3.90,.045,back,0,.42)
    plate('Front black glass',GW,GH,GR,-3.90,-3.77,.045,(15,18,22),.05,.17)
    plate('OLED inactive surface',DW,DH,DR,-3.908,-3.896,.005,(8,13,19),0,.19)
    if screen=='on':
        display=scene.geometry['OLED inactive surface'];im=wallpaper();v=display.vertices
        uv=np.column_stack((.5-v[:,0]/(DW/1000 if profile is not None else .06508),.5+v[:,2]/(DH/1000 if profile is not None else .14109)))
        display.visual=TextureVisuals(uv=np.clip(uv,0,1),material=PBRMaterial(name='Procedural lit OLED',baseColorFactor=[1.,1.,1.,1.],baseColorTexture=im,emissiveTexture=im,emissiveFactor=[.65,.65,.65],metallicFactor=0,roughnessFactor=.28))
    plate('Dynamic Island sensor mask',cfg.get('island_width',20.68),6.07,3.025,-3.918,-3.908,.004,(2,3,5),0,.28,y=island_y)
    ring('Front camera optical glass',[(0,0),(1.05,0),(1.05,.016),(0,.016)],(17,26,38),7.1,front_camera_y,-3.919,.25,.13,rot=(math.pi,[1,0,0]))
    plate('Receiver slit',12.6,.46,.22,-3.917,-3.903,.005,(4,6,8),0,.45,y=cfg.get('receiver_y',71.1))
    # Rear plateau blends into the back, separate lenses have a real annular rim.
    cx,cy=cfg.get('camera_center',(-17.0,55.0))
    cw,cr=cfg.get('camera_plateau',(34.1,9.3))
    plate('Camera glass plateau',cw,cw,cr,3.88,5.75,.95,back,0,.29,cx,cy)
    for i,(x,y) in enumerate(cfg.get('lens_centers',((-23.1,61.1),(-10.2,48.2))),1):
        ring(f'Lens {i} aluminium rim',[(6.3,0),(7.13,0),(7.5,.4),(7.5,1.35),(7.27,1.63),(6.35,1.63),(6.18,1.36),(6.18,.25)],metal,x,y,5.75,.82,.22)
        ring(f'Lens {i} dark baffle',[(0,0),(6.29,0),(6.29,.43),(5.85,.54),(0,.54)],(13,17,22),x,y,6.55,.05,.33)
        ring(f'Lens {i} optical stack',[(0,0),(4.1,0),(4.1,.07),(3.5,.15),(2.4,.23),(1.5,.28),(0,.31)],(17,26,42),x,y,6.85,.22,.11)
        ring(f'Lens {i} inner lens',[(0,0),(1.55,0),(1.4,.09),(.85,.21),(0,.27)],(27,45,77),x,y,7.10,.12,.08)
    ring('Flash bezel',[(0,0),(3.05,0),(3.14,.19),(2.92,.34),(0,.34)],metal,flash_x,flash_y,5.73,.6,.27)
    ring('Flash diffuser',[(0,0),(2.71,0),(2.65,.17),(1.8,.26),(0,.29)],(233,227,207),flash_x,flash_y,5.96,0,.32)
    ring('Flash center',[(0,0),(1.25,0),(1.1,.04),(0,.08)],(246,236,190),flash_x,flash_y,6.22,0,.37)
    ring('Rear microphone',[(0,0),(.96,0),(.96,.025),(0,.025)],(50,56,59),mic_x,mic_y,5.75,0,.65)
    for i in range(7):
        a=i*math.tau/6; rr=0 if i==6 else .49
        ring('Rear grille perforation '+str(i),[(0,0),(.105,0),(.105,.012),(0,.012)],(18,23,26),mic_x+rr*math.cos(a),mic_y+rr*math.sin(a),5.776,0,.7,n=12)
    # Side buttons as bevelled capsules, dark gaskets underneath. Rear view:
    # power on left; volume and ring/silent switch on right.
    for name,side,y,length,width in cfg.get('controls',(('Power',-1,20.43,17.7,2.65),('Volume up',1,27.53,11.2,2.66),('Volume down',1,13.33,11.2,2.66))):
        rotation=(side*math.pi/2,[0,1,0])
        for suffix,extra,z0,z1,rgb,met in [(' gasket',.26,-.04,.05,(51,59,64),0),('',0,.045,.45,metal,.65)]:
            plate(name+suffix,width+extra,length+extra,min(width/2-.02,.85),z0,z1,.12,rgb,met,.32,rot=rotation,loc=(side*W/2,y,0))
    rotation=(math.pi/2,[0,1,0])
    plate('Mute switch pocket',1.72,6.1,.55,-.04,.04,.025,(43,49,53),0,.62,rot=rotation,loc=(W/2,mute_y,0))
    plate('Mute switch orange indicator',1.03,1.55,.40,.039,.065,.01,(191,80,40),0,.4,rot=rotation,loc=(W/2,cfg.get('mute_indicator_y',42.85),0))
    plate('Mute switch lever',1.13,3.54,.48,.06,.37,.11,metal,.65,.32,rot=rotation,loc=(W/2,cfg.get('mute_lever_y',40.25),0))
    # Narrow polymer antenna separators, kept flush against the flat frame.
    for side in (-1,1):
        for y in cfg.get('side_antenna_y',(-60.5,60.5)):
            plate('Antenna '+str(side)+' '+str(y),5.18,.66,.29,-.045,.014,.025,tuple(round(c*.85) for c in metal),0,.43,rot=(side*math.pi/2,[0,1,0]),loc=(side*W/2,y,0))
    # Visible cavity floor, dark interior and USB tongue, oriented towards bottom.
    # rotation +90 about X maps local +Z toward -Y; use that for outward surfaces.
    bottom=(math.pi/2,[1,0,0])
    plate('USB dark recess floor',8.4,2.4,1.16,-.02,.04,.025,(14,17,19),0,.65,rot=bottom,loc=(0,-H/2+2.10,0))
    plate('USB tongue',6.5,.58,.26,-.02,1.46,.12,(53,57,62),.1,.45,rot=bottom,loc=(0,-H/2+2.06,0))
    for i,x in enumerate(ports):
        add(f'Acoustic cavity {i+1}',trimesh.creation.cylinder(.58,.06,sections=24),(24,30,34),0,.8,(x,-H/2+.86,0),bottom)
    for i,x in enumerate(cfg.get('screws',(-6.6,6.6))):
        add(f'Bottom fastener {i+1}',trimesh.creation.cylinder(.76,.035,sections=32),(96,110,120),.8,.3,(x,-H/2-.01,0),bottom)
        # Tiny dark five-lobed drive indication, a visual detail rather than exact hardware CAD.
        star=Polygon([(math.cos(a)*r,math.sin(a)*r) for a,r in [(k*math.tau/10,.33 if k%2==0 else .19) for k in range(10)]])
        t=list(triangulate(star,0,True))+list(triangulate(star,.012))
        q=np.array(star.exterior.coords)
        for a,b in zip(q[:-1],q[1:]):
            t.extend([[[*a,0],[*b,0],[*b,.012]],[[*a,0],[*b,.012],[*a,.012]]])
        add(f'Fastener drive {i+1}',mesh(t),(45,51,55),0,.5,(x,-H/2-.029,0),bottom)
    return scene


def glb_scene(scene,*,display_m=(.06508,.14109)):
    dw,dh=display_m
    s=scene.copy()
    for key,m in list(s.geometry.items()):
        shaded=trimesh.graph.smooth_shade(m,angle=math.radians(35),facet_minarea=15)
        if m.visual.uv is None: shaded.visual=TextureVisuals(material=m.visual.material)
        else: shaded.visual=TextureVisuals(uv=np.clip(np.column_stack((.5-shaded.vertices[:,0]/dw,.5+shaded.vertices[:,2]/dh)),0,1),material=m.visual.material)
        s.geometry[key]=shaded
    s.apply_transform(trimesh.transformations.rotation_matrix(-math.pi/2,[1,0,0]))
    return s


def validate(scene,*,dimensions=(71.6,147.6,7.8)):
    W,H,D=dimensions
    for name,m in scene.geometry.items():
        assert np.isfinite(m.vertices).all(),name
        assert m.is_watertight and m.is_winding_consistent and m.volume>0,name
        assert (m.area_faces>1e-14).all(),name
    b=scene.geometry['Aluminium enclosure']
    assert np.allclose(b.extents,[W/1000,.00764,H/1000],atol=1e-8)
    glass_bounds=np.array([scene.geometry['Rear matte glass'].bounds[0,1],scene.geometry['Front black glass'].bounds[1,1]])
    assert np.isclose(np.diff(glass_bounds)[0],D/1000,atol=1e-8)
    print(len(scene.geometry),'parts;',sum(len(m.faces) for m in scene.geometry.values()),'triangles; body mm',b.extents*1000)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--color',choices=COLORS,default='blue');p.add_argument('--screen',choices=['off','on'],default='off');p.add_argument('--out',type=Path,default=Path('exports/iphone15.glb'))
    a=p.parse_args();s=build(a.color,a.screen);validate(s);a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    restored=trimesh.load(a.out,force='scene');assert len(restored.geometry)==len(s.geometry)
    assert np.allclose(restored.extents, s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in restored.geometry.values())==sum(len(m.faces) for m in s.geometry.values())
    print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__': main()
