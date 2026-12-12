"""R011 tests: geometry, visual-proxy fit, through openings and GLB roundtrip."""
import argparse,hashlib,io,json,struct
from dataclasses import replace
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Polygon,Point
import vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
import model


def polydata(m):
    p=vtk.vtkPolyData();pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.ascontiguousarray(m.vertices*1000),deep=True));p.SetPoints(pts)
    cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*(len(m.faces)+1),3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(np.ascontiguousarray(m.faces.ravel(),dtype=np.int64),deep=True));p.SetPolys(cells);return p


def fit(scene):
    c=polydata(scene.geometry['Case shell']);count=0;vertices=[]
    for name,m in scene.geometry.items():
        if name=='Case shell':continue
        cf=vtk.vtkCollisionDetectionFilter();cf.SetInputData(0,c);cf.SetInputData(1,polydata(m));cf.SetTransform(0,vtk.vtkTransform());cf.SetTransform(1,vtk.vtkTransform());cf.SetCollisionModeToFirstContact();cf.SetBoxTolerance(0);cf.SetCellTolerance(0);cf.Update()
        assert cf.GetNumberOfContacts()==0,name
        count+=1;vertices.append(m.vertices*1000)
    # Surface intersections alone would miss a part entirely enclosed in material.
    pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.ascontiguousarray(np.concatenate(vertices)),deep=True));cloud=vtk.vtkPolyData();cloud.SetPoints(pts)
    inside=vtk.vtkSelectEnclosedPoints();inside.SetInputData(cloud);inside.SetSurfaceData(c);inside.SetTolerance(1e-8);inside.CheckSurfaceOn();inside.Update()
    selected=vtk_to_numpy(inside.GetOutput().GetPointData().GetArray('SelectedPoints'));assert not np.any(selected),'phone vertex inside case material'
    return count


def section(m,z):
    s=m.section(plane_origin=[0,0,z],plane_normal=[0,0,1]);assert s is not None
    a=Polygon()
    for path in s.discrete:
        p=Polygon(path[:,:2]);assert p.is_valid
        a=a.symmetric_difference(p)
    return a


def topology(m):
    assert np.isfinite(m.vertices).all() and (m.area_faces>1e-12).all()
    assert m.is_watertight and m.is_winding_consistent and m.volume>0 and m.body_count==1
    assert m.euler_number==-2 # genus 2: rear camera + bottom opening


def geometry(p,**kw):
    m=model.shell(p,**kw);topology(m)
    w=kw.get('wall',1.5);b=kw.get('back',1.45);c=kw.get('clearance',.65);lip=kw.get('lip',1.05);d=p.depth
    assert np.allclose(m.extents[:2],[p.width+2*(w+c),p.height+2*(w+c)],atol=1e-8)
    assert np.isclose(m.bounds[0,2],-d/2-lip) and m.bounds[1,2]>=d/2+p.camera_rise+.55-1e-8
    # Mid-height shell is a ring with cavity; use section at z=1 away from aperture's end.
    s=section(m,1.0);assert not s.covers(Point(0,0));assert s.covers(Point(p.width/2+c+w*.5,0))
    assert not s.covers(Point(p.bottom_x,-p.height/2-c-w*.5));assert s.covers(Point(0,p.height/2+c+w*.5))
    # Back plate is solid except camera hole; measured rear wall thickness.
    q=section(m,d/2+.24+b*.5);assert q.covers(Point(0,0)) and not q.covers(Point(p.camera_x,p.camera_y))
    q=section(m,d/2+.24+b+.05);assert not q.covers(Point(0,0)) and not q.covers(Point(p.camera_x,p.camera_y));assert q.area>0
    # Check retainer lip and display clearance at a plane inside the lip.
    q=section(m,-d/2-lip+.1);assert q.covers(Point(p.width/2-.1,0)) and not q.covers(Point(p.width/2-1,0))
    return m


def glb_doc(raw):
    assert raw[:4]==b'glTF';return json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])


def verify(p,finish,phone,screen):
    raw=model.export(p,finish,phone=phone,screen=screen);assert raw==model.export(p,finish,phone=phone,screen=screen)
    doc=glb_doc(raw);mat=next(x for x in doc['materials'] if x['name']=='Case_'+finish)
    assert mat.get('alphaMode','OPAQUE')=='OPAQUE' and mat['pbrMetallicRoughness']['baseColorFactor'][3]==1
    _,rough,tr,ior,tint=model.MATERIALS[finish];assert np.isclose(mat['pbrMetallicRoughness']['roughnessFactor'],rough)
    if tr:
        e=mat['extensions'];assert e['KHR_materials_transmission']['transmissionFactor']==tr and e['KHR_materials_ior']['ior']==ior
        assert np.isclose(e['KHR_materials_volume']['thicknessFactor'],.00145) and e['KHR_materials_volume']['attenuationColor']==list(tint)
        assert set(e)<=set(doc['extensionsUsed'])
    else:assert 'extensions' not in mat
    assert all('NORMAL' in x['attributes'] for m in doc['meshes'] for x in m['primitives'])
    restored=trimesh.load_scene(io.BytesIO(raw),file_type='glb',process=False);case=restored.geometry['Case shell'].copy();case.merge_vertices(merge_tex=True,merge_norm=True);topology(case)
    s=model.build(p,finish,phone=phone,screen=screen)
    assert len(restored.geometry)==len(s.geometry) and sum(len(m.faces) for m in restored.geometry.values())==sum(len(m.faces) for m in s.geometry.values())
    assert np.allclose(restored.extents,s.extents[[0,2,1]],atol=1e-7)
    return raw


def main():
    a=argparse.ArgumentParser();a.add_argument('--exports',type=Path,required=True);a.add_argument('--profile',choices=model.PRESETS);a.add_argument('--finish',choices=model.MATERIALS,nargs='+');a.add_argument('--skip-fit',action='store_true');a.add_argument('--fit-index',type=int,choices=range(4));p=a.parse_args();p.exports.mkdir(parents=True,exist_ok=True)
    for n,prof in model.PRESETS.items():
        if p.profile and n!=p.profile:continue
        # Parameter variation without resizing camera or phone; no arbitrary fit guarantee.
        if not p.skip_fit:
            for i,kw in enumerate([{},dict(wall=1.8,back=1.65),dict(clearance=.85,lip=1.25),dict(wall=1.7,back=1.2)]):
                if p.fit_index is not None and i!=p.fit_index:continue
                m=geometry(prof,**kw);count=fit(model.build(prof,phone=True,screen='on',**kw));print(n,'fit',i,'parts checked',count,'shell triangles',len(m.faces),flush=True)
        if p.fit_index is not None:continue
        for f in (p.finish or model.MATERIALS):
            for kind,phone,screen in [('empty',False,'off'),('fitted-off',True,'off'),('fitted-on',True,'on')]:
                raw=verify(prof,f,phone,screen);key=f'{n}_{f}_{kind}';(p.exports/(key+'.glb')).write_bytes(raw);print(key,len(raw),hashlib.sha256(raw).hexdigest(),flush=True)
    for kw in [dict(wall=.4),dict(clearance=.1),dict(back=float('nan')),dict(lip=.2)]:
        try:model.shell(**kw)
        except ValueError:pass
        else:raise AssertionError(kw)
    print('PASS',flush=True)

if __name__=='__main__':main()
