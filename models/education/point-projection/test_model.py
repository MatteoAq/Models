"""Numeric and rendered QA for the standalone point-projection asset."""
import argparse, hashlib, io, itertools, json, random, re, shutil, subprocess, sys
from pathlib import Path
import xml.etree.ElementTree as ET
import cairosvg
from PIL import Image,ImageDraw
from model import geometry,svg

ROOT=Path(__file__).resolve().parent
# Independent signed/zero cases; numeric coordinates from source used only in QA.
SOURCE=[(50,60,0),(10,0,70),(60,50,40),(60,50,-20),(50,-40,-30),(30,60,30),(40,50,0),(20,0,-60),(45,-30,-20),(30,50,-15),(25,-10,40),(30,50,25),(40,30,-60),(50,0,50),(60,20,15),(60,-50,-30),(40,-10,50),(30,50,40),(40,-50,0),(45,0,15),(50,50,0),(45,15,-30),(60,50,20),(70,-40,-30),(30,0,20),(40,40,0),(45,-30,50),(55,30,-60),(40,20,50),(30,0,20),(10,20,-45),(25,20,0),(20,-25,-33),(55,-30,30),(25,20,10),(30,-50,-30),(40,-40,0),(40,-30,-45),(25,0,50),(50,35,-20),(45,50,75),(80,70,5),(10,70,5),(45,5,5),(40,25,30),(20,45,-10),(30,-50,20),(50,-20,50),(60,10,0),(70,30,-45),(35,-40,20),(40,-20,-40),(30,20,0),(50,0,45),(25,40,0),(40,60,-20),(20,-25,60),(0,40,35),(40,0,10),(35,30,0),(30,40,20),(50,-30,-60),(60,0,45),(0,45,35),(40,30,-15),(25,-30,60),(30,65,40),(50,0,0),(30,50,0),(20,50,0),(40,50,55),(20,0,60),(60,-30,25),(40,50,-30),(40,30,-13),(25,-37,60),(30,65,40),(50,0,0),(30,50,0),(10,20,45),(25,20,0),(20,-25,-35),(45,0,55),(40,30,-15),(50,40,0),(45,-20,-35),(30,-50,20),(70,-30,10),(25,55,-45),(30,60,30),(70,-25,-60),(40,-50,75),(40,0,50),(30,10,0),(25,40,0),(40,60,-20),(20,-25,60),(57,40,0),(40,0,10)]

def check(p):
    g=geometry(*p);x,y,z=p
    assert g['point']==p
    assert g['planes']==((x,y,0),(x,0,z),(0,y,z))
    a,b,c=g['epure'];assert a==(-x,y) and b==(-x,-z) and c==(y,-z)
    assert a[0]==b[0] and b[1]==c[1] and a[1]==c[0]
    assert (-a[0],a[1],-b[1])==p
    s=svg(*p);assert svg(*p)==s
    root=ET.fromstring(s);ns={'s':'http://www.w3.org/2000/svg'}
    circles=root.findall('.//s:circle',ns);assert len(circles)==7
    # Verify actual emitted circle geometry, not only helper output.
    m=max(1.,*map(abs,p));k=112/m;a=90/m
    expected=[(230+u*k,260+v*k) for u,v in g['epure']]+[(690+a*.78*(v-u),260+a*(.44*(u+v)-w)) for u,v,w in (*g['planes'],g['point'])]
    for node,(u,v) in zip(circles,expected):
        assert abs(float(node.get('cx'))-u)<1e-5 and abs(float(node.get('cy'))-v)<1e-5
    paths=[]
    for node in root.findall('.//s:path',ns):
        coords=re.fullmatch(r'M([-0-9.]+) ([-0-9.]+)L([-0-9.]+) ([-0-9.]+)',node.get('d',''))
        if coords:paths.append(tuple(map(float,coords.groups())))
    for start,end in ((0,1),(1,2),(6,3),(6,4),(6,5)):
        u,v=expected[start],expected[end]
        if max(abs(u[i]-v[i]) for i in range(2))>2e-5:
            assert any(all(abs(a-b)<1e-5 for a,b in zip(path,(*u,*v))) for path in paths),(p,start,end)
    text=' '.join(t.text or '' for t in root.findall('.//s:text',ns))
    assert all('A'+i in text for i in '₁₂₃')
    return s

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    signs=list(itertools.product((-40,0,40),repeat=3))
    extra=[(40,40,-40),(1e6,-1e6,1e6),(-1e6,1e6,-1e6),(1e-8,0,0),(0.5,-0.75,0.25),(1e-5,1e-5,1e-5)]
    for p in SOURCE+signs+extra:check(p)
    bad=0
    for p in ((float('nan'),0,0),(0,float('inf'),0),(0,0,1e6+1)):
        try:geometry(*p)
        except ValueError:bad+=1
        else:raise AssertionError(p)
    for name in ('','AB','<','a'):
        try:svg(0,0,0,name)
        except ValueError:bad+=1
        else:raise AssertionError(name)
    cases=[(40,30,55),(40,-30,55),(40,30,-55),(-40,30,55),(0,40,35),(50,0,0),(0,0,35),(0,0,0),(40,40,-40),(-40,0,-40)]
    sheet=Image.new('RGB',(920,5*240),'#e4e9ef')
    for i,p in enumerate(cases):
        s=svg(*p);(out/f'case-{i:02}.svg').write_text(s,encoding='utf-8')
        for width in (460,920):
            image=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s.encode(),output_width=width))).convert('RGB')
            assert image.size==(width,width*480//920)
            if width==460:sheet.paste(image,((i%2)*460,(i//2)*240))
            else:image.save(out/f'case-{i:02}.png')
    sheet.save(out/'overview.png')
    sign_sheet=Image.new('RGB',(3*460,9*240),'white')
    for i,p in enumerate(signs):
        image=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg(*p).encode(),output_width=460))).convert('RGB')
        sign_sheet.paste(image,((i%3)*460,(i//3)*240))
    sign_sheet.save(out/'signs.png')
    r=random.Random(921)
    for _ in range(5000):
        p=[r.choice([0,r.uniform(-1,1)*10**r.uniform(-7,6)]) for _ in range(3)]
        ET.fromstring(svg(*p))
    inkscape=shutil.which('inkscape')
    if inkscape:
        subprocess.run([inkscape,str(out/'case-00.svg'),'--export-type=png',f'--export-filename={out/"inkscape.png"}','--export-width=920'],check=True,capture_output=True)
        assert Image.open(out/'inkscape.png').size==(920,480)
    subprocess.run([sys.executable,str(ROOT/'model.py'),'40','30','55','--out',str(out/'cli.svg')],check=True)
    assert (out/'cli.svg').read_text(encoding='utf-8')==svg(40,30,55)
    report={'source_points':len(SOURCE),'signed_zero_cases':len(signs),'extra_cases':len(extra),'geometry_and_svg_cases':len(SOURCE)+len(signs)+len(extra),'circle_checks':7*(len(SOURCE)+len(signs)+len(extra)),'renders':2*len(cases)+len(signs),'inkscape_renders':int(bool(inkscape)),'random_layouts':5000,'invalid_inputs_rejected':bad,'deterministic_cli':True,'model_bytes':(ROOT/'model.py').stat().st_size,'model_sha256':hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest()}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));run(p.parse_args().out)
