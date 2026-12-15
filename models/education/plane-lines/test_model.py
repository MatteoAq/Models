"""Check task-4 plane directions and the actual SVG projections."""
import argparse, hashlib, io, json, math, random, shutil, subprocess, sys
from pathlib import Path
import xml.etree.ElementTree as ET
import cairosvg
from PIL import Image
from model import geometry,svg

# Normals of actual digital task-4 planes (source planeFromScheme, normalized).
SOURCE=[(-.16229130188356,.76513939420057,-.62307563006052),(-.42342012529198,.71390178142355,.55772721287203),(.25237095585523,.71346752465797,.65366122104584),(-.40837417154505,.73176917495473,-.5456596105641),(.32688482812319,.73102813700721,.59895256243432),(.44625940388634,-.60284088789628,-.66138899924585),(-.15788739800147,.76102291168728,.62921832255533),(.059389933536526,-.89636124238811,-.43932830427708),(-.028659454692858,-.57826798456223,.81534334711644),(.2964222437887,.60465680255545,-.73927261853168),(.028275097540773,.6642114311191,-.74700983502882),(-.38045262494706,.87168536340727,.30890197052208),(-.48872573341112,.66474927983418,.56502703692982),(.070634876026963,.76913450996177,-.63517148855607),(.14753525364994,-.71331297726288,.68514082158255),(.039267619976389,.74532431508002,-.66554467871954),(-.58858800219523,.39605800009612,.70477104383742),(-.62107701594162,.58515656589547,-.52139728965394),(-.27043603749425,.90023622309201,.34123172809316),(.080981958320426,-.55480496842274,.8280298119271)]
SPECIAL=[(1,0,0),(0,1,0),(0,0,1),(-1,0,0),(0,-1,0),(0,0,-1),(1,1,0),(1,0,1),(0,1,1),(1e-310,0,1e-310),(1e6,-1e6,1e6),(1e-200,1,1e-200)]
ROOT=Path(__file__).resolve().parent

def check(normal):
    g=geometry(normal);n=g['normal'];h,f,s=(g[k] for k in ('h','f','s'))
    def dot(a,b):return sum(x*y for x,y in zip(a,b))
    for d in (h,f,s):assert abs(dot(n,d))<1e-13 and abs(math.hypot(*d)-1)<1e-13
    assert h[2]==0 and f[1]==0 and abs(dot(h,s))<1e-13
    assert abs(abs(s[2])-math.hypot(*n[:2]))<1e-13
    assert abs(math.degrees(math.asin(min(1,abs(s[2]))))-g['alpha'])<2e-6
    data=svg(normal);assert data==svg(normal);r=ET.fromstring(data)
    ids={e.get('id'):e for e in r.iter() if e.get('id')};assert len(ids)==sum(bool(e.get('id')) for e in r.iter())
    for node in r.findall('.//{http://www.w3.org/2000/svg}polygon'):
        for pair in node.get('points').split():
            x,y=map(float,pair.split(','));assert 24<=x<=1036 and 115<=y<=535
    for panel,key in ((0,'h'),(0,'s'),(1,'f')):
        d=g[key]
        for i in (1,2):
            node=ids[f'{panel}-{key}{i}'];a,b,c,e=(float(node.get(k)) for k in ('x1','y1','x2','y2'))
            assert abs((a+c)/2-(265+530*panel))<1e-6
            assert abs((b+e)/2-(309+54*(2.05 if i==1 else -2.05)))<1e-6
            assert abs(c-a+2*54*1.08*d[0])<2e-6
            assert abs(e-b-2*54*1.08*(d[1] if i==1 else -d[2]))<2e-6
            for j,(u,v) in enumerate(((a,b),(c,e))):
                point=ids[f'{panel}-{key}{i}-{j}'];assert abs(float(point.get('cx'))-u)<1e-6 and abs(float(point.get('cy'))-v)<1e-6
    return data

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    for n in SOURCE+SPECIAL:check(n)
    rng=random.Random(234)
    for _ in range(600):check(tuple(rng.uniform(-1e6,1e6) for _ in range(3)))
    bad=0
    for n in ((0,0,0),(1,2),(float('nan'),0,0),(0,1e7,0)):
        try:geometry(n)
        except ValueError:bad+=1
        else:raise AssertionError(n)
    samples=SOURCE[:5]+SPECIAL[:9];sheet=Image.new('RGB',(1060,310*((len(samples)+1)//2)), 'white')
    for j,n in enumerate(samples):
        data=svg(n);(out/f'{j:02}.svg').write_text(data,encoding='utf-8')
        for w in (530,1060):
            im=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=data.encode(),output_width=w))).convert('RGB');assert im.size==(w,w*620//1060)
            if w==530:sheet.paste(im,((j%2)*530,(j//2)*310))
            else:im.save(out/f'{j:02}.png')
    sheet.save(out/'overview.png');ink=shutil.which('inkscape')
    if ink:subprocess.run([ink,str(out/'00.svg'),'--export-type=png',f'--export-filename={out/"inkscape.png"}','--export-width=1060'],check=True,capture_output=True)
    subprocess.run([sys.executable,str(ROOT/'model.py'),'1','2','3','--out',str(out/'cli.svg')],check=True);assert (out/'cli.svg').read_text()==svg((1,2,3))
    total=len(SOURCE)+len(SPECIAL)+600
    report=dict(source_normals=len(SOURCE),special_cases=len(SPECIAL),random_cases=600,geometry_svg_cases=total,serialized_line_checks=6*total,invalid_inputs_rejected=bad,cairo_renders=2*len(samples),inkscape_renders=int(bool(ink)),cli_roundtrip=True,model_bytes=(ROOT/'model.py').stat().st_size,model_sha256=hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest())
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));run(p.parse_args().out)
