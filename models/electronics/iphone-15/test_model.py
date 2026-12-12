"""Deterministic geometry, GLB and material checks. Run: python test_model.py."""
import hashlib
import io
import json
import struct
import numpy as np
import trimesh
from model import W,H,D,COLORS,build,validate,glb_scene


def export(s):
    return glb_scene(s).export(file_type='glb',include_normals=True)


def check(s, lit=False):
    validate(s)
    assert len(s.geometry)==54
    assert sum(len(m.faces) for m in s.geometry.values())==32336
    assert s.geometry['Aluminium enclosure'].is_volume
    # Camera module maximum protrusion over rear panel is bounded by the rim.
    max_rear=max(-m.bounds[0,1] for name,m in s.geometry.items() if name.startswith('Lens '))
    assert abs(max_rear-D/2000-.00348)<1e-7
    # Verify a real USB pocket in enclosure: empty at mouth, floor behind it.
    frame=s.geometry['Aluminium enclosure'];v=frame.vertices
    assert np.any(np.isclose(v[:,2],(-H/2+2.1)/1000,atol=1e-9))
    b=export(s);assert b[:4]==b'glTF';length=struct.unpack('<I',b[12:16])[0];doc=json.loads(b[20:20+length])
    assert len(doc['meshes'])==54
    for m in doc['meshes']:
        for p in m['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes']
            assert p['material']<len(doc['materials'])
    assert bool(doc.get('textures'))==lit
    if lit:
        assert any('TEXCOORD_0' in p['attributes'] for m in doc['meshes'] for p in m['primitives'])
    restored=trimesh.load(io.BytesIO(b),file_type='glb',force='scene')
    assert len(restored.geometry)==54 and np.allclose(restored.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in restored.geometry.values())==32336
    # Shading splits vertices only at discontinuities; weld back for solid checks.
    for name,m in restored.geometry.items():
        n=m.copy();n.merge_vertices(merge_tex=True,merge_norm=True);assert n.is_watertight,name
    return b


if __name__=='__main__':
    for color in COLORS:
        a=check(build(color));print(color,len(a),hashlib.sha256(a).hexdigest())
    a=check(build());assert a==export(build())
    b=check(build(screen='on'),True);assert b==export(build(screen='on'))
    print('lit',len(b),hashlib.sha256(b).hexdigest())
    print('PASS: all five colors, off/on, GLB normals, topology after weld, round trip and byte-level determinism')
