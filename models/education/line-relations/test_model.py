"""Numerical, serialized SVG and visual QA for R023 line relations."""
import argparse, hashlib, io, json, math, random, shutil, subprocess, sys
from pathlib import Path
import xml.etree.ElementTree as ET
import cairosvg
from PIL import Image
from model import geometry,svg

SOURCE=[((50,60,0),(10,0,70),(60,50,40)),((30,60,30),(0,50,0),(40,-60,0)),((0,10,50),(30,25,30),(50,25,60)),((60,-50,30),(40,-10,50),(10,50,40)),((50,50,0),(5,15,30),(60,0,20)),((10,40,0),(45,-30,50),(55,30,60)),((15,-40,-50),(55,-30,30),(20,-25,-35)),((0,50,30),(40,-40,0),(60,30,-40)),((0,60,30),(40,50,0),(20,-60,10)),((40,25,30),(5,45,-10),(30,-50,20)),((70,30,45),(35,-40,20),(0,-20,-40)),((70,50,0),(40,60,-20),(20,-25,60)),((5,30,0),(45,-30,40),(25,20,15)),((40,30,-15),(25,30,-60),(0,65,40)),((40,50,30),(20,50,0),(60,-30,25)),((40,30,-15),(25,30,-60),(0,65,40)),((10,20,-45),(45,20,0),(20,-25,-10)),((50,40,0),(10,-20,-35),(30,-50,20)),((30,30,60),(70,-25,-60),(40,50,50)),((25,40,0),(40,60,-20),(10,-25,60))]
SPECIAL=[((0,0,0),(0,40,60),(20,20,-10)),((0,0,0),(0,0,60),(20,30,20)),((0,0,0),(0,50,0),(20,30,20)),((0,0,0),(50,0,0),(20,30,20)),((0,0,0),(40,40,40),(20,20,20)),((0,0,0),(40,40,40),(0,0,0)),((0,0,0),(40,40,40),(40,40,40)),((0,0,0),(0,0,40),(0,0,20)),((0,0,0),(0,40,0),(0,20,0)),((0,0,0),(0,40,40),(0,20,0)),((1000000,1000000,1000000),(999999.99999,1000000,1000000),(999999.9,1000000,999999.9)),((0,0,0),(1e-100,1e-100,0),(0,0,1e-100))]
ROOT=Path(__file__).resolve().parent

def check(A,B,C,t):
    g=geometry(A,B,C,t);s=svg(A,B,C,t);assert s==svg(A,B,C,t)
    def sub(a,b):return tuple(x-y for x,y in zip(a,b))
    v=sub(B,A);k=g['K'];d=g['D'];e=g['E']
    def close(a,b,tol=1e-7):return all(abs(x-y)<=tol*max(1,abs(x),abs(y)) for x,y in zip(a,b))
    assert close(k,tuple(a+g['t']*u for a,u in zip(A,v)))
    assert close(d,tuple(c+u/2 for c,u in zip(C,v)))
    assert close(g['direction_parallel'],v);assert close(g['direction_secant'],sub(e,C))
    if g['coincident']:assert k==tuple(C) and e!=k
    else:assert e==k
    def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
    u=g['direction_secant'];assert any(cross(tuple(x/max(map(abs,v)) for x in v),tuple(x/max(map(abs,u)) for x in u)))
    r=ET.fromstring(s);ids={e.get('id'):e for e in r.iter() if e.get('id')};assert len(ids)==sum(bool(e.get('id')) for e in r.iter())
    def tail(P,Q,f):return tuple(x+f*(y-x) for x,y in zip(P,Q))
    triples=[g[k] for k in ('A','B','C','K','D','E')]
    for q in (g['D'],g['E']):triples.extend([tail(g['C'],q,-.18),tail(g['C'],q,1.18)])
    m=max(map(abs,(v for p in triples for v in p))) or 1
    count=0
    for p in (0,1):
        key='D' if p else ('E' if g['coincident'] else 'K')
        for profile in (0,1):
            prefix=f'{p}-{profile}-';ox=290+580*p;oy=640 if profile else 313;sc=90 if profile else 172
            def proj(point,i):
                x,y,z=point;u,v=((-x,y),(-x,-z),(y,-z))[i];return ox+sc*u/m,oy+sc*v/m
            def check_line(name,start,end):
                node=ids[prefix+name];got=[float(node.get(k)) for k in ('x1','y1','x2','y2')];assert all(abs(a-b)<1.1e-6 for a,b in zip(got,(*start,*end)))
            for i in ([2] if profile else [0,1]):
                check_line('AB-'+str(i),proj(A,i),proj(B,i));check_line('result-'+str(i),proj(C,i),proj(g[key],i));count+=2
                for name in ('A','B','C',key):
                    node=ids[prefix+name+str(i)];assert all(abs(float(node.get(k))-v)<1.1e-6 for k,v in zip(('cx','cy'),proj(g[name],i)))
    return s,count

def run(out):
    out.mkdir(parents=True,exist_ok=True);count=0
    for a,b,c in SOURCE+SPECIAL:
        for t in (0,.25,.5,.75,1):_,n=check(a,b,c,t);count+=n
    rng=random.Random(923)
    for _ in range(600):
        a,b,c=[tuple(rng.uniform(-1e5,1e5) for _ in range(3)) for _ in range(3)];_,n=check(a,b,c,rng.random());count+=n
    bad=0
    for a,b,c,t in [((0,0,0),(0,0,0),(1,0,0),.5),((0,0,0),(1,0,0),(2,0,0),.5),((0,0,0),(1,0,0),(-1,0,0),.5),((0,0,0),(1,0,0),(0,1,0),-1),((0,0,0),(1,0,0),(0,1,0),float('nan')),((0,0,0),(1,0,0),(0,1e7,0),.5)]:
        try:geometry(a,b,c,t)
        except ValueError:bad+=1
        else:raise AssertionError((a,b,c,t))
    samples=SOURCE[:4]+SPECIAL[:10];sheet=Image.new('RGB',(1160,420*((len(samples)+1)//2)), 'white')
    for i,(a,b,c) in enumerate(samples):
        s=svg(a,b,c);(out/f'{i:02}.svg').write_text(s,encoding='utf-8')
        for w in (580,1160):
            im=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s.encode(),output_width=w))).convert('RGB');assert im.size==(w,w*840//1160)
            if w==580:sheet.paste(im,((i%2)*580,(i//2)*420))
            else:im.save(out/f'{i:02}.png')
    sheet.save(out/'overview.png');ink=shutil.which('inkscape')
    if ink:subprocess.run([ink,str(out/'00.svg'),'--export-type=png',f'--export-filename={out/"inkscape.png"}','--export-width=1160'],check=True,capture_output=True)
    subprocess.run([sys.executable,str(ROOT/'model.py'),'50','60','0','10','0','70','60','50','40','--out',str(out/'cli.svg')],check=True)
    assert (out/'cli.svg').read_text()==svg(*SOURCE[0])
    report=dict(source_cases=len(SOURCE),special_cases=len(SPECIAL),t_values=5,random_cases=600,geometry_svg_cases=5*(len(SOURCE)+len(SPECIAL))+600,serialized_line_checks=count,invalid_inputs_rejected=bad,cairo_renders=2*len(samples),inkscape_renders=int(bool(ink)),cli_roundtrip=True,model_bytes=(ROOT/'model.py').stat().st_size,model_sha256=hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest())
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));run(p.parse_args().out)
