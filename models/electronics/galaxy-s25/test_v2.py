"""R010A candidate: check geometry, physical recesses, export, UVs and determinism."""
import argparse,hashlib,io,json,struct
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union
import model as old
import model_v2 as v2


def export(s):return v2.glb_scene(s).export(file_type='glb',include_normals=True)


def section(m,axis,coord,indices):
    t=m.triangles;f=t[np.all(np.isclose(t[:,:,axis],coord,atol=1e-9),axis=1)]
    return unary_union([Polygon(a[:,indices]) for a in f])


def check(s,lit):
    v2.validate(s);assert len(s.geometry)==66 and sum(len(m.faces) for m in s.geometry.values())==58820
    p=v2.PROFILE;W,H,D=p.dimensions;f=s.geometry['Aluminium enclosure'];assert f.is_volume
    for cut,depth in v2.family.pocket_shapes(p):
        x,z=np.asarray(cut.centroid.coords[0])/1000
        cap=section(f,2,-H/2000,[0,1]);floor=section(f,2,(-H/2+depth)/1000,[0,1])
        assert not cap.covers(Point(x,-z)) and floor.covers(Point(x,-z))
    cap=section(f,2,H/2000,[0,1]);floor=section(f,2,(H/2-.85)/1000,[0,1])
    for x in p.top_holes:assert not cap.covers(Point(x/1000,0)) and floor.covers(Point(x/1000,0))
    cap=section(f,0,-W/2000,[2,1]);floor=section(f,0,(-W/2+.28)/1000,[2,1])
    for name,y,length in p.controls:
        q=Point((H/2-y)/1000,0);assert not cap.covers(q) and floor.covers(q)
        assert s.geometry[name].bounds[0,0]<-W/2000<s.geometry[name].bounds[1,0]
    assert s.geometry['Receiver perforated grille'].euler_number==2-2*25
    for i,(x,y) in enumerate(p.lenses,1):
        a=s.geometry[f'Lens {i} anodised sidewall'];b=s.geometry[f'Lens {i} black crown']
        assert np.allclose(a.extents[[0,2]],.0144,atol=1e-8)
        assert np.allclose(a.bounds.mean(axis=0)[[0,2]],[x/1000,y/1000],atol=1e-8)
        assert np.isclose(-b.bounds[0,1]-D/2000,.00185,atol=1e-8)
    flash=s.geometry['Flash bezel'];assert np.allclose(flash.bounds.mean(axis=0)[[0,2]],np.array(p.flash)/1000)
    a,b=[section(s.geometry[n],1,D/2000,[0,2]) for n in ('Front black glass','OLED active area')]
    assert a.is_valid and b.is_valid and a.intersection(b).area<1e-11
    assert not b.covers(Point(0,p.selfie_y/1000))
    assert s.geometry['Selfie pupil'].bounds[1,1]<D/2000
    tray=s.geometry['SIM tray'];assert not section(tray,2,tray.bounds[0,2],[0,1]).covers(Point((p.sim_x+6.46)/1000,0))
    g=s.geometry['Speaker perforated grille'];q=section(g,2,g.bounds[0,2],[0,1]);assert q.is_valid and 60<=sum(len(p.interiors) for p in ([q] if q.geom_type=='Polygon' else q.geoms))
    data=export(s);length=struct.unpack_from('<I',data,12)[0];doc=json.loads(data[20:20+length]);binary=data[28+length:]
    assert len(doc['meshes'])==66;textures=0
    for m in doc['meshes']:
        for p in m['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes']
            mat=doc['materials'][p['material']]
            if 'baseColorTexture' in mat.get('pbrMetallicRoughness',{}):assert 'TEXCOORD_0' in p['attributes'];textures+=1
            for key,dim in (('NORMAL',3),('TEXCOORD_0',2)):
                if key not in p['attributes']:continue
                a=doc['accessors'][p['attributes'][key]];b=doc['bufferViews'][a['bufferView']]
                vals=np.frombuffer(binary,dtype='<f4',count=a['count']*dim,offset=b.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,dim)
                assert np.isfinite(vals).all()
                if key=='NORMAL':assert np.max(np.abs(np.linalg.norm(vals,axis=1)-1))<1e-4
                else:assert vals.min()>=-1e-6 and vals.max()<=1+1e-6
    assert textures==int(lit)
    t=trimesh.load(io.BytesIO(data),file_type='glb',force='scene')
    assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in t.geometry.values())==58820
    for n,m in t.geometry.items():
        m=m.copy();m.merge_vertices(merge_tex=True,merge_norm=True);assert m.is_watertight,n
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--color',choices=v2.COLORS);parser.add_argument('--exports',type=Path,required=True);a=parser.parse_args();a.exports.mkdir(parents=True,exist_ok=True)
    for c in [a.color] if a.color else v2.COLORS:
        for state in ('off','on'):
            b=check(v2.build(c,state),state=='on');assert b==export(v2.build(c,state)),(c,state)
            oldb=old.glb_scene(old.build(c,state)).export(file_type='glb',include_normals=True)
            high=v2.build(c,state,dense=True);v2.validate(high);h=export(high)
            (a.exports/f'{c}-{state}.glb').write_bytes(b);(a.exports/f'{c}-v1-{state}.glb').write_bytes(oldb)
            (a.exports/f'{c}-dense-{state}.glb').write_bytes(h)
            print(c,state,len(b),hashlib.sha256(b).hexdigest(),hashlib.sha256(oldb).hexdigest(),sum(len(m.faces) for m in high.geometry.values()),flush=True)
    print('PASS: geometry, GLB materials, UV, round-trip and byte-level determinism')
