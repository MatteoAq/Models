"""R002 independent geometry, export and two-rig visual audit."""
import argparse,hashlib,io,json,struct,sys
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Point,Polygon
from shapely.ops import unary_union
import model as base
import model_v2 as v2
SIZES=(71,106396)
BASE_SHA='85af54894deb10c9d20b1fe8f357020f4e9c310a03230612244284026e1e79b9'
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
        face=section(frame,0,side*v2.W/2,[1,2]);floor=section(frame,0,side*(v2.W/2-.29),[1,2]);p=Point(0,y)
        assert not face.covers(p) and floor.covers(p),name
    for y,depth in [(v2.SILENT,.36),(v2.SIM,.24)]:
        assert not section(frame,0,v2.W/2,[1,2]).covers(Point(0,y))
        assert section(frame,0,v2.W/2-depth,[1,2]).covers(Point(0,y))
    bottom=section(frame,2,-v2.H/2,[0,1]);assert not bottom.covers(Point(0,0))
    assert section(frame,2,-v2.H/2+2.4,[0,1]).covers(Point(0,0))
    for x in base.PORT_X:
        assert not bottom.covers(Point(x,0)) and section(frame,2,-v2.H/2+.95,[0,1]).covers(Point(x,0))
    assert sum(n.startswith('Acoustic grille ') for n in s.geometry)==8
    assert sum(n.startswith('Lightning contact ') for n in s.geometry)==8
    assert not any('Dynamic Island' in n or 'USB' in n for n in s.geometry)
    assert not base.display_shape().covers(Point(0,v2.DH/2-2)) and base.display_shape().covers(Point(0,v2.DH/2-8))
    front=[section(s.geometry[n],1,v2.Z,[0,2]) for n in ('Front black glass','OLED notched active area')]
    assert all(a.area>1 for a in front) and front[0].intersection(front[1]).area<1e-6
    rear=section(s.geometry['Rear glossy glass'],1,-v2.Z,[0,2]);assert not rear.covers(Point(*v2.CAMERA_CENTER))
    top=section(s.geometry['Camera glass plateau'],1,-v2.Z-v2.P.camera_height,[0,2]);assert np.isclose(top.bounds[2]-top.bounds[0],v2.CAMERA_TOP,atol=1e-5)
    for i,(x,y) in enumerate(base.LENS_CENTERS,1):
        q=s.geometry[f'Lens {i} metal rim'];assert np.allclose(q.bounds.mean(axis=0)[[0,2]],[x/1000,y/1000],atol=1e-7)
        assert np.isclose(-q.bounds[0,1]-v2.D/2000,.0025,atol=1e-8)
    b=export(s);assert b[:4]==b'glTF';length=struct.unpack('<I',b[12:16])[0];doc=json.loads(b[20:20+length])
    assert len(doc['meshes'])==SIZES[0] and len(doc['textures'])>=2
    for m in doc['meshes']:
        for p in m['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes'] and p['material']<len(doc['materials'])
    def mesh_material(name):
        m=next(m for m in doc['meshes'] if m.get('name')==name)
        assert 'TEXCOORD_0' in m['primitives'][0]['attributes']
        return doc['materials'][m['primitives'][0]['material']]
    pbr=mesh_material('Camera glass plateau')['pbrMetallicRoughness'];assert 'baseColorTexture' in pbr and 'metallicRoughnessTexture' in pbr
    if lit:assert 'emissiveTexture' in mesh_material('OLED notched active area')
    restored=trimesh.load(io.BytesIO(b),file_type='glb',force='scene')
    assert len(restored.geometry)==SIZES[0] and np.allclose(restored.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in restored.geometry.values())==SIZES[1]
    for n,m in restored.geometry.items():
        q=m.copy();q.merge_vertices(merge_tex=True,merge_norm=True);assert q.is_watertight,n
    return b

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--render',action='store_true');p.add_argument('--variant');a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    old=base.glb_scene(base.build()).export(file_type='glb',include_normals=True)
    assert sha(old)==BASE_SHA
    (out/'v1-blue-off.glb').write_bytes(old)
    results=json.loads((out/'results.json').read_text()) if (out/'results.json').exists() else {}
    for color in v2.COLORS:
        for state in ('off','on'):
            key=f'{color}-{state}'
            if a.variant and key!=a.variant:continue
            s=v2.build(color,state);b=check(s,state=='on');assert b==export(v2.build(color,state))
            (out/(key+'.glb')).write_bytes(b);results[key]={'bytes':len(b),'sha256':sha(b)};print(key,results[key],flush=True)
            (out/'results.json').write_text(json.dumps(results,indent=2)+'\n')
    print('PASS: selected variants, true pockets, disjoint front surfaces, procedural PBR maps, GLB round trip and deterministic exports; baseline unchanged',flush=True)
    if not a.render:return
    sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'iphone-15'))
    from audit_preview import render,sheet
    from PIL import Image
    assert len(results)==12
    def render_aa(path,folder,rig,views=None):
        render(path,folder,rig,views,size=(1280,1600))
        for file in folder.glob('*.png'):
            im=Image.open(file);im.resize((640,800),Image.Resampling.LANCZOS).save(file)
    for rig in ('soft','contrast'):
        render_aa(out/'v1-blue-off.glb',out/f'v1-{rig}',rig)
        for key in results:
            assert sha((out/(key+'.glb')).read_bytes())==results[key]['sha256']
            render_aa(out/(key+'.glb'),out/f'{key}-{rig}',rig,None if key in ('blue-off','blue-on') else ('rear-3q','front-3q','camera'))
        sheet([('v1',out/f'v1-{rig}'),('v2',out/f'blue-off-{rig}')],out/f'comparison-{rig}.png',[('rear','Rear'),('front','Front'),('rear-3q','3/4 rear'),('camera-edge','Camera edge'),('port','Lightning'),('buttons','Controls')],thumb=(384,480))
        sheet([(c,out/f'{c}-off-{rig}') for c in v2.COLORS],out/f'colors-{rig}.png',[('rear-3q','Rear'),('camera','Optics')],thumb=(280,350))
        sheet([(c,out/f'{c}-on-{rig}') for c in v2.COLORS],out/f'lit-{rig}.png',[('front-3q','Screen')],thumb=(280,350))
    sheet([('soft',out/'blue-off-soft'),('contrast',out/'blue-off-contrast')],out/'edge-comparison.png',[('power-side','Power side'),('volume-side','Volume side'),('top','Top'),('bottom','Bottom'),('screen-detail','Front detail')],thumb=(384,480))
    print('Rendered all 12 combinations under two rigs; open PNGs to perform visual review.',flush=True)
if __name__=='__main__':main()
