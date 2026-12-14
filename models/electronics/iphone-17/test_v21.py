"""R008A geometry, export and restartable render audit. No artistic auto-acceptance."""
import argparse, hashlib, inspect, io, json, struct
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
import model_v21 as m
ROOT=Path(__file__).resolve().parent
PARTS,TRIANGLES=66,56872
VARIANTS=[f'{color}-{state}' for color in m.FINISH for state in ('off','on')]

def sha(data):return hashlib.sha256(data).hexdigest()
def source_id():
    src=b''.join(p.read_bytes() for p in (ROOT/'model_v21.py',ROOT/'model.py',ROOT/'test_v21.py',ROOT.parent/'iphone-15'/'model.py',ROOT.parent/'iphone-16'/'model.py',ROOT.parent/'iphone-13'/'model.py',ROOT/'audit_preview_17.py',ROOT.parent/'iphone-15'/'audit_preview.py'))
    return sha(src+''.join(inspect.getsource(getattr(m.legacy.family.helper,n)) for n in ('extrude','apertured_glass','edge_band','acoustic_grille')).encode())
def export(scene):return m.glb_scene(scene).export(file_type='glb',include_normals=True)

def face_region(mesh,axis,coord,plane):
    t=mesh.triangles*1000
    t=t[np.isclose(t[:,:,axis],coord,atol=1e-6,rtol=0).all(axis=1)]
    polys=[Polygon(q[:,plane]) for q in t]
    return unary_union([p for p in polys if p.area>1e-10])

def radial(mesh,x,y):
    v=mesh.vertices*1000
    return np.hypot(v[:,0]-x,v[:,2]-y),-v[:,1]

