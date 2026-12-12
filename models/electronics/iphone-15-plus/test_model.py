"""All Plus presets: measured envelope, exterior topology and GLB round trip."""
import hashlib,io,json,struct
import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import unary_union
from model import W,H,D,DW,DH,PORTS,LENSES,COLORS,build,validate,glb_scene


def export(s):return glb_scene(s).export(file_type='glb',include_normals=True)


def face_region(m,y=.0039):
    triangles=m.triangles[np.all(np.isclose(m.triangles[:,:,1],y,atol=1e-10),axis=1)]
    return unary_union([Polygon(t[:,[0,2]]) for t in triangles if Polygon(t[:,[0,2]]).area>1e-16])


def check(s,lit):
    validate(s);g=s.geometry
    assert len(g)==100 and sum(len(m.faces) for m in g.values())==54828
    assert np.allclose(g['OLED inactive surface'].extents[[0,2]],[DW/1000,DH/1000])
    a,b,c=(face_region(g[n]) for n in ('Front black glass','OLED inactive surface','Dynamic Island sensor mask'))
    assert all(not x.is_empty for x in (a,b,c))
    assert max(a.intersection(b).area,a.intersection(c).area,b.intersection(c).area)<1e-12
    assert b.area>.010 and c.area>1e-4
    for i,(x,y) in enumerate(LENSES,1):
        rim=g[f'Lens {i} aluminium rim'];assert np.allclose(rim.bounds[:,[0,2]].mean(axis=0),[x/1000,y/1000])
        assert np.allclose(rim.extents[[0,2]],.01507,atol=1e-8)
        assert np.isclose(-rim.bounds[0,1]-D/2000,.00348)
    assert len(PORTS)==10 and sum(x<0 for x in PORTS)==6
    assert np.allclose(np.diff(sorted(x for x in PORTS if x<0)),2.5)
    assert np.allclose(np.diff(sorted(x for x in PORTS if x>0)),2.5)
    for i,x in enumerate(PORTS,1):
        grille=g['Acoustic grille '+str(i)]
        assert np.isclose(grille.bounds[:,0].mean(),x/1000)
        assert grille.euler_number<0  # many through-holes, not a solid disk
    assert g['USB connector inner sleeve'].euler_number==0
    frame=g['Aluminium enclosure'];v=frame.vertices
    assert np.any(np.isclose(v[:,2],(-H/2+2.1)/1000,atol=1e-9))
    assert np.any(np.isclose(v[:,2],(-H/2+.9)/1000,atol=1e-9))
    data=export(s);assert data[:4]==b'glTF';length=struct.unpack('<I',data[12:16])[0];doc=json.loads(data[20:20+length])
    assert len(doc['meshes'])==100
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes'] and p['material']<len(doc['materials'])
    assert bool(doc.get('textures'))==lit
    if lit:assert any('TEXCOORD_0' in p['attributes'] for m in doc['meshes'] for p in m['primitives'])
    t=trimesh.load(io.BytesIO(data),file_type='glb',force='scene')
    assert len(t.geometry)==len(g) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in t.geometry.values())==54828
    for name,m in t.geometry.items():
        assert np.isfinite(m.vertices).all(),name
        n=m.copy();n.merge_vertices(merge_tex=True,merge_norm=True);assert n.is_watertight,name
    return data


if __name__=='__main__':
    for color in COLORS:
        for screen in ('off','on'):
            b=check(build(color,screen),screen=='on');assert b==export(build(color,screen))
            print(color,screen,len(b),hashlib.sha256(b).hexdigest(),flush=True)
    print('PASS: all 10 combinations, separated display, dimensions, ports, topology, GLB round trip and byte-level determinism')
