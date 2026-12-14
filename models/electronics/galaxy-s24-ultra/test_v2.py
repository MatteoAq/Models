"""Check S24 Ultra body, four independent cameras, actual pen cavity and all GLBs."""
import argparse
import hashlib
import io
import json
import struct
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Polygon, Point, MultiPoint
from shapely.ops import unary_union
from model_v2 import (W,H,D,DW,DH,Z,COLORS,PROFILE,LENSES,SMALL,LASER,FLASH,PEN_X,PEN_DEPTH,
                   family,pocket_shapes,build,validate,glb_scene)


def export(s):return glb_scene(s).export(file_type='glb',include_normals=True)


def section(m,axis,coord,indices):
    t=m.triangles;f=t[np.all(np.isclose(t[:,:,axis],coord,atol=1e-9),axis=1)]
    return unary_union([Polygon(a[:,indices]) for a in f])


def check(s,lit):
    validate(s);assert len(s.geometry)==82 and sum(len(m.faces) for m in s.geometry.values())==68648
    assert not any('plateau' in n.lower() or 'island' in n.lower() for n in s.geometry)
    f=s.geometry['Titanium enclosure'];assert f.is_volume
    # Seven true blind cavities: USB, SIM, microphone, speaker, pen and two top holes.
    cap=section(f,2,-H/2000,[0,1]);assert cap.is_valid
    for p,depth in pocket_shapes():
        q=section(f,2,(-H/2+depth)/1000,[0,1]);assert q.is_valid and not q.is_empty
        x,z=np.asarray(p.centroid.coords[0])/1000
        assert not cap.covers(Point(x,-z)) and q.covers(Point(x,-z)) and q.area>=p.area/1e6-1e-10
    cap_top=section(f,2,H/2000,[0,1]);floor=section(f,2,(H/2-.85)/1000,[0,1])
    for x in PROFILE.top_holes:assert not cap_top.covers(Point(x/1000,0)) and floor.covers(Point(x/1000,0))
    # True side button recesses, plus the 25-hole earpiece.
    side=section(f,0,-W/2000,[2,1]);floor_side=section(f,0,(-W/2+.28)/1000,[2,1]);assert side.is_valid and floor_side.is_valid
    for name,y,length in PROFILE.controls:
        q=Point((H/2-y)/1000,0);assert not side.covers(q) and floor_side.covers(q),name
        assert name+' seam' in s.geometry
    g=s.geometry['Receiver perforated grille'];q=section(g,1,g.bounds[0,1],[0,2]);assert q.is_valid and sum(len(p.interiors) for p in ([q] if q.geom_type=='Polygon' else q.geoms))==25
    # The complete S Pen is separately movable and its entire hull fits the real cavity.
    parts=[m for n,m in s.geometry.items() if n.startswith('S Pen ')];assert len(parts)==5
    pen=trimesh.util.concatenate(parts)
    assert np.allclose(pen.extents,[.0058,.00435,.1046],atol=1e-8),pen.extents
    assert np.isclose(pen.bounds[0,2],-H/2000) and pen.bounds[1,2]<(-H/2+PEN_DEPTH)/1000
    cavity=pocket_shapes()[-1][0]
    for m in parts:
        cross=MultiPoint(m.vertices[:,[0,1]]*[1000,-1000]).convex_hull
        assert cavity.contains(cross),m.extents
    # Distinct primary lenses, fourth small camera and separate laser AF/flash.
    for i,(x,y) in enumerate(LENSES,1):
        a=s.geometry[f'Camera {i} titanium barrel'];b=s.geometry[f'Camera {i} polished lip']
        assert np.allclose(a.extents[[0,2]],[.0153,.0153],atol=1e-8)
        assert np.allclose(a.bounds.mean(axis=0)[[0,2]],[x/1000,y/1000],atol=1e-8)
        assert np.isclose(-b.bounds[0,1]-D/2000,.00208,atol=1e-8)
    for n,center in [('Camera 4 metal rim',SMALL),('Laser AF metal rim',LASER),('Flash bezel',FLASH)]:
        assert np.allclose(s.geometry[n].bounds.mean(axis=0)[[0,2]],np.array(center)/1000,atol=1e-8)
    assert np.allclose(s.geometry['Camera 3 periscope optical surface'].extents[[0,2]],[.00455,.00565],atol=1e-8)
    assert 'Camera 4 convex pupil' in s.geometry and 'Laser AF sensor 2' in s.geometry
    # Distinct bezel/OLED/selfie geometry; no coplanar overlaps.
    names=('Front black glass','OLED active area','Selfie black aperture')
    p=[section(s.geometry[n],1,D/2000,[0,2]) for n in names[:2]]
    a=s.geometry[names[2]];assert np.allclose(a.extents[[0,2]],.0034,atol=1e-8)
    assert np.isclose(a.bounds[1,1],D/2000)
    assert s.geometry['Selfie cover glass'].bounds[1,1]<D/2000 and s.geometry['Selfie pupil'].bounds[1,1]<D/2000
    for i,a in enumerate(p):
        assert a.is_valid and not a.is_empty
        for b in p[i+1:]:assert a.intersection(b).area<1e-11
    assert not p[1].covers(Point(0,PROFILE.selfie_y/1000))
    assert np.allclose(s.geometry[names[1]].extents[[0,2]],np.array([DW,DH])/1000,atol=1e-8)
    # Antennas remain on straight sections and don't cross any real opening.
    for nx,ny,c in PROFILE.antennas:
        if nx:assert abs(c)+.4<H/2-PROFILE.corner
        else:
            assert abs(c)+.4<W/2-PROFILE.corner
            bounds=[p.bounds for p,d in pocket_shapes()] if ny<0 else [(x-.56,-.56,x+.56,.56) for x in PROFILE.top_holes]
            assert all(c+.4<a or c-.4>b for a,_,b,_ in bounds)
    tray=s.geometry['SIM tray'];assert tray.bounds[0,2]>=-H/2000
    assert not section(tray,2,tray.bounds[0,2],[0,1]).covers(Point((PROFILE.sim_x+6.46)/1000,0))
    g=s.geometry['Speaker perforated grille'];q=section(g,2,g.bounds[0,2],[0,1]);assert q.is_valid and 60<=sum(len(p.interiors) for p in ([q] if q.geom_type=='Polygon' else q.geoms))
    assert f.visual.material.metallicFactor>.8 and s.geometry['Rear matte glass'].visual.material.metallicFactor==0
    # GLTF materials, normals, textures, topology, axes and deterministic export.
    data=export(s);assert data[:4]==b'glTF';length=struct.unpack('<I',data[12:16])[0];doc=json.loads(data[20:20+length]);assert len(doc['meshes'])==82
    textures=0;optics=0
    for m in doc['meshes']:
        for p in m['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes']
            mat=doc['materials'][p['material']]
            if 'baseColorTexture' in mat.get('pbrMetallicRoughness',{}):
                assert 'TEXCOORD_0' in p['attributes'];textures+=1
                if mat['name'] in ('Procedural optical coating','Procedural periscope coating'):optics+=1
    assert textures==4+int(lit) and optics==4
    t=trimesh.load(io.BytesIO(data),file_type='glb',force='scene')
    assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in t.geometry.values())==68648
    for n,m in t.geometry.items():
        m=m.copy();m.merge_vertices(merge_tex=True,merge_norm=True);assert m.is_watertight,n
    return data


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--color',choices=COLORS);p.add_argument('--exports',type=Path);a=p.parse_args()
    if a.exports:a.exports.mkdir(parents=True,exist_ok=True)
    for c in [a.color] if a.color else COLORS:
        for screen in ('off','on'):
            data=check(build(c,screen),screen=='on');assert data==export(build(c,screen)),(c,screen)
            if a.exports:(a.exports/f'{c}-{screen}.glb').write_bytes(data)
            print(c,screen,len(data),hashlib.sha256(data).hexdigest(),flush=True)
    print('PASS: geometry, S Pen fit, GLB materials, UV, round-trip and byte-level determinism')