def check(scene,lit):
    m.validate(scene);g=scene.geometry
    assert len(g)==PARTS and sum(len(q.faces) for q in g.values())==TRIANGLES
    assert 'Action' in g and 'SIM tray' in g and not any('Mute' in n or 'mmWave' in n for n in g)
    assert np.allclose(g['OLED active area'].extents[[0,2]],[m.DW/1000,m.DH/1000])
    a,b,c=(face_region(g[n],1,m.Z,[0,2]) for n in ('Front black glass','OLED active area','Dynamic Island sensor mask'))
    assert all(not x.is_empty for x in (a,b,c))
    assert max(a.intersection(b).area,a.intersection(c).area,b.intersection(c).area)<1e-7
    island=m.rounded(20.74,6.07,3.025,0,m.ISLAND);selfie=Point(7.1,m.ISLAND).buffer(1.05,quad_segs=24)
    assert b.symmetric_difference(m.rounded(m.DW,m.DH,m.DR).difference(island)).area<1e-6
    assert c.symmetric_difference(island.difference(selfie)).area<1e-6
    assert not c.covers(Point(7.1,m.ISLAND)) and not a.covers(Point(0,m.RECEIVER))
    assert g['Front camera optical glass'].euler_number==0 and g['Receiver perforated grille'].euler_number<0
    footprint=m.rounded(*m.FOOTPRINT,*m.CENTER)
    flash=Point(*m.FLASH).buffer(3.14,quad_segs=m.radial_segments(3.14)//4)
    rear=face_region(g['Rear matte glass'],1,-m.Z,[0,2])
    assert not rear.is_empty and rear.intersection(footprint).area<1e-7
    assert rear.intersection(flash).area<1e-7 and not footprint.intersects(flash)
    glass=m.rounded(m.GW-.05,m.GH-.05,m.GR-.025)
    assert glass.contains(footprint) and glass.contains(flash)
    assert rear.symmetric_difference(glass.difference(footprint.union(flash))).area<1e-6
    plate=g['Vertical camera glass plateau'];assert np.isclose(-plate.bounds[0,1]-m.D/2000,.00178,atol=1e-9)
    top=face_region(plate,1,-m.PLATEAU,[0,2]);assert not top.is_empty
    assert not top.covers(Point(*m.MIC))
    assert face_region(plate,1,-m.PLATEAU+.20,[0,2]).covers(Point(*m.MIC))
    assert np.allclose(g['Flash bezel'].extents[[0,2]],[.00628,.00628],atol=1e-9)
    assert np.allclose(g['Flash bezel'].bounds.mean(axis=0)[[0,2]],np.array(m.FLASH)/1000,atol=1e-9)
    assert g['Flash bezel'].euler_number==0
    for i,((x,y),pupil,shoulder) in enumerate(zip(m.LENSES,m.PUPILS,m.SHOULDERS),1):
        rim=g[f'Lens {i} aluminium rim'];assert np.allclose(rim.bounds.mean(axis=0)[[0,2]],[x/1000,y/1000],atol=1e-9)
        assert np.allclose(rim.extents[[0,2]],[.016,.016],atol=1e-9)
        assert np.isclose(-rim.bounds[0,1]-m.D/2000,.00345,atol=1e-9)
        assert top.covers(Point(x,y).buffer(8.0,quad_segs=32))
        prefix=f'Lens {i} ';zbase=m.PLATEAU+.40
        for n1,n2,radius,z in [('aluminium rim','black surround',7.13,m.PLATEAU+1.45),('black surround','optical well',6.98,zbase+1.00),('optical well','coated objective',shoulder,zbase+.24),('coated objective','inner lens',pupil,zbase+.62)]:
            for name in (n1,n2):
                r,d=radial(g[prefix+name],x,y)
                assert np.any(np.isclose(r,radius,atol=1e-6)&np.isclose(d,z,atol=1e-6)),(name,radius,z)
    assert len([n for n in g if n.startswith('Antenna separator ')])==6
    assert len([n for n in g if n.startswith('Acoustic grille ')])==8
    assert len([n for n in g if n.startswith('Acoustic cavity ')])==8
    assert g['USB connector inner sleeve'].euler_number==0
    assert not any(n.startswith('Flash Fresnel lip') for n in g) and g['Flash diffuser'].is_watertight
    assert len(m.PORTS)==8 and sum(x<0 for x in m.PORTS)==5
    assert np.allclose(np.diff(sorted(x for x in m.PORTS if x<0)),(56.25-47.23)/4)
    assert np.allclose(np.diff(sorted(x for x in m.PORTS if x>0)),(24.22-19.71)/2)
    frame=g['Aluminium enclosure']
    for name,side,y,length,width in m.CONTROLS:
        assert not face_region(frame,0,side*m.W/2,[2,1]).covers(Point(y,0)),name
        assert face_region(frame,0,side*(m.W/2-.28),[2,1]).covers(Point(y,0)),name
    assert not face_region(frame,0,m.W/2,[2,1]).covers(Point(m.SIM_Y,0))
    assert face_region(frame,0,m.W/2-.32,[2,1]).covers(Point(m.SIM_Y,0))
    outer_control=face_region(frame,0,-m.W/2,[2,1])
    inner_control=face_region(frame,0,-m.W/2+m.CONTROL_DEPTH,[2,1])
    # Actual floor and chamfer dimensions, not a painted button on the frame.
    expected=m.rounded(m.CONTROL_L,m.CONTROL_W,m.CONTROL_W/2-.005,m.CONTROL_Y,0)
    assert not outer_control.covers(Point(m.CONTROL_Y,0))
    assert inner_control.symmetric_difference(expected).area<1e-6
    for pad,depth in ((m.CONTROL_CHAMFER,0),(.54,.008),(.08,.156),(0,m.CONTROL_DEPTH)):
        v=frame.vertices*1000; q=v[np.isclose(v[:,0],-m.W/2+depth,atol=1e-6,rtol=0)]
        assert len(q)>=84
        # All 84 vertices of each prescribed chamfer profile occur in mesh.
        for u,w in m.control_loop(pad):
            assert np.any(np.isclose(q[:,2],-u,atol=1e-6,rtol=0)&np.isclose(q[:,1],-w,atol=1e-6,rtol=0))
    for n in ('Camera Control gasket','Camera Control sapphire'):
        assert g[n].bounds[0,0]>=-m.W/2000-1e-9
        assert g[n].bounds[1,0]<=(-m.W/2+m.CONTROL_DEPTH)/1000+1e-9
    assert 'Camera Control polished chamfer' not in g
    # The camera control is not a protruding switch, and its exterior stays below flush.
    assert np.isclose(g['Camera Control sapphire'].bounds[0,0],(-m.W/2+.004)/1000,atol=1e-9)
    tray=g['SIM tray'];assert tray.euler_number==0
    assert not face_region(tray,0,m.W/2-.018,[2,1]).covers(Point(m.SIM_EJECT_Y,0))
    assert face_region(tray,0,m.W/2-.018,[2,1]).covers(Point(m.SIM_Y,0))
    bottom=face_region(frame,2,-m.H/2,[0,1]);assert not bottom.covers(Point(0,0))
    assert face_region(frame,2,-m.H/2+2.1,[0,1]).covers(Point(0,0))
    for i,x in enumerate(m.PORTS,1):
        assert not bottom.covers(Point(x,0))
        assert face_region(frame,2,-m.H/2+.9,[0,1]).covers(Point(x,0))
        grille=g['Acoustic grille '+str(i)];assert grille.euler_number<0 and np.isclose(grille.bounds[:,0].mean(),x/1000)
    data=export(scene);assert data[:4]==b'glTF';length=struct.unpack('<I',data[12:16])[0];doc=json.loads(data[20:20+length])
    assert len(doc['meshes'])==PARTS
    textured=0;paired=0;emissive=0
    for mesh in doc['meshes']:
        for p in mesh['primitives']:
            assert 'NORMAL' in p['attributes'] and 'POSITION' in p['attributes']
            mat=doc['materials'][p['material']];pbr=mat.get('pbrMetallicRoughness',{})
            if 'baseColorTexture' in pbr:
                assert 'TEXCOORD_0' in p['attributes'];textured+=1
            if 'metallicRoughnessTexture' in pbr:
                assert 'TEXCOORD_0' in p['attributes'] and 'baseColorTexture' in pbr;paired+=1
            if 'emissiveTexture' in mat:emissive+=1
    assert textured==2+int(lit) and paired==1 and emissive==int(lit),(textured,paired,emissive)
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
        color,state=name.rsplit('-',1);path=out/(name+'.glb');prior=report['variants'].get(name)
        valid=prior and path.is_file() and sha(path.read_bytes())==prior['sha256']
        if a.render_only:assert valid,('unverified variant',name)
        elif not (a.resume and valid):
            data=check(m.build(color,state),state=='on');assert data==export(m.build(color,state)),('nondeterministic',name)
            path.write_bytes(data);report['variants'][name]={'sha256':sha(data),'bytes':len(data)}
            results.write_text(json.dumps(report,indent=2)+'\n');print('PASS',name,len(data),sha(data),flush=True)
        if a.render or a.render_only:
            from audit_preview_17 import render
            for rig in ((a.rig,) if a.rig else ('soft','contrast')):
                views=['rear','rear-3q','front','front-3q']
                if color=='sage' and state=='off':views+=['power-side','volume-side','top','bottom','camera','camera-edge','port','buttons','sim','camera-control','screen-detail']
                if color=='sage' and state=='on':views+=['screen-detail']
                dest=out/(name+'-'+rig)
                render(path,dest,rig,views,resume=a.resume)
    print('Verified variants:',len(report['variants']),'/',len(VARIANTS),flush=True)

if __name__=='__main__':main()
