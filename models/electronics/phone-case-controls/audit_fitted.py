"""Verify historical, dense and optimized assemblies against their standalone phones."""
import argparse,hashlib,io,json,struct
from pathlib import Path
import numpy as np
import trimesh
from PIL import Image
import model as old
import model_v2 as v


def parse(raw):
    n=struct.unpack_from('<I',raw,12)[0]
    return json.loads(raw[20:20+n]),raw[28+n:]


def sha(raw):return hashlib.sha256(raw).hexdigest()


def inspect(raw):
    d,b=parse(raw)
    def view(i):
        a=d['bufferViews'][i];return b[a.get('byteOffset',0):a.get('byteOffset',0)+a['byteLength']]
    def acc(i):
        a=d['accessors'][i];n={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        dtype={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        z=np.frombuffer(view(a['bufferView']),dtype=dtype,count=a['count']*n,offset=a.get('byteOffset',0)).reshape(-1,n)
        assert np.isfinite(z).all();return z
    def material(i):
        def resolve(x):
            if isinstance(x,list):return [resolve(y) for y in x]
            if isinstance(x,dict):
                out={k:resolve(y) for k,y in x.items()}
                if 'index' in x:
                    t=d['textures'][x['index']];im=d['images'][t['source']];out['index']={'image_sha256':sha(view(im['bufferView'])),'sampler':d['samplers'][t['sampler']] if 'sampler' in t else None}
                return out
            return x
        return resolve(d['materials'][i])
    parts={};vertices=triangles=0
    for m in d['meshes']:
        assert len(m['primitives'])==1
        p=m['primitives'][0];a={k:acc(i) for k,i in p['attributes'].items()};a['indices']=acc(p['indices'])
        assert np.max(np.abs(np.linalg.norm(a['NORMAL'],axis=1)-1))<1e-4
        assert a['indices'].min()>=0 and a['indices'].max()<len(a['POSITION'])
        if 'TEXCOORD_0' in a:assert (a['TEXCOORD_0']>=-1e-5).all() and (a['TEXCOORD_0']<=1.00001).all()
        vertices+=len(a['POSITION']);triangles+=len(a['indices'])//3
        parts[m['name']]={'attributes':{k:sha(z.tobytes()) for k,z in a.items()},'material':material(p['material']),'triangles':len(a['indices'])//3,'vertices':len(a['POSITION'])}
    sc=trimesh.load_scene(io.BytesIO(raw),file_type='glb',process=False)
    assert len(sc.geometry)==len(parts)
    if 'Case shell' in parts:
        c=sc.geometry['Case shell'].copy();c.merge_vertices(merge_tex=True,merge_norm=True);assert c.is_watertight and c.is_winding_consistent and c.body_count==1 and c.euler_number==-8 and c.volume>0
    decoded=0
    for im in d.get('images',[]):
        with Image.open(io.BytesIO(view(im['bufferView']))) as image:decoded+=image.width*image.height*4
    stats={'sha256':sha(raw),'bytes':len(raw),'triangles':triangles,'exported_vertices':vertices,'parts':len(parts),'materials':len(d['materials']),'textures':len(d.get('textures',[])),'decoded_texture_rgba8_bytes':decoded}
    return parts,stats,sc.extents


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--profile',choices=v.PRESETS,required=True);p.add_argument('--finish',choices=v.MATERIALS,nargs='+',required=True);p.add_argument('--exports',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument("--historical-audit",type=Path);a=p.parse_args()
    prior=json.loads(a.historical_audit.read_text()) if a.historical_audit else {};r=json.loads(a.out.read_text()) if a.out.exists() else {};profile=v.PRESETS[a.profile];source=v.case.phone_source(profile)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    for screen in ('off','on'):
        control=source.glb_scene(source.build('blue',screen)).export(file_type='glb',include_normals=True);parts,stats,_=inspect(control);r['control_'+screen]=stats
        for f in a.finish:
            k=f'{a.profile}_{f}_fitted-{screen}';result={};mats=[]
            if k in r:
                assert all(sha((a.exports/label/(k+'.glb')).read_bytes())==st['sha256'] for label,st in r[k].items());continue
            for label,mod,dense in [('historical',old,False),('dense',v,True),('optimized',v,False)]:
                kw={'dense':dense} if mod is v else {};path=a.exports/label/(k+'.glb')
                if mod is old and k in prior:
                    raw=path.read_bytes();assert sha(raw)==prior[k]['historical']['sha256'] and len(raw)==prior[k]['historical']['bytes']
                else:
                    raw=mod.export(mod.PRESETS[a.profile],f,phone=True,screen=screen,**kw);assert raw==mod.export(mod.PRESETS[a.profile],f,phone=True,screen=screen,**kw)
                    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
                got,st,extents=inspect(raw);case=got.pop('Case shell');mats.append(case['material']);st['case_triangles']=case['triangles'];st['case_vertices']=case['vertices'];st['phone_parts']=len(got)
                assert np.allclose(extents,mod.shell(mod.PRESETS[a.profile],**kw).extents/1000,atol=1e-7)
                if mod is v:assert {n.removeprefix('Phone / '):x for n,x in got.items()}==parts, (label,k,'phone mesh/material mismatch')
                result[label]=st
            assert mats[0]==mats[1]==mats[2];r[k]=result;a.out.write_text(json.dumps(r,indent=2)+'\n');print(k,[(n,s['bytes'],s['sha256']) for n,s in result.items()],flush=True)
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2)+'\n')

if __name__=='__main__':main()
