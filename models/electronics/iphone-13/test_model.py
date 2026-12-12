"""Reproducible checks for R002. Run python test_model.py from this directory."""
import hashlib,io,json,struct
import numpy as np
import trimesh
from model import W,H,D,DW,DH,COLORS,PORT_X,LENS_CENTERS,build,display_shape,validate,glb_scene
from shapely.geometry import Point


def export(s):return glb_scene(s).export(file_type='glb',include_normals=True)


def check(s,lit):
    validate(s)
    assert len(s.geometry)==82 and sum(len(m.faces) for m in s.geometry.values())==42544
    assert 'OLED notched active area' in s.geometry and not any('Dynamic Island' in n or 'USB' in n for n in s.geometry)
    assert all(n in s.geometry for n in ['SIM tray','SIM eject aperture','Lightning cavity floor'])
    assert not display_shape().covers(Point(0,DH/2-2)) and display_shape().covers(Point(0,DH/2-8))
    f=s.geometry['Aluminium enclosure'];assert np.any(np.isclose(f.vertices[:,2],(-H/2+2.4)/1000,atol=1e-8))
    for i,(x,y) in enumerate(LENS_CENTERS,1):
        q=s.geometry[f'Lens {i} metal rim'];assert np.allclose(q.bounds.mean(axis=0)[[0,2]],[x/1000,y/1000],atol=1e-7)
        assert np.isclose(-q.bounds[0,1]-D/2000,.0025,atol=1e-8)
    assert sum(n.startswith('Acoustic cavity ') for n in s.geometry)==8
    assert sum(n.startswith('Lightning contact ') for n in s.geometry)==8
    b=export(s);assert b[:4]==b'glTF';length=struct.unpack('<I',b[12:16])[0];doc=json.loads(b[20:20+length])
    assert len(doc['meshes'])==82 and bool(doc.get('textures'))==lit
    for m in doc['meshes']:
        for p in m['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes'] and p['material']<len(doc['materials'])
    if lit:assert any('TEXCOORD_0' in p['attributes'] for m in doc['meshes'] for p in m['primitives'])
    t=trimesh.load(io.BytesIO(b),file_type='glb',force='scene')
    assert len(t.geometry)==82 and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in t.geometry.values())==42544
    for n,m in t.geometry.items():
        m=m.copy();m.merge_vertices(merge_tex=True,merge_norm=True);assert m.is_watertight,n
    return b


if __name__=='__main__':
    for color in COLORS:
        a=check(build(color),False);print(color,len(a),hashlib.sha256(a).hexdigest())
    a=check(build(),False);assert a==export(build())
    b=check(build(screen='on'),True);assert b==export(build(screen='on'))
    print('lit',len(b),hashlib.sha256(b).hexdigest())
    print('PASS: all six colors, off/on, notch, Lightning, camera position, topology, GLB and determinism')
