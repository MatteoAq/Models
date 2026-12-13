"""R001 v2.1 vs v2.2, matched GLB rendering and sampled surface error.
Requires VTK, same independent renderer as original acceptance. No external assets.
"""
import argparse,hashlib,json,struct
from pathlib import Path
import numpy as np
import vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray
from PIL import Image
import model_v2 as old
import model_v22 as new
from audit_preview import render,sheet,VIEWS

def export(m,color='blue',state='off'):
    return m.glb_scene(m.build(color,state)).export(file_type='glb',include_normals=True)

def glb_stats(b):
    n=struct.unpack_from('<I',b,12)[0];doc=json.loads(b[20:20+n]);p=[p for m in doc['meshes'] for p in m['primitives']]
    return dict(bytes=len(b),vertices=sum(doc['accessors'][x['attributes']['POSITION']]['count'] for x in p),triangles=sum(doc['accessors'][x['indices']]['count']//3 for x in p),materials=len(doc['materials']),primitives=len(p),textures=len(doc.get('textures',[])))

def locator(m):
    pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.asarray(m.vertices*1000,dtype=np.float64),deep=True))
    cells=vtk.vtkCellArray();f=np.asarray(m.faces,dtype=np.int64);cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*(len(f)+1),3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(f.ravel(),deep=True))
    poly=vtk.vtkPolyData();poly.SetPoints(pts);poly.SetPolys(cells)
    loc=vtk.vtkStaticCellLocator();loc.SetDataSet(poly);loc.BuildLocator();return loc

def directed(a,b):
    # All vertices and face centroids, plus edge midpoints. Measured mm, not CAD tolerance.
    loc=locator(b);t=a.triangles*1000;points=np.concatenate((a.vertices*1000,t.mean(axis=1),((t+np.roll(t,1,axis=1))*.5).reshape(-1,3)))
    q=[0.,0.,0.];cid=vtk.reference(0);sid=vtk.reference(0);d=vtk.reference(0.);mx=0.
    for p in points:loc.FindClosestPoint(p,q,cid,sid,d);mx=max(mx,float(d))
    return mx**.5,len(points)

def geometry(out):
    a,b=old.build(),new.build();assert set(a.geometry)==set(b.geometry)
    detail={};total=0
    for n,m in a.geometry.items():
        q=b.geometry[n];same=np.array_equal(m.vertices,q.vertices) and np.array_equal(m.faces,q.faces)
        v1,c1=(0.,0) if same else directed(m,q);v2,c2=(0.,0) if same else directed(q,m)
        total+=c1+c2;detail[n]=dict(triangles_before=len(m.faces),triangles_after=len(q.faces),max_sample_error_mm=max(v1,v2),samples=c1+c2)
    stats={}
    for state in ['off','on']:
        x,y=export(old,state=state),export(new,state=state)
        stats[state]={'before':glb_stats(x),'after':glb_stats(y)}
        if state=='off':assert hashlib.sha256(x).hexdigest()=='89a4fd49315bc3e5dffe1dd792b1e07f8bbbfcb11facd86c83d4df03d1b3ff07'
        # Compare actual material definitions and image bytes in the embedded GLB.
        def mat_data(v):
            size=struct.unpack_from('<I',v,12)[0];d=json.loads(v[20:20+size]);binary=v[28+size:];images=[]
            for i in d.get('images',[]):
                view=d['bufferViews'][i['bufferView']];pos=view.get('byteOffset',0);images.append(hashlib.sha256(binary[pos:pos+view['byteLength']]).hexdigest())
            return d['materials'],images
        assert mat_data(x)==mat_data(y)
    report=dict(stats=stats,parts=detail,max_sample_error_mm=max(v['max_sample_error_mm'] for v in detail.values()),samples=total,materials_and_embedded_image_hashes_equal=True)
    (out/'geometry.json').write_text(json.dumps(report,indent=2)+'\n');print({k:v for k,v in report.items() if k!='parts'})

def frames(out,qa,rig):
    baseline=out/'baseline.glb';baseline.write_bytes(export(old));candidate=qa/'blue-off.glb'
    views=[v[0] for v in VIEWS];render(baseline,out/f'baseline-{rig}',rig);render(candidate,out/f'candidate-{rig}',rig)
    groups={'body':['rear','front','rear-3q','front-3q','power-side','volume-side'],'details':['top','bottom','camera','camera-edge','port','buttons','screen-detail']}
    for label,vs in groups.items():sheet([(n,out/(n+'-'+rig)) for n in ('baseline','candidate')],out/f'compare-{rig}-{label}.png',[(v,v) for v in vs],thumb=(380,475))
    diffs={}
    for v in views:
        a,b=[np.asarray(Image.open(out/(n+'-'+rig)/(v+'.png')).convert('RGB')).astype(float) for n in ('baseline','candidate')];d=np.abs(a-b);diffs[v]={'mean_abs_channel':float(d.mean()),'fraction_pixels_any_channel_gt10':float((d.max(axis=2)>10).mean())}
    (out/f'pixels-{rig}.json').write_text(json.dumps(diffs,indent=2)+'\n')
    print(rig,'max mean',max(x['mean_abs_channel'] for x in diffs.values()),flush=True)

def colors(out,qa,rig,state):
    views=('rear-3q','front-3q','camera') if state=='off' else ('rear-3q','front-3q','screen-detail')
    for c in new.FINISH:render(qa/f'{c}-{state}.glb',out/f'{c}-{state}-{rig}',rig,views)
    sheet([(c,out/f'{c}-{state}-{rig}') for c in new.FINISH],out/f'colors-{state}-{rig}.png',[(v,v) for v in views],thumb=(320,400))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--qa',type=Path);p.add_argument('--geometry',action='store_true');p.add_argument('--rig',choices=('soft','contrast'));p.add_argument('--state',choices=('off','on'));a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    if a.geometry:geometry(a.out)
    elif a.state:colors(a.out,a.qa,a.rig,a.state)
    else:frames(a.out,a.qa,a.rig)
