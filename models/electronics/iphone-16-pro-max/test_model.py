"""Check every preset and round-trip of R007B, including optical and port geometry."""
import hashlib
import io
import json
import struct
import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import unary_union
from model import W,H,D,DW,DH,COLORS,PORTS,LENSES,PLATEAU,CONTROL_Y,CONTROL_WIDTH,CONTROL_LENGTH,CONTROL_DEPTH,build,validate,glb_scene


def export(s):return glb_scene(s).export(file_type='glb',include_normals=True)


def check(s,lit):
    validate(s)
    assert len(s.geometry)==108
    assert sum(len(m.faces) for m in s.geometry.values())==85872
    assert len(PORTS)==10 and sum(x<0 for x in PORTS)==6
    assert not any('Mute' in name for name in s.geometry)
    assert all(n in s.geometry for n in ('Action','Camera Control sapphire','Camera Control polished chamfer','SIM tray','USB tongue','Titanium enclosure'))
    frame=s.geometry['Titanium enclosure'];assert frame.is_volume
    assert np.any(np.isclose(frame.vertices[:,2],(-H/2+2.1)/1000,atol=1e-9))
    # The frame must have a real blind, chamfered side pocket. Its inner floor is
    # a plane displaced inside the outer side face, with the control below flush.
    t=frame.triangles
    floor=t[np.all(np.isclose(t[:,:,0],(-W/2+CONTROL_DEPTH)/1000,atol=1e-9),axis=1)]
    p=unary_union([Polygon(a[:,[1,2]]) for a in floor])
    assert p.is_valid and not p.is_empty
    from shapely.geometry import Point
    assert p.contains(Point(0,CONTROL_Y/1000))
    expected=(CONTROL_WIDTH*(CONTROL_LENGTH-CONTROL_WIDTH)+np.pi*(CONTROL_WIDTH/2)**2)/1e6
    assert abs(p.area-expected)<1e-8
    for n in ('Camera Control sapphire','Camera Control gasket','Camera Control polished chamfer'):
        m=s.geometry[n];assert m.bounds[0,0]>=-W/2000 and m.bounds[1,0]<=(-W/2+CONTROL_DEPTH)/1000+1e-9
    assert 'LiDAR cover' in s.geometry and 'LiDAR surround' in s.geometry
    assert np.isclose(-s.geometry['Camera glass plateau'].bounds[0,1]-D/2000,.00205,atol=1e-8)
    assert np.allclose(s.geometry['OLED active area'].extents[[0,2]],np.array([DW,DH])/1000,atol=1e-8)
    assert np.allclose([min(PORTS),max(PORTS)],[W/2-61.97,W/2-20.11],atol=1e-9)
    # Check every acoustic pocket and grille centre, including the 4+6 split.
    assert np.allclose([W/2-x for x in PORTS],[20.11,22.37,24.62,26.88,50.70,52.95,55.21,57.46,59.72,61.97])
    for i,x in enumerate(PORTS,1):
        g=s.geometry[f'Acoustic grille {i}']
        assert np.isclose(g.bounds.mean(axis=0)[0],x/1000,atol=1e-8)
    assert np.isclose(H/2-CONTROL_Y,111.62)
    assert np.allclose(s.geometry['USB tongue'].extents[[0,1]],[.0065,.00058],atol=1e-8)
    assert frame.visual.uv is not None
    # Verify measured camera rim diameter, height and each independent centre.
    for i,(x,y) in enumerate(LENSES,1):
        rim=s.geometry[f'Lens {i} titanium rim'];assert np.allclose(rim.extents[[0,2]],[.0162,.0162],atol=1e-8)
        assert np.allclose(rim.bounds.mean(axis=0)[[0,2]],[x/1000,y/1000],atol=1e-8)
        assert np.isclose(-rim.bounds[0,1]-D/2000,.00428,atol=1e-8)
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
    assert len(doc['meshes'])==108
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
    assert sum(len(m.faces) for m in t.geometry.values())==85872
    for name,m in t.geometry.items():
        n=m.copy();n.merge_vertices(merge_tex=True,merge_norm=True);assert n.is_watertight,name
    return b


def check_shared_parts():
    """Max is a larger body, not a rescaled Pro camera or hardware assembly."""
    from model import pro
    a,b=build(),pro.build()
    names=[n for n in a.geometry if n.startswith('Lens ') or n.startswith('Camera Control ')]
    names+=['Camera glass plateau','USB tongue','USB connector inner sleeve','Action','Power','Volume up','Volume down','SIM tray']
    for n in names:
        m,k=a.geometry[n],b.geometry[n]
        assert len(m.vertices)==len(k.vertices) and np.array_equal(m.faces,k.faces),n
        assert np.allclose(m.vertices-m.bounds.mean(axis=0),k.vertices-k.bounds.mean(axis=0),atol=1e-10),n
    assert np.isclose(a.geometry['Titanium enclosure'].extents[2]-b.geometry['Titanium enclosure'].extents[2],.01342)
    assert np.isclose(a.geometry['Titanium enclosure'].extents[0]-b.geometry['Titanium enclosure'].extents[0],.00613)


if __name__=='__main__':
    check_shared_parts()
    for c in COLORS:
        for screen in ('off','on'):
            b=check(build(c,screen),screen=='on');assert b==export(build(c,screen)),(c,screen)
            print(c,screen,len(b),hashlib.sha256(b).hexdigest(),flush=True)
    print('PASS: all eight presets, geometry, GLB materials, UV, round-trip and byte-level determinism')
