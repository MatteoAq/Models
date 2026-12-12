"""R003 mechanical, geometry, material, GLB and determinism checks."""
import hashlib,io,json,struct
import numpy as np
import trimesh
from shapely.geometry import Point,Polygon
from shapely.ops import unary_union
from model import W,H,D,DW,DH,COLORS,PROFILE,build,validate,glb_scene,family

PARTS,TRIANGLES=92,57016


def export(s):return glb_scene(s).export(file_type='glb',include_normals=True)


def face_region(m,y):
    """Union of coplanar front-face triangles in X/Z, construction mm."""
    t=m.triangles
    return unary_union([Polygon(q[:,[0,2]]*1000) for q in t[np.isclose(t[:,:,1],y,atol=1e-10).all(axis=1)]])


def check(s,lit):
    validate(s)
    assert len(s.geometry)==PARTS and sum(len(m.faces) for m in s.geometry.values())==TRIANGLES
    g=s.geometry
    assert 'SIM tray' in g and not any('USB' in n or 'Dynamic Island' in n for n in g)
    assert sum(n.startswith('Acoustic cavity ') for n in g)==8
    assert sum(n.startswith('Acoustic grille ') for n in g)==8
    assert sum(n.startswith('Lightning contact ') for n in g)==8
    assert sum(n.startswith('Antenna separator ') for n in g)==6
    assert all(m.euler_number<0 for n,m in g.items() if n.startswith('Acoustic grille '))
    f=g['Aluminium enclosure'];assert np.any(np.isclose(f.vertices[:,2],(-H/2+PROFILE.connector[3])/1000,atol=1e-9))
    assert g['Front black glass'].euler_number==-2
    bezel=face_region(g['Front black glass'],D/2000)
    active=face_region(g['OLED notched active area'],D/2000)
    assert not bezel.is_empty and not active.is_empty
    assert bezel.intersection(active).area<1e-7
    assert active.symmetric_difference(family.display_shape(PROFILE)).area<1e-7
    assert not active.covers(Point(0,DH/2-2)) and active.covers(Point(0,DH/2-8))
    assert not bezel.covers(Point(0,H/2-PROFILE.receiver[2]))
    for i,(x,y) in enumerate(PROFILE.lens_centers,1):
        rim=g[f'Lens {i} metal rim']
        assert np.allclose(rim.bounds.mean(axis=0)[[0,2]],[(x-W/2)/1000,(H/2-y)/1000],atol=1e-9)
        assert np.allclose(rim.extents[[0,2]],[.01438,.01438],atol=1e-9)
        assert np.isclose(-rim.bounds[0,1]-D/2000,.00342,atol=1e-9)
    mesa=g['Camera glass plateau'];assert np.isclose(-mesa.bounds[0,1]-D/2000,.00185,atol=1e-9)
    b=export(s);assert b[:4]==b'glTF';length=struct.unpack('<I',b[12:16])[0];doc=json.loads(b[20:20+length])
    assert len(doc['meshes'])==PARTS and bool(doc.get('textures'))==lit
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes'] and p['material']<len(doc['materials'])
    if lit:assert any('TEXCOORD_0' in p['attributes'] for m in doc['meshes'] for p in m['primitives'])
    t=trimesh.load(io.BytesIO(b),file_type='glb',force='scene')
    assert len(t.geometry)==PARTS and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in t.geometry.values())==TRIANGLES
    for n,m in t.geometry.items():
        m=m.copy();m.merge_vertices(merge_tex=True,merge_norm=True);assert m.is_watertight,n
    return b


if __name__=='__main__':
    for color in COLORS:
        for state in ('off','on'):
            a=check(build(color,state),state=='on');assert a==export(build(color,state))
            print(color,state,len(a),hashlib.sha256(a).hexdigest())
    # Known published R002 outputs must remain byte-identical after sharing the builder.
    for state,sha in [('off','85af54894deb10c9d20b1fe8f357020f4e9c310a03230612244284026e1e79b9'),('on','ed409802f0f39d47b8c3f0dc8b8cc675465c9c6d510b100af247b33f68b186ca')]:
        b=family.glb_scene(family.build('blue',state)).export(file_type='glb',include_normals=True)
        assert hashlib.sha256(b).hexdigest()==sha
    print('PASS: all six colors x two screen states; all deterministic; apertures, flush display, materials, normals, topology, GLB; R002 regression')
