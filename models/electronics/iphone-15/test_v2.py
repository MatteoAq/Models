"""R001 v2: reproducible geometry, GLB and visual comparison. No external assets."""
import argparse,hashlib,io,json,struct
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Point,Polygon
from shapely.ops import unary_union
import model as base
import model_v2 as v2
from audit_preview import render,sheet
SIZES=(65,107780)
BASE_SHA='7e3effec6671b533f6d9fb3c411ef4aa74e04d7fcc0459c7c49e1dd7bd9f50af'
def sha(data):return hashlib.sha256(data).hexdigest()
def export(s):return v2.glb_scene(s).export(file_type='glb',include_normals=True)
def section(m,axis,val,plane_axes):
    p=m.vertices[m.faces]*1000
    faces=p[np.all(np.isclose(p[:,:,axis],val,atol=1e-5),axis=1)]
    return unary_union([Polygon(t[:,plane_axes]) for t in faces if Polygon(t[:,plane_axes]).area>1e-10])
def check(s,lit):
    v2.validate(s)
    assert len(s.geometry)==SIZES[0] and sum(len(m.faces) for m in s.geometry.values())==SIZES[1]
    frame=s.geometry['Aluminium enclosure']
    for name,side,y,length,width in v2.CONTROLS:
        face=section(frame,0,side*v2.W/2,[1,2]);floor=section(frame,0,side*(v2.W/2-.28),[1,2]);p=Point(0,y)
        assert not face.covers(p) and floor.covers(p),name
    for side,y,depth in [(1,v2.MUTE_Y,.36),(-1,v2.MMWAVE_Y,.14)]:
        assert not section(frame,0,side*v2.W/2,[1,2]).covers(Point(0,y))
        assert section(frame,0,side*(v2.W/2-depth),[1,2]).covers(Point(0,y))
    bottom=section(frame,2,-v2.H/2,[0,1]);assert not bottom.covers(Point(0,0))
    assert section(frame,2,-v2.H/2+2.1,[0,1]).covers(Point(0,0))
    for x in v2.PORTS:
        assert not bottom.covers(Point(x,0)) and section(frame,2,-v2.H/2+.9,[0,1]).covers(Point(x,0))
    front=[section(s.geometry[n],1,3.9,[0,2]) for n in ('Front black glass','OLED inactive surface','Dynamic Island sensor mask')]
    for i,a in enumerate(front):
        assert a.area>1
        for b in front[i+1:]: assert a.intersection(b).area<1e-6
    rear=section(s.geometry['Rear matte glass'],1,-3.9,[0,2]);assert not rear.covers(Point(*v2.CENTER))
    max_rear=max(-m.bounds[0,1] for n,m in s.geometry.items() if n.startswith('Lens '));assert abs(max_rear-v2.D/2000-.00348)<1e-7
    b=export(s);assert b[:4]==b'glTF';length=struct.unpack('<I',b[12:16])[0];doc=json.loads(b[20:20+length])
    assert len(doc['meshes'])==SIZES[0] and bool(doc.get('textures'))==lit
    for m in doc['meshes']:
        for p in m['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes'] and p['material']<len(doc['materials'])
    if lit:assert any('TEXCOORD_0' in p['attributes'] for m in doc['meshes'] for p in m['primitives'])
    restored=trimesh.load(io.BytesIO(b),file_type='glb',force='scene')
    assert len(restored.geometry)==SIZES[0] and np.allclose(restored.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in restored.geometry.values())==SIZES[1]
    for n,m in restored.geometry.items():
        q=m.copy();q.merge_vertices(merge_tex=True,merge_norm=True);assert q.is_watertight,n
    return b
def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--render',action='store_true');a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    old=base.glb_scene(base.build()).export(file_type='glb',include_normals=True)
    assert sha(old)==BASE_SHA
    (out/'v1-blue-off.glb').write_bytes(old)
    results={}
    for color in v2.FINISH:
        for state in ('off','on'):
            key=f'{color}-{state}';s=v2.build(color,state);b=check(s,state=='on');assert b==export(v2.build(color,state));(out/(key+'.glb')).write_bytes(b);results[key]={'bytes':len(b),'sha256':sha(b)};print(key,results[key],flush=True)
    (out/'results.json').write_text(json.dumps(results,indent=2)+'\n')
    print('PASS: all ten variants, real pockets, disjoint front surfaces, GLB round trip, normals and deterministic exports; baseline unchanged',flush=True)
    if not a.render:return
    for rig in ('soft','contrast'):
        render(out/'v1-blue-off.glb',out/f'v1-{rig}',rig)
        for key in results:
            render(out/(key+'.glb'),out/f'{key}-{rig}',rig,None if key in ('blue-off','blue-on') else ('rear-3q','front-3q','camera'))
        sheet([('v1',out/f'v1-{rig}'),('v2',out/f'blue-off-{rig}')],out/f'comparison-{rig}.png',[('rear','Rear'),('front','Front'),('rear-3q','3/4 rear'),('camera-edge','Camera edge'),('port','USB-C'),('buttons','Controls')],thumb=(384,480))
        sheet([(c,out/f'{c}-off-{rig}') for c in v2.FINISH],out/f'colors-{rig}.png',[('rear-3q','Rear'),('camera','Optics')],thumb=(320,400))
        sheet([(c,out/f'{c}-on-{rig}') for c in v2.FINISH],out/f'lit-{rig}.png',[('front-3q','Screen')],thumb=(320,400))
    sheet([('soft',out/'blue-off-soft'),('contrast',out/'blue-off-contrast')],out/'edge-comparison.png',[('power-side','Power side'),('volume-side','Volume side'),('top','Top'),('bottom','Bottom'),('screen-detail','Front detail')],thumb=(384,480))
    print('Rendered all ten combinations under two rigs; open PNGs to perform visual review.',flush=True)
if __name__=='__main__':main()
