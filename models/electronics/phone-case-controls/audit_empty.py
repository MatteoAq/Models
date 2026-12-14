"""R012: repeatable empty-shell audit. Fit on accepted phones is separate."""
import argparse, hashlib, io, json, struct
from pathlib import Path
import numpy as np
import trimesh
import vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
from shapely.geometry import Polygon,Point
import model as old
import model_v2 as v


def topology(m):
    assert np.isfinite(m.vertices).all() and (m.area_faces>1e-12).all()
    assert m.is_watertight and m.is_winding_consistent and m.volume>0 and m.body_count==1 and m.euler_number==-8


def section(m,z):
    s=m.section(plane_origin=[0,0,z],plane_normal=[0,0,1]);assert s is not None
    a=Polygon()
    for path in s.discrete:
        p=Polygon(path[:,:2]);assert p.is_valid
        a=a.symmetric_difference(p)
    return a


def geometry(p,**kw):
    m=v.shell(p,**kw);topology(m)
    w=kw.get('wall',1.5);b=kw.get('back',1.45);c=kw.get('clearance',.65);lip=kw.get('lip',1.05);d=p.depth
    assert np.allclose(m.extents[:2],[p.width+2*(w+c+.55),p.height+2*(w+c)],atol=1e-8)
    assert np.isclose(m.bounds[0,2],-d/2-lip) and m.bounds[1,2]>=d/2+p.camera_rise+.55-1e-8
    s=section(m,1.0);assert not s.covers(Point(0,0));assert s.covers(Point(p.width/2+c+w*.5,0))
    name=next(k for k,q in v.PRESETS.items() if p==q)
    q=section(m,0.)
    def at(detail,offset):
        if detail.side=='bottom':return Point(detail.center,-p.height/2-offset)
        return Point((p.width/2+offset)*(1 if detail.side=='right' else -1),detail.center)
    for detail in v.DETAILS[name]:
        assert not q.covers(at(detail,c+.08)),detail.name
        assert q.covers(at(detail,c+w+.30))==(detail.kind=='button'),detail.name
        assert q.covers(at(detail,c+w/2))==(detail.kind=='button'),detail.name
    assert s.covers(Point(0,p.height/2+c+w*.5))
    q=section(m,d/2+.24+b*.5);assert q.covers(Point(0,0)) and not q.covers(Point(p.camera_x,p.camera_y))
    q=section(m,d/2+.24+b+.05);assert not q.covers(Point(0,0)) and not q.covers(Point(p.camera_x,p.camera_y));assert q.area>0
    q=section(m,-d/2-lip+.1);assert q.covers(Point(p.width/2-.1,0)) and not q.covers(Point(p.width/2-1,0))
    return m


def locator(m):
    pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.asarray(m.vertices,dtype=np.float64),deep=True))
    f=np.asarray(m.faces,dtype=np.int64);cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*(len(f)+1),3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(f.ravel(),deep=True))
    poly=vtk.vtkPolyData();poly.SetPoints(pts);poly.SetPolys(cells);loc=vtk.vtkStaticCellLocator();loc.SetDataSet(poly);loc.BuildLocator();return loc


def deviation(m,target,rng):
    tri=m.triangles;points=[m.vertices,tri.mean(axis=1)]
    for _ in range(3):
        q=rng.random((len(tri),2));q=np.where(q.sum(axis=1)[:,None]>1,1-q,q);points.append(tri[:,0]+q[:,0,None]*(tri[:,1]-tri[:,0])+q[:,1,None]*(tri[:,2]-tri[:,0]))
    points=np.concatenate(points);loc=locator(target);closest=[0.,0.,0.];cid=vtk.reference(0);sid=vtk.reference(0);d=vtk.reference(0.);mx=0.
    for p in points:loc.FindClosestPoint(p,closest,cid,sid,d);mx=max(mx,float(d))
    return len(points),mx**.5


