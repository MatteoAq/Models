"""Check every preset and round-trip of R008A, including optical and port geometry."""
import hashlib
import io
import json
import struct
import numpy as np
import trimesh
from shapely.geometry import Polygon
from shapely.ops import unary_union
from model import W,H,D,DW,DH,COLORS,PORTS,LENSES,CONTROL_Y,build,validate,glb_scene
CONTROL_WIDTH,CONTROL_LENGTH,CONTROL_DEPTH=3.03,17.1,.18


def export(s):return glb_scene(s).export(file_type='glb',include_normals=True)


def check(s,lit):
    validate(s)
    assert len(s.geometry)==96
    assert sum(len(m.faces) for m in s.geometry.values())==70272
    assert len(PORTS)==8 and sum(x<0 for x in PORTS)==5
    assert not any('Mute' in name for name in s.geometry)
    assert all(n in s.geometry for n in ('Action','Camera Control sapphire','Camera Control polished chamfer','SIM tray','USB tongue','Aluminium enclosure'))
    frame=s.geometry['Aluminium enclosure'];assert frame.is_volume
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
    assert not any('LiDAR' in name for name in s.geometry)
    flash=s.geometry['Flash bezel'];assert np.isclose(-flash.bounds[0,1]-D/2000,.000095,atol=1e-8)
    assert s.geometry['Vertical camera glass plateau'].extents[2]>s.geometry['Vertical camera glass plateau'].extents[0]
    assert np.allclose(s.geometry["OLED active area"].extents[[0,2]],[DW/1000,DH/1000],atol=1e-8)
    assert np.allclose(flash.bounds.mean(axis=0)[[0,2]],[(30.41-W/2)/1000,(H/2-22.48)/1000],atol=1e-8)
    assert np.isclose(-s.geometry["Vertical camera glass plateau"].bounds[0,1]-D/2000,.00178,atol=1e-8)
    metal=frame.visual.material;back=s.geometry["Rear matte glass"].visual.material;mesa=s.geometry["Vertical camera glass plateau"].visual.material
    assert metal.metallicFactor>.9 and back.metallicFactor==0 and mesa.roughnessFactor<back.roughnessFactor
    # Verify measured camera rim diameter, height and each independent centre.
    for i,(x,y) in enumerate(LENSES,1):
        rim=s.geometry[f'Lens {i} aluminium rim'];assert np.allclose(rim.extents[[0,2]],[.016,.016],atol=1e-8)
        assert np.allclose(rim.bounds.mean(axis=0)[[0,2]],[x/1000,y/1000],atol=1e-8)
        assert np.isclose(-rim.bounds[0,1]-D/2000,.00345,atol=1e-8)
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
    assert len(doc['meshes'])==96
    textured=0
    for m in doc['meshes']:
        for p in m['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes']
            mat=doc['materials'][p['material']]
            if 'baseColorTexture' in mat.get('pbrMetallicRoughness',{}):
                assert 'TEXCOORD_0' in p['attributes'];textured+=1
    assert textured==(1 if lit else 0)
    t=trimesh.load(io.BytesIO(b),file_type='glb',force='scene')
    assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in t.geometry.values())==70272
    for name,m in t.geometry.items():
        n=m.copy();n.merge_vertices(merge_tex=True,merge_norm=True);assert n.is_watertight,name
    return b


if __name__=='__main__':
    import sys
    for c in (sys.argv[1:] or COLORS):
        for screen in ('off','on'):
            b=check(build(c,screen),screen=='on');assert b==export(build(c,screen)),(c,screen)
            print(c,screen,len(b),hashlib.sha256(b).hexdigest(),flush=True)
    print('PASS:',2*len(sys.argv[1:] or COLORS),'presets; geometry, GLB materials, UV, round-trip and byte-level determinism')
