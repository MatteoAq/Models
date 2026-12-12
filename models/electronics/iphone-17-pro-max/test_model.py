"""Independent geometry/material/round-trip and reproducibility tests."""
import hashlib
import io
import json
import struct
import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import unary_union
from model import *


def export(s):return glb_scene(s).export(file_type='glb',include_normals=True)


def plane(s,axis,value,axes):
    t=s.triangles;mask=np.all(np.isclose(t[:,:,axis],value,atol=1e-9),axis=1)
    return unary_union([Polygon(q[:,axes]) for q in t[mask] if Polygon(q[:,axes]).area>1e-14])


def check(s,lit):
    validate(s);g=s.geometry;assert len(g)==110
    assert sum(len(m.faces) for m in g.values())==89592
    shell=g['Aluminum unibody with integral camera plateau'];insert=g['Rear Ceramic Shield insert']
    top=plane(shell,1,-(Z+PLATEAU_HEIGHT)/1000,[0,2]);assert top.area>0.002
    floor=plane(shell,1,-(Z-POCKET_DEPTH)/1000,[0,2]);assert floor.area>0.005
    assert floor.contains(Point(0,INSERT[-1]/1000))
    assert np.isclose(insert.bounds[0,1],-(Z-.025)/1000)
    # The insert fits in the seat at every depth, including beveled corners.
    for depth in (.04,.10,.25,.35,.43):
        section=insert.section(plane_origin=[0,-(Z-depth)/1000,0],plane_normal=[0,1,0])
        if section is None:continue
        outline=ring_outline(INSERT,.075*depth/POCKET_DEPTH)/1000
        for curve in section.discrete:assert Polygon(outline).buffer(1e-8).covers(Polygon(curve[:,[0,2]]))
    for i,(x,y) in enumerate(LENSES,1):
        m=g[f'Lens {i} aluminum rim'];assert np.allclose(m.extents[[0,2]],[.0162,.0162],atol=1e-8)
        assert np.isclose(-m.bounds[0,1],(Z+RIM_PROTRUSION)/1000)
        assert np.allclose(m.bounds.mean(axis=0)[[0,2]],[(x-W/2)/1000,(H/2-y)/1000],atol=1e-8)
    # Pocket depth and Camera Control are measured independently of overlays.
    cc=plane(shell,0,(-W/2+.18)/1000,[1,2]);assert cc.area>4e-5
    assert all(m.bounds[0,0]>=-W/2000-1e-8 for n,m in g.items() if n.startswith('Camera Control'))
    assert len([n for n in g if n.startswith('Acoustic grille ')])==12
    portwall=plane(shell,2,-H/2000,[0,1]);assert not any(portwall.covers(Point(x/1000,0)) for x in PORTS)
    assert not portwall.covers(Point(0,0))
    # Measured 1.53 mm bores and true blind floor; not only grille overlays.
    for x in PORTS:
        pts=shell.vertices[np.isclose(shell.vertices[:,2],-H/2000+.0009,atol=1e-9)]
        local=pts[np.abs(pts[:,0]-x/1000)<.0008]
        assert len(local)>=48 and np.isclose(np.ptp(local[:,0]),.00153,atol=1e-9)
    active=g['OLED active area'];assert np.allclose(active.extents[[0,2]],[DW/1000,DH/1000],atol=1e-8)
    for prefix,y in (('Flash ',13.82),('LiDAR ',34.16),('Rear microphone ',23.99)):
        for name,m in g.items():
            if name.startswith(prefix):assert np.allclose(m.bounds.mean(axis=0)[[0,2]],[(SENSOR_X-W/2)/1000,(H/2-y)/1000],atol=1e-8),name
    for name,diam in (('Flash bezel',6.80),('LiDAR surround',6.65),('Rear microphone rim',1.15)):
        assert np.allclose(g[name].extents[[0,2]],diam/1000,atol=1e-8),name
    for n,m in g.items():
        if n.startswith('Camera Control'):assert np.isclose(m.bounds.mean(axis=0)[2],CONTROL_Y/1000,atol=1e-8),n
    # Three front regions share boundaries but not interior areas.
    p=[plane(g[n],1,Z/1000,[0,2]) for n in ('Front black glass','OLED active area','Dynamic Island sensor mask')]
    for i,a in enumerate(p):
        assert a.area>0
        for b in p[i+1:]:assert a.intersection(b).area<1e-12
    assert shell.visual.material.metallicFactor>.7 and insert.visual.material.metallicFactor==0
    assert all('titanium' not in n.lower() for n in g)
    assert all(g[f'Lens {i} aluminum rim'].visual.material.metallicFactor>.85 for i in range(1,4))
    b=export(s);assert b[:4]==b'glTF';length=struct.unpack('<I',b[12:16])[0];doc=json.loads(b[20:20+length])
    assert len(doc['meshes'])==110
    assert bool(doc.get('textures'))==lit
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes']
            mat=doc['materials'][p['material']]
            if 'baseColorTexture' in mat.get('pbrMetallicRoughness',{}):assert 'TEXCOORD_0' in p['attributes']
    t=trimesh.load(io.BytesIO(b),file_type='glb',force='scene')
    assert len(t.geometry)==len(g) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in t.geometry.values())==89592
    for name,m in t.geometry.items():
        n=m.copy();n.merge_vertices(merge_tex=True,merge_norm=True);assert n.is_watertight,name
    return b


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--color',choices=COLORS);p.add_argument('--out',type=Path);a=p.parse_args()
    for c in [a.color] if a.color else COLORS:
        for screen in ('off','on'):
            b=check(build(c,screen),screen=='on');assert b==export(build(c,screen)),(c,screen)
            if a.out:a.out.mkdir(parents=True,exist_ok=True);(a.out/(c+'-'+screen+'.glb')).write_bytes(b)
            print(c,screen,len(b),hashlib.sha256(b).hexdigest(),flush=True)
    print('PASS: geometry, materials, UV, round-trip and byte-level determinism')
    if not a.color:
        old=pro.build('orange','off');new=build('orange','off')
        for n,m in old.geometry.items():
            if n.startswith(('Lens ','Flash ','LiDAR ','USB','Power','Action','Volume','Camera Control')):
                assert np.allclose(m.extents,new.geometry[n].extents,atol=1e-8),n
        expected=json.loads((ROOT.parent/'iphone-17-pro'/'meta.json').read_text())['qa']['variant_sha256']
        for c in COLORS:
            for screen in ('off','on'):
                glb=pro.glb_scene(pro.build(c,screen)).export(file_type='glb',include_normals=True)
                assert hashlib.sha256(glb).hexdigest()==expected[c+'_'+screen],(c,screen)
        print('PASS: all six Pro regression hashes and common component extents')
