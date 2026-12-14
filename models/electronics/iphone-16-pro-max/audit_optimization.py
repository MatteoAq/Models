"""Compare R007B v2.0 and v2.1 using actual GLB and sampled surfaces."""
import argparse,hashlib,json,struct,io
from pathlib import Path
import numpy as np
import trimesh
import vtk
from PIL import Image
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
import model_v2 as old
import model_v21 as new

def sha(b):return hashlib.sha256(b).hexdigest()
def doc(b):
    n=struct.unpack_from('<I',b,12)[0];return json.loads(b[20:20+n]),b[28+n:]
def info(b):
    d,buf=doc(b)
    images=[]
    for i in d.get('images',[]):
        view=d['bufferViews'][i['bufferView']];o=view.get('byteOffset',0);data=buf[o:o+view['byteLength']];images.append((i.get('mimeType'),sha(data),len(data)))
    prim=[p for m in d['meshes'] for p in m['primitives']]
    return dict(triangles=sum(d['accessors'][p['indices']]['count']//3 for p in prim),vertices=sum(d['accessors'][p['attributes']['POSITION']]['count'] for p in prim),materials=len(d['materials']),primitives=len(prim),textures=len(d.get('textures',[])),texture_bytes=sum(x[2] for x in images),bytes=len(b)),(d['materials'],d.get('textures',[]),images,[(m['name'],[(p['material'],sorted(p['attributes'])) for p in m['primitives']]) for m in d['meshes']])
def attributes_and_images(b):
    d,buf=doc(b)
    attrs={'normals':0,'uv':0,'max_normal_length_error':0.,'uv_min':None,'uv_max':None}
    for m in d['meshes']:
        for p in m['primitives']:
            for name,i in p['attributes'].items():
                a=d['accessors'][i];v=d['bufferViews'][a['bufferView']];k={'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
                assert a['componentType']==5126
                arr=np.ndarray((a['count'],k),dtype='<f4',buffer=buf,offset=v.get('byteOffset',0)+a.get('byteOffset',0),strides=(v.get('byteStride',k*4),4))
                assert np.isfinite(arr).all(),name
                if name=='NORMAL':
                    e=float(np.max(np.abs(np.linalg.norm(arr,axis=1)-1)));assert e<1e-5
                    attrs['max_normal_length_error']=max(attrs['max_normal_length_error'],e);attrs['normals']+=len(arr)
                elif name=='TEXCOORD_0':
                    lo,hi=float(arr.min()),float(arr.max());assert lo>=-1e-6 and hi<=1+1e-6
                    attrs['uv']+=len(arr);attrs['uv_min']=lo if attrs['uv_min'] is None else min(attrs['uv_min'],lo);attrs['uv_max']=hi if attrs['uv_max'] is None else max(attrs['uv_max'],hi)
    images=[]
    for i in d.get('images',[]):
        v=d['bufferViews'][i['bufferView']];off=v.get('byteOffset',0);data=buf[off:off+v['byteLength']]
        with Image.open(io.BytesIO(data)) as im:
            im.load();images.append({'size':list(im.size),'mode':im.mode,'rgba8_bytes':im.width*im.height*4,'encoded_bytes':len(data),'sha256':sha(data)})
    return {'attribute_checks':attrs,'embedded_images':images,'unique_rgba8_bytes':sum(x['rgba8_bytes'] for x in {x['sha256']:x for x in images}.values())}

def export(m,s):return m.glb_scene(s).export(file_type='glb',include_normals=True)
def locator(m):
    pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.asarray(m.vertices*1000,dtype=np.float64),deep=True));cells=vtk.vtkCellArray();f=np.asarray(m.faces,dtype=np.int64);cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*len(f)+1,3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(f.ravel(),deep=True));p=vtk.vtkPolyData();p.SetPoints(pts);p.SetPolys(cells);l=vtk.vtkStaticCellLocator();l.SetDataSet(p);l.BuildLocator();return l

def distance(m,target,rng):
    t=m.triangles*1000;u=rng.random((len(t),3,2));u=np.where(u.sum(axis=-1,keepdims=True)>1,1-u,u);sample=t[:,None,0]+u[:,:,0,None]*(t[:,None,1]-t[:,None,0])+u[:,:,1,None]*(t[:,None,2]-t[:,None,0]);points=np.vstack((m.vertices*1000,t.mean(axis=1),sample.reshape(-1,3)))
    p=[0.,0.,0.];cid=vtk.reference(0);sid=vtk.reference(0);d=vtk.reference(0.);mx=0.
    for x in points:target.FindClosestPoint(x,p,cid,sid,d);mx=max(mx,float(d))
    return len(points),mx**.5

def main():
    p=argparse.ArgumentParser();p.add_argument('--qa',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--resume',action='store_true');p.add_argument('--variants',nargs='+');a=p.parse_args();meta=json.loads((Path(__file__).parent/'meta.json').read_text());ref=meta.get('historical_v20',meta)['qa']['variant_sha256'];rng=np.random.default_rng(3);report=json.loads(a.out.read_text()) if a.resume and a.out.exists() else {'variants':{},'changed_parts':{}}
    for color in old.FINISH:
      for state in ('off','on'):
        k=f'{color}-{state}'
        if a.variants and k not in a.variants:continue
        if a.resume and k in report['variants']:
            c=(a.qa/(k+'.glb')).read_bytes();assert sha(c)==report['variants'][k]['optimized_sha256'];report['variants'][k].update(attributes_and_images(c));a.out.write_text(json.dumps(report,indent=2));continue
        s=old.build(color,state);t=new.build(color,state);b=export(old,s);c=export(new,t);assert sha(b)==ref[k];assert c==(a.qa/(k+'.glb')).read_bytes();ib,mb=info(b);ic,mc=info(c);assert mb==mc,k;assert list(s.geometry)==list(t.geometry)
        for name,m in s.geometry.items():
            q=t.geometry[name];assert m.euler_number==q.euler_number and len(m.split(only_watertight=False))==len(q.split(only_watertight=False)),name
            assert np.allclose(m.bounds,q.bounds,atol=1e-5),name
            if k=='desert-off' and (not np.array_equal(m.vertices,q.vertices) or not np.array_equal(m.faces,q.faces)):
                n1,d1=distance(m,locator(q),rng);n2,d2=distance(q,locator(m),rng);report['changed_parts'][name]={'before_triangles':len(m.faces),'after_triangles':len(q.faces),'sample_points':n1+n2,'max_sampled_mm':max(d1,d2)}
        report['variants'][k]={'before':ib,'after':ic,'baseline_sha256':sha(b),'optimized_sha256':sha(c),'materials_textures_topology_match':True,**attributes_and_images(c)};a.out.write_text(json.dumps(report,indent=2));print(k,ib,ic,flush=True)
    print('PASS',sum(v['sample_points'] for v in report['changed_parts'].values()),max(v['max_sampled_mm'] for v in report['changed_parts'].values()),flush=True)
if __name__=='__main__':main()
