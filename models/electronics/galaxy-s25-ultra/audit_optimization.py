import sys,io,json,hashlib,struct
from pathlib import Path
import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
from PIL import Image
import trimesh
import model_v2 as v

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
            q=np.frombuffer(data,dtype='<f4',count=a['count']*dim,offset=b.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,dim)
            assert np.isfinite(q).all()
            if k=='NORMAL':assert np.max(np.abs(np.linalg.norm(q,axis=1)-1))<1e-4
            else:assert q.min()>=-1e-6 and q.max()<=1+1e-6
    stats=dict(triangles=sum(doc['accessors'][p['indices']]['count']//3 for p in prims),vertices=sum(doc['accessors'][p['attributes']['POSITION']]['count'] for p in prims),primitives=len(prims),materials=len(doc['materials']),textures=len(doc.get('textures',[])),images=images,decoded_rgba8_bytes=sum(i['rgba8'] for i in images),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
    return stats,(doc['materials'],doc.get('textures',[]),images,[(m['name'],[(p['material'],sorted(p['attributes'])) for p in m['primitives']]) for m in doc['meshes']])

def locator(m):
    pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.asarray(m.vertices*1000,dtype=np.float64),deep=True))
    f=np.asarray(m.faces,dtype=np.int64);cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*(len(f)+1),3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(f.ravel(),deep=True))
    poly=vtk.vtkPolyData();poly.SetPoints(pts);poly.SetPolys(cells);loc=vtk.vtkStaticCellLocator();loc.SetDataSet(poly);loc.BuildLocator();return loc

def distance(m,target,rng):
    tri=m.triangles*1000;points=[m.vertices*1000,tri.mean(axis=1)]
    for _ in range(3):
        q=rng.random((len(tri),2));q=np.where(q.sum(axis=1)[:,None]>1,1-q,q);points.append(tri[:,0]+q[:,0,None]*(tri[:,1]-tri[:,0])+q[:,1,None]*(tri[:,2]-tri[:,0]))
    points=np.concatenate(points);loc=locator(target);closest=[0.,0.,0.];cid=vtk.reference(0);sid=vtk.reference(0);d=vtk.reference(0.);mx=0.
    for p in points:loc.FindClosestPoint(p,closest,cid,sid,d);mx=max(mx,float(d))
    return len(points),mx**.5

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--variants',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--color',choices=v.COLORS);a=p.parse_args()
    result=json.loads(a.out.read_text()) if a.out.exists() else {'variants':{},'geometry':{}};rng=np.random.default_rng(20261214)
    for c in [a.color] if a.color else v.COLORS:
      for state in ('off','on'):
        key=c+'_'+state
        if key in result['variants']:continue
        lo=v.build(c,state);hi=v.build(c,state,dense=True);v.validate(lo);v.validate(hi)
        assert set(lo.geometry)==set(hi.geometry)
        lraw=v.glb_scene(lo).export(file_type='glb',include_normals=True);hraw=v.glb_scene(hi).export(file_type='glb',include_normals=True)
        assert lraw==(a.variants/f'{c}-{state}.glb').read_bytes()
        ls,lm=describe(lraw);hs,hm=describe(hraw);assert lm==hm,key
        result['variants'][key]={'dense':hs,'optimized':ls}
        for name,m in lo.geometry.items():
            target=hi.geometry[name];assert m.euler_number==target.euler_number and len(m.split(only_watertight=False))==len(target.split(only_watertight=False)),name
            assert np.max(np.abs(m.bounds-target.bounds))<2e-5,name
            if key=='titanium-silverblue_off' and not(np.array_equal(m.vertices,target.vertices) and np.array_equal(m.faces,target.faces)):
                x,dx=distance(m,target,rng);y,dy=distance(target,m,rng);result['geometry'][name]={'dense_triangles':len(target.faces),'optimized_triangles':len(m.faces),'sample_count':x+y,'max_sample_mm':max(dx,dy)}
        print(key,ls['triangles'],hs['triangles'],flush=True)
        a.out.write_text(json.dumps(result,indent=2)+'\n')
    result['max_sample_mm']=max((x['max_sample_mm'] for x in result['geometry'].values()),default=None);result['sample_count']=sum(x['sample_count'] for x in result['geometry'].values());a.out.write_text(json.dumps(result,indent=2)+'\n');print(result['sample_count'],result['max_sample_mm'],flush=True)
