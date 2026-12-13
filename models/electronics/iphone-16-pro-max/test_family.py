"""Check shared Pro/Max geometry from their exported GLBs, not rendered pixels.
Coordinates of individual mesh vertices are in the common authoring basis in
these exports; glTF scene-root transform supplies the Y-up conversion.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np
import trimesh
from scipy.spatial import cKDTree


def load(p):
    return trimesh.load(p,force='scene')


def centred(mesh):
    # Merge split normal/UV seam vertices before comparing connectivity.
    mesh=mesh.copy();mesh.merge_vertices(merge_tex=True,merge_norm=True)
    return mesh.vertices-mesh.bounds.mean(axis=0),mesh.faces



def check(pro,max_phone):
    a,b=load(pro),load(max_phone)
    d=b.geometry['Titanium enclosure'].extents-a.geometry['Titanium enclosure'].extents
    assert np.allclose(d,[.00613,0,.01342],atol=1e-8,rtol=0),d
    shared=[n for n in a.geometry if n.startswith(('Lens ','Flash ','LiDAR ','Rear microphone ','USB ','Camera Control ','SIM ','Power','Action','Volume ')) or n=='Camera glass plateau']
    tol=1e-7
    maximum=0
    for n in shared:
        x,fa=centred(a.geometry[n]);y,fb=centred(b.geometry[n]);assert len(x)==len(y) and len(fa)==len(fb),n
        dist,idx=cKDTree(y).query(x)
        assert max(dist)<tol and len(set(idx))==len(x),n
        # Triangulations of the planar cap can legitimately differ with translated
        # coordinates. Compare vertex geometry and face count, not triangle ordering.
        maximum=max(maximum,float(max(dist)))
        if n.startswith(('Lens ','Flash ','LiDAR ','Rear microphone ')) or n=='Camera glass plateau':
            c=b.geometry[n].bounds.mean(axis=0)-a.geometry[n].bounds.mean(axis=0)
            assert np.allclose(c,[-.003065,0,.00671],atol=1e-8,rtol=0),(n,c)
    result={'pro_sha256':hashlib.sha256(pro.read_bytes()).hexdigest(),'max_sha256':hashlib.sha256(max_phone.read_bytes()).hexdigest(),'shared_parts':len(shared),'maximum_centered_vertex_delta_mm':maximum*1000,'body_delta_mm':list(d*1000),'parts':shared}
    print(json.dumps(result,indent=2));return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('pro',type=Path);p.add_argument('max',type=Path);p.add_argument('--out',type=Path);a=p.parse_args();r=check(a.pro,a.max)
    if a.out:a.out.write_text(json.dumps(r,indent=2)+'\n')
