"""Check actual case/phone mesh collision and containment; regenerate assembled GLBs."""
import argparse,hashlib,io,json,struct
from pathlib import Path
import numpy as np
import trimesh
import vtk
from vtk.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
import model as old
import model_v2 as v
from shapely.geometry import Polygon, Point, MultiPoint

PARAMS=[{},dict(wall=1.8,back=1.65),dict(clearance=.85,lip=1.25),dict(wall=1.7,back=1.2)]

def polydata(m):
    p=vtk.vtkPolyData();pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.ascontiguousarray(m.vertices*1000),deep=True));p.SetPoints(pts)
    cells=vtk.vtkCellArray();cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*(len(m.faces)+1),3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(np.ascontiguousarray(m.faces.ravel(),dtype=np.int64),deep=True));p.SetPolys(cells);return p

def fit(scene):
    c=polydata(scene.geometry['Case shell']);vertices=[];collisions=[]
    for name,m in scene.geometry.items():
        if name=='Case shell':continue
        cf=vtk.vtkCollisionDetectionFilter();cf.SetInputData(0,c);cf.SetInputData(1,polydata(m));cf.SetTransform(0,vtk.vtkTransform());cf.SetTransform(1,vtk.vtkTransform());cf.SetCollisionModeToFirstContact();cf.SetBoxTolerance(0);cf.SetCellTolerance(0);cf.Update()
        if cf.GetNumberOfContacts():collisions.append(name)
        vertices.append(m.vertices*1000)
    pts=vtk.vtkPoints();pts.SetData(numpy_to_vtk(np.ascontiguousarray(np.concatenate(vertices)),deep=True));cloud=vtk.vtkPolyData();cloud.SetPoints(pts)
    inside=vtk.vtkSelectEnclosedPoints();inside.SetInputData(cloud);inside.SetSurfaceData(c);inside.SetTolerance(1e-8);inside.CheckSurfaceOn();inside.Update()
    count=int(np.count_nonzero(vtk_to_numpy(inside.GetOutput().GetPointData().GetArray('SelectedPoints'))))
    return {'phone_parts':len(vertices),'phone_vertices':sum(map(len,vertices)),'collisions':collisions,'vertices_inside_shell':count}

def details(profile,scene,kw):
    p=v.PRESETS[profile];source=v.case.phone_source(p);walls=v.builder(p,kw)
    port=next(d for d in v.DETAILS[profile] if d.name=='USB-C')
    assert Polygon(walls.ring(port,0)).covers(Polygon(v.case.base.outline(8.61,2.7,1.2,20)))
    apertures=[Polygon(walls.ring(d,0)) for d in v.DETAILS[profile] if d.name in ('speaker','microphone')]
    for x in source.PORTS:assert any(a.covers(Point(x,0).buffer(.675,quad_segs=12)) for a in apertures),x
    for d in v.DETAILS[profile]:
        if d.kind=='button' or d.name=='mute':
            target={'power':'Power','volume up':'Volume up','volume down':'Volume down','mute':'Mute switch pocket'}[d.name]
            pts=scene.geometry['Phone / '+target].vertices[:,[0,2,1]]*[1000,1000,-1000]
            shape=Polygon(walls.ring(d,0))
            assert shape.buffer(1e-7).covers(MultiPoint(pts[:,1:]).convex_hull),d.name


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--profile',choices=v.PRESETS,required=True);p.add_argument('--index',type=int,choices=range(4),required=True);p.add_argument('--dense',action='store_true');p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    s=v.build(v.PRESETS[a.profile],phone=True,screen='on',dense=a.dense,**PARAMS[a.index]);details(a.profile,s,PARAMS[a.index]);r=fit(s);r.update(profile=a.profile,parameters=PARAMS[a.index],dense=a.dense,shell_triangles=len(s.geometry['Case shell'].faces));a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2)+'\n');print(r,flush=True)
    assert not r['collisions'] and not r['vertices_inside_shell'],r

if __name__=='__main__':main()
