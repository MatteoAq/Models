"""Check every preset and round-trip of R005, including optical and port geometry."""
import hashlib
import io
import json
import struct
import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import unary_union
from model import W,H,D,DW,DH,COLORS,PORTS,LENSES,PLATEAU,build,validate,glb_scene


def export(s):return glb_scene(s).export(file_type='glb',include_normals=True)


def check(s,lit):
    validate(s)
    assert len(s.geometry)==101
    assert sum(len(m.faces) for m in s.geometry.values())==76856
    assert len(PORTS)==8 and sum(x<0 for x in PORTS)==5
    assert not any('Mute' in name for name in s.geometry)
    assert all(n in s.geometry for n in ('Action','LiDAR cover','SIM tray','USB tongue','Titanium enclosure'))
    frame=s.geometry['Titanium enclosure'];assert frame.is_volume
    assert np.any(np.isclose(frame.vertices[:,2],(-H/2+2.1)/1000,atol=1e-9))
    assert frame.visual.uv is not None
    # Verify measured camera rim diameter, height and each independent centre.
    for i,(x,y) in enumerate(LENSES,1):
        rim=s.geometry[f'Lens {i} titanium rim'];assert np.allclose(rim.extents[[0,2]],[.0162,.0162],atol=1e-8)
        assert np.allclose(rim.bounds.mean(axis=0)[[0,2]],[x/1000,y/1000],atol=1e-8)
        assert np.isclose(-rim.bounds[0,1]-D/2000,.00378,atol=1e-8)
    # The three visible front surfaces meet at boundaries, but never overlap in area.
    def cap(m):
        t=m.triangles;f=t[np.all(np.isclose(t[:,:,1],D/2000,atol=1e-9),axis=1)]
        return unary_union([Polygon(a[:,[0,2]]) for a in f])
    p=[cap(s.geometry[n]) for n in ('Front black glass','OLED active area','Dynamic Island sensor mask')]
    for i,a in enumerate(p):
        assert not a.is_empty and a.is_valid
        for b in p[i+1:]:assert a.intersection(b).area<1e-12
    # A real perforated grille has cap area below that of its outside disk.
    g=s.geometry['Acoustic grille 1'];t=g.triangles
    cap_faces=t[np.all(np.isclose(t[:,:,2],g.bounds[0,2],atol=1e-9),axis=1)]
    assert len(cap_faces)>0 and sum(Polygon(a[:,[0,1]]).area for a in cap_faces)<np.pi*(.00061**2)*.90
    b=export(s);assert b[:4]==b'glTF';length=struct.unpack('<I',b[12:16])[0];doc=json.loads(b[20:20+length])
    assert len(doc['meshes'])==101
    textured=0
    for m in doc['meshes']:
        for p in m['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes']
            mat=doc['materials'][p['material']]
            if 'baseColorTexture' in mat.get('pbrMetallicRoughness',{}):
                assert 'TEXCOORD_0' in p['attributes'];textured+=1
    assert textured==(2 if lit else 1)
    t=trimesh.load(io.BytesIO(b),file_type='glb',force='scene')
    assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in t.geometry.values())==76856
    for name,m in t.geometry.items():
        n=m.copy();n.merge_vertices(merge_tex=True,merge_norm=True);assert n.is_watertight,name
    return b


if __name__=='__main__':
    for c in COLORS:
        for screen in ('off','on'):
            b=check(build(c,screen),screen=='on');assert b==export(build(c,screen)),(c,screen)
            print(c,screen,len(b),hashlib.sha256(b).hexdigest(),flush=True)
    print('PASS: all eight presets, geometry, GLB materials, UV, round-trip and byte-level determinism')
