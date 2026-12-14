"""R004 geometry, deterministic GLB, materials and independent visual-audit exports.
All geometry checks are on the actual generated meshes. Visual review is separate.
"""
import argparse, hashlib, io, json, struct
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
import model_v21 as m

ROOT=Path(__file__).resolve().parent
PARTS,TRIANGLES=71,59048
VARIANTS=[f'{color}-{state}' for color in m.FINISH for state in ('off','on')]

def sha(data):return hashlib.sha256(data).hexdigest()
def source_id():
    return sha(b''.join(p.read_bytes() for p in (ROOT/'model_v21.py',ROOT/'test_v21.py',ROOT.parent/'iphone-15'/'model.py')))
def export(scene):return m.glb_scene(scene).export(file_type='glb',include_normals=True)

def face_region(mesh,axis,coord,plane):
    """Union of actual triangles lying in the specified construction-mm plane."""
    t=mesh.triangles*1000
    t=t[np.isclose(t[:,:,axis],coord,atol=1e-6,rtol=0).all(axis=1)]
    polys=[Polygon(q[:,plane]) for q in t]
    return unary_union([p for p in polys if p.area>1e-10])

def radial(mesh,x,y):
    v=mesh.vertices*1000
    r=np.hypot(v[:,0]-x,v[:,2]-y)
    return r,-v[:,1]