def describe(raw,finish):
    assert raw[:4]==b'glTF';length=struct.unpack_from('<I',raw,12)[0];doc=json.loads(raw[20:20+length]);data=raw[28+length:]
    assert len(doc['meshes'])==1 and len(doc['materials'])==1
    p=doc['meshes'][0]['primitives'][0];assert len(doc['meshes'][0]['primitives'])==1
    a=doc['accessors'][p['attributes']['NORMAL']];b=doc['bufferViews'][a['bufferView']]
    assert a['componentType']==5126 and b.get('byteStride',12)==12
    q=np.frombuffer(data,dtype='<f4',count=a['count']*3,offset=b.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,3)
    assert np.isfinite(q).all() and np.max(np.abs(np.linalg.norm(q,axis=1)-1))<1e-4
    mat=doc['materials'][0];_,rough,tr,ior,tint=v.MATERIALS[finish];f=mat['pbrMetallicRoughness'];assert np.isclose(f['roughnessFactor'],rough) and f['baseColorFactor'][3]==1 and mat.get('alphaMode','OPAQUE')=='OPAQUE'
    if tr:
        e=mat['extensions'];assert e['KHR_materials_transmission']['transmissionFactor']==tr and e['KHR_materials_ior']['ior']==ior
        vol=e['KHR_materials_volume'];assert np.isclose(vol['thicknessFactor'],.00145) and vol['attenuationColor']==list(tint) and np.isclose(vol['attenuationDistance'],.008)
        assert set(e)<=set(doc['extensionsUsed'])
    else:assert 'extensions' not in mat
    t=trimesh.load_scene(io.BytesIO(raw),file_type='glb',process=False);m=t.geometry['Case shell'].copy();m.merge_vertices(merge_tex=True,merge_norm=True);m.apply_scale(1000);topology(m)
    stats={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'triangles':doc['accessors'][p['indices']]['count']//3,'exported_vertices':doc['accessors'][p['attributes']['POSITION']]['count'],'welded_vertices':len(m.vertices),'materials':1,'primitives':1,'textures':len(doc.get('textures',[])),'decoded_texture_bytes':0}
    return stats,mat,t.extents


def main():
    a=argparse.ArgumentParser();a.add_argument('--exports',type=Path,required=True);a.add_argument('--out',type=Path,required=True);a.add_argument("--profile",choices=v.PRESETS);a.add_argument("--historical-audit",type=Path);args=a.parse_args()
    prior=json.loads(args.historical_audit.read_text())['variants'] if args.historical_audit else {};result={'variants':{},'geometry':{}};rng=np.random.default_rng(20261214)
    for n,p in v.PRESETS.items():
        if args.profile and args.profile!=n:continue
        result['geometry'][n]=[]
        for kw in [{},dict(wall=1.8,back=1.65),dict(clearance=.85,lip=1.25),dict(wall=1.7,back=1.2)]:
            lo=geometry(p,**kw);hi=geometry(p,dense=True,**kw);assert np.allclose(lo.bounds,hi.bounds,atol=1e-8)
            count1,d1=deviation(lo,hi,rng);count2,d2=deviation(hi,lo,rng)
            result['geometry'][n].append({'parameters':kw,'working_triangles':len(lo.faces),'dense_triangles':len(hi.faces),'working_vertices':len(lo.vertices),'dense_vertices':len(hi.vertices),'working_volume_mm3':lo.volume,'dense_volume_mm3':hi.volume,'sample_count':count1+count2,'max_sample_mm':max(d1,d2)})
        for f in v.MATERIALS:
            k=f'{n}_{f}_empty';row={};mats=[]
            for label,mod,dense in [('historical',old,False),('dense',v,True),('optimized',v,False)]:
                kw={'dense':dense} if mod is v else {};path=args.exports/label/(k+'.glb')
                if mod is old and k in prior:
                    raw=path.read_bytes();assert hashlib.sha256(raw).hexdigest()==prior[k]['historical']['sha256'] and len(raw)==prior[k]['historical']['bytes']
                else:
                    raw=mod.export(mod.PRESETS[n],f,**kw);assert raw==mod.export(mod.PRESETS[n],f,**kw)
                    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
                stats,mat,extent=describe(raw,f);row[label]=stats;mats.append(mat)
                assert np.allclose(extent,mod.shell(mod.PRESETS[n],**kw).extents[[0,1,2]]/1000,atol=1e-7)
            assert mats[0]==mats[1]==mats[2];result['variants'][k]=row
            print(k,row['optimized']['triangles'],row['optimized']['bytes'],flush=True)
    for kw in [dict(wall=.4),dict(clearance=.1),dict(back=float('nan')),dict(lip=.2)]:
        try:v.shell(**kw)
        except ValueError:pass
        else:raise AssertionError(kw)
    result['sample_count']=sum(x['sample_count'] for a in result['geometry'].values() for x in a);result['max_sample_mm']=max(x['max_sample_mm'] for a in result['geometry'].values() for x in a)
    args.out.write_text(json.dumps(result,indent=2)+'\n');print(result['sample_count'],result['max_sample_mm'],flush=True)


if __name__=='__main__':main()
