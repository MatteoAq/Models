"""R012 acceptance: real openings, blind reliefs, fit, GLB and determinism."""
import argparse,hashlib,io,importlib.util
from pathlib import Path
import numpy as np
import trimesh
from shapely.geometry import Point,Polygon
import model
# Load existing R011 test helpers, not its topology assertions.
spec=importlib.util.spec_from_file_location('r011_tests',Path(__file__).parent.parent/'phone-case/test_model.py')
prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)

def topology(m):
    assert np.isfinite(m.vertices).all() and (m.area_faces>1e-12).all()
    assert m.is_watertight and m.is_winding_consistent and m.volume>0 and m.body_count==1
    assert m.euler_number==-8 # five through holes (camera, mute, USB, two acoustic)

def geometry(n,**kw):
    p=model.PRESETS[n];m=model.shell(p,**kw);topology(m)
    w=kw.get('wall',1.5);c=kw.get('clearance',.65);b=kw.get('back',1.45);lip=kw.get('lip',1.05);o=w+c
    assert np.allclose(m.extents[:2],[p.width+2*(o+.55),p.height+2*o],atol=1e-8)
    assert np.isclose(m.bounds[0,2],-p.depth/2-lip)
    section=prior.section(m,0.)
    def at(d,s):
        if d.side=='bottom':return Point(d.center,-p.height/2-s)
        return Point((p.width/2+s)*(1 if d.side=='right' else -1),d.center)
    for d in model.DETAILS[n]:
        assert not section.covers(at(d,c+.08)),d.name # hole or inner relief
        assert section.covers(at(d,o+.3))==(d.kind=='button'),d.name
        assert section.covers(at(d,(c+o)/2))==(d.kind=='button'),d.name
    q=prior.section(m,p.depth/2+.24+b*.5);assert q.covers(Point(0,0)) and not q.covers(Point(p.camera_x,p.camera_y))
    # The complete connector and acoustic outlines fit into the narrowest throat.
    port=next(d for d in model.DETAILS[n] if d.name=='USB-C');walls=model.builder(p,kw)
    assert Polygon(walls.ring(port,0)).covers(Polygon(model.case.base.outline(8.61,2.7,1.2,16)))
    xs=(-16.2,-13.7,-11.2,11.7,14.2,16.7,19.2,21.7) if n=='iphone-15' else tuple(-(10.95+2.5*i) for i in range(6))+tuple(10.95+2.5*i for i in range(4))
    apertures=[Polygon(walls.ring(d,0)) for d in model.DETAILS[n] if d.name in ('speaker','microphone')]
    for x in xs:assert any(a.covers(Point(x,0).buffer(.675,quad_segs=12)) for a in apertures),x
    # Covers align over actual button mesh bounds; mute aperture contains switch pocket.
    s=model.build(p,phone=True,screen='on',**kw)
    for d in model.DETAILS[n]:
        if d.kind=='button' or d.name=='mute':
            target={'power':'Power','volume up':'Volume up','volume down':'Volume down','mute':'Mute switch pocket'}[d.name]
            v=s.geometry['Phone / '+target].vertices[:,[0,2,1]]*[1000,1000,-1000]
            shape=Polygon(walls.ring(d,0));assert shape.buffer(1e-7).covers(__import__('shapely').MultiPoint(v[:,1:]).convex_hull),d.name
    return m,prior.fit(s)

def verify(p,f,phone,screen):
    raw=model.export(p,f,phone=phone,screen=screen);assert raw==model.export(p,f,phone=phone,screen=screen)
    doc=prior.glb_doc(raw);mat=next(x for x in doc['materials'] if x['name']=='Case_'+f)
    assert mat.get('alphaMode','OPAQUE')=='OPAQUE' and mat['pbrMetallicRoughness']['baseColorFactor'][3]==1
    _,rough,tr,ior,tint=model.MATERIALS[f];assert np.isclose(mat['pbrMetallicRoughness']['roughnessFactor'],rough)
    if tr:
        e=mat['extensions'];assert e['KHR_materials_transmission']['transmissionFactor']==tr and e['KHR_materials_ior']['ior']==ior
        assert np.isclose(e['KHR_materials_volume']['thicknessFactor'],.00145) and e['KHR_materials_volume']['attenuationColor']==list(tint)
    else:assert 'extensions' not in mat
    assert all('NORMAL' in x['attributes'] for m in doc['meshes'] for x in m['primitives'])
    restored=trimesh.load_scene(io.BytesIO(raw),file_type='glb',process=False);m=restored.geometry['Case shell'].copy();m.merge_vertices(merge_tex=True,merge_norm=True);topology(m)
    s=model.build(p,f,phone=phone,screen=screen);assert len(restored.geometry)==len(s.geometry) and sum(len(m.faces) for m in restored.geometry.values())==sum(len(m.faces) for m in s.geometry.values());assert np.allclose(restored.extents,s.extents[[0,2,1]],atol=1e-7)
    return raw

def main():
    a=argparse.ArgumentParser();a.add_argument('--exports',type=Path,required=True);a.add_argument('--profile',choices=model.PRESETS);a.add_argument('--finish',nargs='+',choices=model.MATERIALS);a.add_argument('--fit-index',type=int,choices=range(4));a.add_argument('--skip-fit',action='store_true');p=a.parse_args();p.exports.mkdir(parents=True,exist_ok=True)
    for n,prof in model.PRESETS.items():
        if p.profile and n!=p.profile:continue
        if not p.skip_fit:
            for i,kw in enumerate([{},dict(wall=1.8,back=1.65),dict(clearance=.85,lip=1.25),dict(wall=1.7,back=1.2)]):
                if p.fit_index is not None and i!=p.fit_index:continue
                m,count=geometry(n,**kw);print(n,'fit',i,'parts',count,'triangles',len(m.faces),flush=True)
        if p.fit_index is not None:continue
        for f in p.finish or model.MATERIALS:
            for kind,phone,screen in [('empty',False,'off'),('fitted-off',True,'off'),('fitted-on',True,'on')]:
                raw=verify(prof,f,phone,screen);key=f'{n}_{f}_{kind}';(p.exports/(key+'.glb')).write_bytes(raw);print(key,len(raw),hashlib.sha256(raw).hexdigest(),flush=True)
    print('PASS',flush=True)
if __name__=='__main__':main()