def check(scene,lit):
    m.validate(scene);g=scene.geometry
    assert len(g)==PARTS and sum(len(q.faces) for q in g.values())==TRIANGLES
    assert 'SIM tray' in g and not any('mmWave' in n or 'Lightning' in n for n in g)
    assert np.allclose(g['OLED inactive surface'].extents[[0,2]],[m.DW/1000,m.DH/1000])
    a,b,c=(face_region(g[n],1,3.9,[0,2]) for n in ('Front black glass','OLED inactive surface','Dynamic Island sensor mask'))
    assert all(not x.is_empty for x in (a,b,c))
    assert max(a.intersection(b).area,a.intersection(c).area,b.intersection(c).area)<1e-7
    island=m.rounded(20.76,6.07,3.025,0,m.ISLAND)
    selfie=Point(7.1,m.ISLAND).buffer(1.05,quad_segs=24)
    assert b.symmetric_difference(m.rounded(m.DW,m.DH,m.DR).difference(island)).area<1e-6
    assert c.symmetric_difference(island.difference(selfie)).area<1e-6
    assert not c.covers(Point(7.1,m.ISLAND)) and not a.covers(Point(0,m.RECEIVER))
    assert g['Front camera optical glass'].euler_number==0
    assert g['Receiver perforated grille'].euler_number<0
    # Camera plateau aperture must remain entirely within the glass contour.
    footprint=m.rounded(35.93,35.93,13.50,*m.CENTER)
    rear=face_region(g['Rear matte glass'],1,-3.9,[0,2])
    assert not rear.is_empty and rear.intersection(footprint).area<1e-7
    assert m.rounded(m.GW-.09,m.GH-.09,m.GR-.045).contains(footprint)
    assert np.isclose(-g['Camera glass plateau'].bounds[0,1]-m.D/2000,.00185,atol=1e-9)
    support=m.rounded(35.93-2*2.68,35.93-2*2.68,13.50-2.68,*m.CENTER)
    for i,(x,y) in enumerate(m.LENSES,1):
        rim=g[f'Lens {i} aluminium rim']
        assert np.allclose(rim.bounds.mean(axis=0)[[0,2]],[x/1000,y/1000],atol=1e-9)
        assert np.allclose(rim.extents[[0,2]],[.01507,.01507],atol=1e-9)
        assert np.isclose(-rim.bounds[0,1]-m.D/2000,.00348,atol=1e-9)
        assert support.covers(Point(x,y).buffer(7.535,quad_segs=32))
        # Matching exterior boundary depths at every radial junction, rather than disks on disks.
        prefix=f'Lens {i} '
        pupil=1.84 if i==1 else 1.27;shoulder=3.45 if i==1 else 3.05
        for name1,name2,radius,z in [('dark baffle','optical stack',6.39,7.20),('optical stack','inner optical glass',shoulder,6.68),('inner optical glass','inner lens',pupil,6.96)]:
            for name in (name1,name2):
                r,d=radial(g[prefix+name],x,y)
                assert np.any(np.isclose(r,radius,atol=1e-6)&np.isclose(d,z,atol=1e-6)),(name,radius,z)
    assert len([n for n in g if n.startswith('Antenna separator ')])==6
    assert len([n for n in g if n.startswith('Acoustic grille ')])==10
    assert len([n for n in g if n.startswith('Acoustic cavity ')])==10
    assert g['USB connector inner sleeve'].euler_number==0
    assert g['Rear microphone perforated mesh'].euler_number<0
    assert 'Flash center' not in g and g['Flash diffuser'].is_watertight
    assert len(m.PORTS)==10 and sum(x<0 for x in m.PORTS)==6
    assert np.allclose(np.diff(sorted(x for x in m.PORTS if x<0)),(61.87-50.60)/5)
    assert np.allclose(np.diff(sorted(x for x in m.PORTS if x>0)),(27.16-20.39)/3)
    # Actual cutouts and blind floors in the original frame mesh, not surface decals.
    frame=g['Aluminium enclosure']
    for name,side,y,length,width in m.CONTROLS:
        assert not face_region(frame,0,side*m.W/2,[2,1]).covers(Point(y,0)),name
        assert face_region(frame,0,side*(m.W/2-.28),[2,1]).covers(Point(y,0)),name
    for y,depth in [(m.MUTE_Y,.36),(m.SIM_Y,.32)]:
        assert not face_region(frame,0,m.W/2,[2,1]).covers(Point(y,0))
        assert face_region(frame,0,m.W/2-depth,[2,1]).covers(Point(y,0))
    tray=g['SIM tray'];assert tray.euler_number==0
    assert not face_region(tray,0,m.W/2-.018,[2,1]).covers(Point(m.SIM_EJECT_Y,0))
    assert face_region(tray,0,m.W/2-.018,[2,1]).covers(Point(m.SIM_Y,0))
    bottom=face_region(frame,2,-m.H/2,[0,1])
    assert not bottom.covers(Point(0,0))
    assert face_region(frame,2,-m.H/2+2.1,[0,1]).covers(Point(0,0))
    for i,x in enumerate(m.PORTS,1):
        assert not bottom.covers(Point(x,0))
        assert face_region(frame,2,-m.H/2+.9,[0,1]).covers(Point(x,0))
        grille=g['Acoustic grille '+str(i)]
        assert grille.euler_number<0 and np.isclose(grille.bounds[:,0].mean(),x/1000)
    data=export(scene);assert data[:4]==b'glTF'
    length=struct.unpack('<I',data[12:16])[0];doc=json.loads(data[20:20+length])
    assert len(doc['meshes'])==PARTS and bool(doc.get('textures'))==lit
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes'] and p['material']<len(doc['materials'])
    if lit:
        assert any('TEXCOORD_0' in p['attributes'] for mesh in doc['meshes'] for p in mesh['primitives'])
        assert any('emissiveTexture' in mat for mat in doc['materials'])
    loaded=trimesh.load(io.BytesIO(data),file_type='glb',force='scene')
    assert len(loaded.geometry)==PARTS and sum(len(q.faces) for q in loaded.geometry.values())==TRIANGLES
    assert np.allclose(loaded.extents,scene.extents[[0,2,1]],atol=1e-7)
    for name,q in loaded.geometry.items():
        assert np.isfinite(q.vertices).all(),name
        q=q.copy();q.merge_vertices(merge_tex=True,merge_norm=True);assert q.is_watertight,name
    return data

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);p.add_argument('--resume',action='store_true');p.add_argument('--variants',nargs='+',choices=VARIANTS);p.add_argument('--render',action='store_true');p.add_argument('--render-only',action='store_true');p.add_argument('--rig',choices=('soft','contrast'));a=p.parse_args()
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=True);results=out/'results.json';sid=source_id()
    report=json.loads(results.read_text()) if results.exists() and (a.resume or a.render_only) else {'source_id':sid,'variants':{}}
    assert report['source_id']==sid,'Source revision changed; use a new audit directory.'
    for name in (a.variants or VARIANTS):
        color,state=name.split('-');path=out/(name+'.glb');prior=report['variants'].get(name)
        valid=prior and path.is_file() and sha(path.read_bytes())==prior['sha256']
        if a.render_only:assert valid,('unverified variant',name)
        elif not (a.resume and valid):
            data=check(m.build(color,state),state=='on')
            assert data==export(m.build(color,state)),('nondeterministic',name)
            path.write_bytes(data);report['variants'][name]={'sha256':sha(data),'bytes':len(data)}
            results.write_text(json.dumps(report,indent=2)+'\n');print('PASS',name,len(data),sha(data),flush=True)
        if a.render or a.render_only:
            from audit_preview_plus import render
            for rig in ((a.rig,) if a.rig else ('soft','contrast')):
                views=['rear','rear-3q','front','front-3q']
                if color=='blue' and state=='off':views+=['power-side','volume-side','top','bottom','camera','camera-edge','port','buttons','sim','screen-detail']
                if color=='blue' and state=='on':views+=['screen-detail']
                dest=out/(name+'-'+rig)
                if a.resume and all((dest/(v+'.png')).is_file() for v in views):continue
                render(path,dest,rig,views)
    print('Verified variants:',len(report['variants']),'/',len(VARIANTS),flush=True)

if __name__=='__main__':main()
