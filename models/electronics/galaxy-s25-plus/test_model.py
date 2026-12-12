"""Check every color/display variant and the S25+ exterior topology and preservation of common S25 assemblies."""
import argparse
import hashlib
import io
import json
import struct
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
from model import (W,H,D,DW,DH,COLORS,LENSES,FLASH,family,PROFILE,
                   LENS_DIAMETER,LENS_RISE,pocket_shapes,build,validate,glb_scene)
SELFIE_Y=PROFILE.selfie_y; TOP_HOLES=PROFILE.top_holes; SIM_X=PROFILE.sim_x



def export(s):return glb_scene(s).export(file_type='glb',include_normals=True)


def section(m,axis,coord,indices):
    t=m.triangles;f=t[np.all(np.isclose(t[:,:,axis],coord,atol=1e-9),axis=1)]
    return unary_union([Polygon(a[:,indices]) for a in f])


def check(s,lit):
    validate(s);assert len(s.geometry)==90 and sum(len(m.faces) for m in s.geometry.values())==83964
    assert not any('plateau' in n.lower() or 'island' in n.lower() for n in s.geometry)
    f=s.geometry['Aluminium enclosure'];assert f.is_volume
    # Six blind pockets are real holes in the frame surface, with recessed floors.
    for p,depth in pocket_shapes():
        q=section(f,2,(-H/2+depth)/1000,[0,1])
        assert not q.is_empty and q.is_valid
        x,z=np.asarray(p.centroid.coords[0])/1000
        assert q.covers(Point(x,-z)) and q.area>=p.area/1e6-1e-10
        cap=section(f,2,-H/2000,[0,1]);assert not cap.covers(Point(x,-z))
    cap=section(f,2,H/2000,[0,1]);floor=section(f,2,(H/2-.85)/1000,[0,1])
    for x in TOP_HOLES:
        assert not cap.covers(Point(x/1000,0)) and floor.covers(Point(x/1000,0))
    # Each dielectric band stays on the straight part of its wall and avoids pockets.
    for nx,ny,c in PROFILE.antennas:
        limit=(H if nx else W)/2-PROFILE.corner
        assert abs(c)+.4<=limit
        if ny==-1:
            for shape,_ in pocket_shapes():
                assert shape.bounds[2]<c-.4 or shape.bounds[0]>c+.4
        elif ny==1:
            assert all(abs(c-x)>.4+.56 for x in TOP_HOLES)
    # Rear lenses have three distinct centres, the same outside diameter and projection.
    for i,(x,y) in enumerate(LENSES,1):
        a=s.geometry[f'Lens {i} anodised sidewall'];b=s.geometry[f'Lens {i} black crown']
        assert np.allclose(a.extents[[0,2]],LENS_DIAMETER/1000,atol=1e-8)
        assert np.allclose(a.bounds.mean(axis=0)[[0,2]],[x/1000,y/1000],atol=1e-8)
        assert np.isclose(-b.bounds[0,1]-D/2000,LENS_RISE/1000,atol=1e-8)
    flash=s.geometry['Flash bezel'];assert np.allclose(flash.bounds.mean(axis=0)[[0,2]],np.array(FLASH)/1000)
    assert s.geometry['Volume rocker'].bounds[1,0]<-W/2000 and s.geometry['Side key'].bounds[1,0]<-W/2000
    # The new wider black crown is actual separate geometry, not a recoloured S24 ring.
    for i in range(1,4):
        a=s.geometry[f'Lens {i} black crown'];b=s.geometry[f'Lens {i} anodised sidewall']
        assert np.allclose(a.extents[[0,2]],LENS_DIAMETER/1000,atol=1e-8)
        assert max(a.visual.material.baseColorFactor[:3])<10 # dark black crown in uint8
        assert a.visual.material.metallicFactor>.4 and b.visual.material.metallicFactor>.7
        assert s.geometry[f'Lens {i} convex pupil'].bounds[0,1]>a.bounds[0,1]
    assert not any('Action' in n or 'Camera Control' in n or 'Mute' in n for n in s.geometry)
    # OLED and front bezel surfaces are disjoint, with a round selfie-camera aperture.
    names=('Front black glass','OLED active area','Selfie black aperture')
    p=[section(s.geometry[n],1,D/2000,[0,2]) for n in names]
    for i,a in enumerate(p):
        assert a.is_valid and not a.is_empty
        for b in p[i+1:]:assert a.intersection(b).area<1e-11
    assert not p[1].covers(Point(0,SELFIE_Y/1000))
    assert np.allclose(s.geometry[names[1]].extents[[0,2]],np.array([DW,DH])/1000,atol=1e-8)
    # The SIM insert stays inside its blind cavity, with a separate eject aperture.
    tray=s.geometry['SIM tray'];assert tray.bounds[0,2]>=-H/2000
    assert not section(tray,2,tray.bounds[0,2],[0,1]).covers(Point((SIM_X+6.46)/1000,0))
    g=s.geometry['Speaker perforated grille'];q=section(g,2,g.bounds[0,2],[0,1]);assert q.is_valid and 60<=sum(len(p.interiors) for p in ([q] if q.geom_type=='Polygon' else q.geoms))
    assert f.visual.material.metallicFactor>.65 and s.geometry['Rear matte glass'].visual.material.metallicFactor==0
    for i,(x,y) in enumerate(LENSES,1):
        assert np.isclose(x+W/2,13.0) and np.isclose(H/2-y,(13.0,30.1,47.2)[i-1])
    assert np.isclose(np.linalg.norm([DW,DH]),169.1,atol=.2)
    assert np.isclose(DH/DW,3120/1440,atol=.003)
    # Check glTF materials, normals, textures, topology and axis conversion.
    data=export(s);assert data[:4]==b'glTF';length=struct.unpack('<I',data[12:16])[0];doc=json.loads(data[20:20+length])
    assert len(doc['meshes'])==90
    textures=0
    for m in doc['meshes']:
        for p in m['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes']
            mat=doc['materials'][p['material']]
            if 'baseColorTexture' in mat.get('pbrMetallicRoughness',{}):
                assert 'TEXCOORD_0' in p['attributes'];textures+=1
    assert textures==3+int(lit)
    t=trimesh.load(io.BytesIO(data),file_type='glb',force='scene')
    assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in t.geometry.values())==83964
    for n,m in t.geometry.items():
        m=m.copy();m.merge_vertices(merge_tex=True,merge_norm=True);assert m.is_watertight,n
    return data


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--color',choices=COLORS);p.add_argument('--exports',type=Path);a=p.parse_args()
    if a.exports:a.exports.mkdir(parents=True,exist_ok=True)
    old=family.build();new=build()
    for name in old.geometry:
        if name.startswith(('USB ','SIM ','Speaker ','Selfie ','Volume rocker','Side key','Lens ','Flash ')):
            x,y=old.geometry[name],new.geometry[name]
            assert np.allclose(x.extents,y.extents,atol=1e-8),name
            assert np.isclose(x.volume,y.volume,rtol=1e-6,atol=1e-14),name
            assert len(x.vertices)==len(y.vertices) and np.allclose(x.vertices-x.bounds.mean(axis=0),y.vertices-y.bounds.mean(axis=0),atol=1e-8),name
    print('PASS: shared connector, SIM, speaker, selfie, optical assemblies and control sizes preserved',flush=True)
    for c in [a.color] if a.color else COLORS:
        for screen in ('off','on'):
            data=check(build(c,screen),screen=='on');assert data==export(build(c,screen)),(c,screen)
            if a.exports:(a.exports/f'{c}-{screen}.glb').write_bytes(data)
            print(c,screen,len(data),hashlib.sha256(data).hexdigest(),flush=True)
    print('PASS: geometry, GLB materials, UV, round-trip and byte-level determinism')
