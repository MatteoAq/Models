"""Numeric, serialized geometry, CLI and rendering regression."""
import argparse, hashlib, io, itertools, json, math, random, shutil, subprocess, sys
from pathlib import Path
import xml.etree.ElementTree as ET
import cairosvg
from PIL import Image
from model import geometry,svg

SOURCE=[((10,-10,30),(60,-50,-50)),((15,45,20),(70,-50,50)),((50,-15,50),(20,20,30)),((0,50,40),(40,10,50)),((20,0,25),(60,50,15)),((20,60,20),(60,50,40)),((15,-40,-50),(55,-30,30)),((15,30,60),(65,0,20)),((15,45,20),(70,-50,50)),((80,30,50),(20,-40,-10)),((80,30,50),(20,-40,-10)),((60,-15,50),(20,40,30)),((20,-40,10),(35,-30,40)),((70,20,-60),(10,20,45)),((20,50,0),(40,30,55)),((70,20,-60),(40,20,45)),((15,-40,-50),(55,-30,30)),((70,-30,10),(25,50,45)),((10,40,55),(70,55,-25)),((20,15,25),(73,40,60))]
ROOT=Path(__file__).resolve().parent

def check(A,B):
    g=geometry(A,B);L=math.dist(A,B);assert math.isclose(g['length'],L,rel_tol=1e-14)
    assert g['angles']==geometry(B,A)['angles'];assert g['triangles']==geometry(B,A)['triangles']
    s=svg(A,B);assert s==svg(A,B);r=ET.fromstring(s)
    ids={e.get('id'):e for e in r.iter() if e.get('id')};assert len(ids)==sum(bool(e.get('id')) for e in r.iter())
    def ends(id):
        e=ids[id];return tuple(float(e.get(k)) for k in ('x1','y1','x2','y2'))
    def length(id):
        a,b,c,d=ends(id);return math.hypot(c-a,d-b)
    m=max(map(abs,(*A,*B))) or 1
    for name,p in [('A',A),('B',B)]:
        for i,v in enumerate((p[1],-p[2]),1):
            e=ids[name+str(i)];assert abs(float(e.get('cx'))-(230-145*(p[0]/m)))<1e-6;assert abs(float(e.get('cy'))-(289+145*(v/m)))<1e-6
    for i,((base,leg),angle) in enumerate(zip(g['triangles'],g['angles'])):
        assert math.isclose(math.hypot(base,leg),L,rel_tol=1e-14)
        assert math.isclose(math.sin(math.radians(angle)),leg/L,abs_tol=1e-14)
        assert abs(length(f'projection-{i+1}')-145*(base/m))<2e-6
        assert abs(length(f'base-{i}')-128*(base/L))<2e-6
        assert abs(length(f'leg-{i}')-128*(leg/L))<2e-6
        assert abs(length(f'true-{i}')-128)<2e-6
        assert ends(f'base-{i}')[2:]==ends(f'leg-{i}')[:2]
        assert ends(f'base-{i}')[:2]==ends(f'true-{i}')[:2]
        assert ends(f'leg-{i}')[2:]==ends(f'true-{i}')[2:]
    return s

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    signed=[((0,0,0),b) for b in itertools.product((-40,0,40),repeat=3) if any(b)]
    extra=[((1e6,1e6,-1e6),(-1e6,-1e6,1e6)),((1e6,1e6,1e6),(1e6-1e-6,1e6,1e6)),((0,0,0),(1e-200,2e-200,0)),((0,0,0),(0,0,1e-300))]
    cases=SOURCE+signed+extra
    for a,b in cases:check(a,b)
    rng=random.Random(922)
    for _ in range(1000):
        a,b=[tuple(rng.uniform(-1e5,1e5) for _ in range(3)) for _ in range(2)];check(a,b)
    bad=0
    for a,b in [((0,0,0),(0,0,0)),((0,0),(1,2,3)),((0,0,0),(float('nan'),0,0)),((0,0,0),(1e7,0,0))]:
        try:geometry(a,b)
        except ValueError:bad+=1
        else:raise AssertionError((a,b))
    samples=SOURCE[:4]+[signed[i] for i in (0,4,12,13,16,25)]+extra[:2]
    sheet=Image.new('RGB',(960,260*((len(samples)+1)//2)), 'white')
    for i,(a,b) in enumerate(samples):
        s=svg(a,b);(out/f'{i:02}.svg').write_text(s,encoding='utf-8')
        for w in (480,960):
            im=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s.encode(),output_width=w))).convert('RGB');assert im.size==(w,w*520//960)
            if w==480:sheet.paste(im,((i%2)*480,(i//2)*260))
            else:im.save(out/f'{i:02}.png')
    sheet.save(out/'overview.png')
    ink=shutil.which('inkscape')
    if ink:subprocess.run([ink,str(out/'00.svg'),'--export-type=png',f'--export-filename={out/"inkscape.png"}','--export-width=960'],check=True,capture_output=True)
    subprocess.run([sys.executable,str(ROOT/'model.py'),'10','-10','30','60','-50','-50','--out',str(out/'cli.svg')],check=True)
    assert (out/'cli.svg').read_text()==svg(*SOURCE[0])
    report=dict(source_pairs=len(SOURCE),signed_cases=len(signed),extra_cases=len(extra),random_cases=1000,geometry_svg_cases=len(cases)+1000,triangle_checks=2*(len(cases)+1000),invalid_inputs_rejected=bad,cairo_renders=2*len(samples),inkscape_renders=int(bool(ink)),cli_roundtrip=True,model_bytes=(ROOT/'model.py').stat().st_size,model_sha256=hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest())
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));run(p.parse_args().out)
