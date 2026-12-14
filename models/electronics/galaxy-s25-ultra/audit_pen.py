"""Inspect the actual GLB's five S Pen nodes at seated, ejected, detached positions."""
import argparse
import hashlib
from pathlib import Path
import numpy as np
import trimesh
import audit_preview_s25_ultra as preview

VIEWS=(
    ('seated',(0.,0.,0.),(.25,-1.,-.35),(.0309,-.0814,0),.014),
    ('ejected',(0.,-.025,0.),(.35,-.65,-1.),(.024,-.087,0),.036),
    ('detached',(.025,.02885,0.),(.10,.04,-1.),(.012,0,0),.106),
)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True);original=a.glb.read_bytes();sha=hashlib.sha256(original).hexdigest()
    for name,delta,view,target,scale in VIEWS:
        scene=trimesh.load(a.glb,force='scene');baseline={node:scene.graph[node] for node in scene.graph.nodes_geometry};moved=[]
        for node,(transform,geometry) in baseline.items():
            if geometry.startswith('S Pen '):
                transform=transform.copy();transform[:3,3]+=np.asarray(delta)
                scene.graph.update(frame_to=node,frame_from=scene.graph.base_frame,matrix=transform,geometry=geometry);moved.append(node)
        assert len(moved)==5
        for node,(transform,geometry) in baseline.items():
            actual,g=scene.graph[node];expected=transform.copy()
            if node in moved:expected[:3,3]+=delta
            assert geometry==g and np.allclose(actual,expected,atol=1e-10)
        copy=a.out/f'{name}.glb';copy.write_bytes(scene.export(file_type='glb',include_normals=True))
        preview.r.VIEWS=[(name,view,target,scale,False)]
        for rig in ('soft','contrast'):
            preview.render(copy,a.out/rig,rig,[name],size=(1000,1250))
    assert hashlib.sha256(a.glb.read_bytes()).hexdigest()==sha
    print('PASS: five S Pen nodes moved without changing other nodes or the input GLB',sha)


if __name__=='__main__':main()
