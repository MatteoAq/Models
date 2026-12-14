"""Compare optimized and high-sampling versions of the same artistic rebuild.
Dense sampling is an audit-only switch of the same generator.
"""
import argparse,hashlib,io,json,struct
from pathlib import Path
import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
from PIL import Image
import trimesh
import model as old
import model_v2 as optimized

def describe(raw):
    n=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+n]);data=raw[28+n:]
    images=[]
    for i in doc.get('images',[]):
        b=doc['bufferViews'][i['bufferView']];payload=data[b.get('byteOffset',0):b.get('byteOffset',0)+b['byteLength']]
        with Image.open(io.BytesIO(payload)) as im:
            im.load();images.append(dict(size=list(im.size),sha256=hashlib.sha256(payload).hexdigest(),bytes=len(payload),rgba8=im.width*im.height*4))
    prims=[p for m in doc['meshes'] for p in m['primitives']]
    for p in prims:
        for k in ('NORMAL','TEXCOORD_0'):
            if k not in p['attributes']:continue
            a=doc['accessors'][p['attributes'][k]];b=doc['bufferViews'][a['bufferView']];dim=3 if k=='NORMAL' else 2
            assert a['componentType']==5126 and b.get('byteStride',dim*4)==dim*4
            v=np.frombuffer(data,dtype='<f4',count=a['count']*dim,offset=b.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,dim)
            assert np.isfinite(v).all()
            if k=='NORMAL':assert np.max(np.abs(np.linalg.norm(v,axis=1)-1))<1e-4
            else:assert v.min()>=-1e-6 and v.max()<=1+1e-6
    stats=dict(triangles=sum(doc['accessors'][p['indices']]['count']//3 for p in prims),vertices=sum(doc['accessors'][p['attributes']['POSITION']]['count'] for p in prims),primitives=len(prims),materials=len(doc['materials']),textures=len(doc.get('textures',[])),images=images,decoded_rgba8_bytes=sum(i['rgba8'] for i in images),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    return stats,(doc['materials'],doc.get('textures',[]),images,[(m['name'],[(p['material'],sorted(p['attributes'])) for p in m['primitives']]) for m in doc['meshes']])

def locator(m):
    pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.asarray(m.vertices*1000,dtype=np.float64),deep=True))
    f=np.asarray(m.faces,dtype=np.int64);cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*(len(f)+1),3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(f.ravel(),deep=True))
    poly=vtk.vtkPolyData();poly.SetPoints(pts);poly.SetPolys(cells);loc=vtk.vtkStaticCellLocator();loc.SetDataSet(poly);loc.BuildLocator();return loc

def distance(m,target,rng):
    tri=m.triangles*1000;points=[m.vertices*1000,tri.mean(axis=1)]
    for _ in range(3):
        v=rng.random((len(tri),2));v=np.where(v.sum(axis=1)[:,None]>1,1-v,v);points.append(tri[:,0]+v[:,0,None]*(tri[:,1]-tri[:,0])+v[:,1,None]*(tri[:,2]-tri[:,0]))
    points=np.concatenate(points);loc=locator(target);closest=[0.,0.,0.];cid=vtk.reference(0);sid=vtk.reference(0);d=vtk.reference(0.);mx=0.
    for p in points:loc.FindClosestPoint(p,closest,cid,sid,d);mx=max(mx,float(d))
    return len(points),mx**.5

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True);parser.add_argument('--color',choices=optimized.COLORS);a=parser.parse_args();result={'variants':{},'geometry':{}}
    meta=json.loads((Path(__file__).parent/'meta.json').read_text());baseline=meta.get('historical_v1',meta)['qa']['variant_sha256'];rng=np.random.default_rng(20261214)
    for c in ([a.color] if a.color else optimized.COLORS):
      for state in ('off','on'):
        key=c+'_'+state
        historic=old.glb_scene(old.build(c,state)).export(file_type='glb',include_normals=True);assert hashlib.sha256(historic).hexdigest()==baseline[key]
        b=optimized.build(c,state);h=optimized.build(c,state,dense=True);assert set(b.geometry)==set(h.geometry)
        lowbytes=optimized.glb_scene(b).export(file_type='glb',include_normals=True);highbytes=optimized.glb_scene(h).export(file_type='glb',include_normals=True)
        ls,lm=describe(lowbytes);hs,hm=describe(highbytes);assert lm==hm,key
        result['variants'][key]={'historical':describe(historic)[0],'high':hs,'optimized':ls}
        for n,m in b.geometry.items():
            v=h.geometry[n];assert m.euler_number==v.euler_number and len(m.split(only_watertight=False))==len(v.split(only_watertight=False)),n
            assert np.max(np.abs(m.bounds-v.bounds))<2e-5,n
            if key=='cobalt-violet_off' and not(np.array_equal(m.vertices,v.vertices) and np.array_equal(m.faces,v.faces)):
                x,dx=distance(m,v,rng);y,dy=distance(v,m,rng);result['geometry'][n]={'high_triangles':len(v.faces),'optimized_triangles':len(m.faces),'sample_count':x+y,'max_sample_mm':max(dx,dy)}
        print(key,ls['triangles'],hs['triangles'],flush=True)
        a.out.write_text(json.dumps(result,indent=2)+'\n')
    result['max_sample_mm']=max((v['max_sample_mm'] for v in result['geometry'].values()),default=None);result['sample_count']=sum(v['sample_count'] for v in result['geometry'].values());a.out.write_text(json.dumps(result,indent=2)+'\n');print(result['sample_count'],result['max_sample_mm'],flush=True)
if __name__=='__main__':main()
