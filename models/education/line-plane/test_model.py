"""Numerical, serialized geometry and render checks."""
import argparse, hashlib, io, json, math, random, shutil, subprocess, sys
from pathlib import Path
import xml.etree.ElementTree as ET
import cairosvg
from PIL import Image
from model import geometry,svg,dot,cross,sub

# Source plane and line from SiteMath's planeFromScheme/schemeLine3,
# rounded to 14 significant digits at extraction. Drawing units, not mm.
SOURCE=[
((241.30494995882,1312.7202056364,-1159.9428965597),(6.585543813753,77.080686764972,33.743478438924),(171.46,1363.0563855422,-1166.9162637363),(297.54,1299.2568674699,-1240.3474725275)),
((174.46,1292.162,-1203.56),(-6212.544,3552.64,13276.224),(192.76,1316.24,-1135.8528671329),(309.24,1295.76,-1193.6855944056)),
((256.15507705744,299.22211321591,-145.79429356927),(-.24044869475191,-.741551856924,.42432122603279),(186,332.6,-197.47368421053),(314,377.4,-160.42105263158)),
((201.07042958171,306.289825976,-122.88565980393),(-6.0163506225171,39.328052641752,35.161161789661),(120.66,339.57849246231,-168.43991189427),(272.34,402.07979899497,-82.242907488987)),
((193.4375117232,281.21115099189,-170.46459506062),(-.21814325931346,-.77647090311339,.38697319648211),(127.78,297.99346733668,-210.4),(269.22,344.19246231156,-165.6)),
((291.76866489246,289.62415871139,-141.66442322728),(.024200577440716,.94925765921235,.31326472083868),(182.34,311.51175675676,-153.07103448276),(350.66,380.88689189189,-205.30827586207)),
((404.7,1911.7,-1720.6),(-.053249949486473,.54879404631686,-.68299484337028),(235.84,1896.3831325301,-1720.5259786477),(420.16,1959.3036144578,-1782.840569395)),
((81,296,-115),(5360,9466.5,15101),(86.74,261.52572614108,-156.84937238494),(242.26,297.01784232365,-124.31380753138)),
((234.81029236957,332.44457334621,-156.04757324303),(-27.183298520778,45.386723857952,-30.704810525782),(150,347,-213.36734693878),(310,379,-206.83673469388)),
((374.51431027689,388.70371962391,-194.48038829387),(-.25655536068374,.68919617052648,-.45007001950528),(264.72,441.58,-204.95568075117),(427.28,397.42,-260.66873239437)),
((219,238,-188),(-2806,6612,8852),(259.6,252.17931034483,-125.56595744681),(336.4,224.3724137931,-168.05106382979)),
((266.5,458,-181),(4985,23978.5,28270),(278.2,379.68038585209,-221.68),(495.8,486.73118971061,-174.32)),
((418.867,1857.21,-1652.754),(-.089344325797714,-.72616198017472,.61904092211693),(260.68,1921.3075737538,-1756.8539289081),(533.32,1901.818634029,-1659.7819188345)),
((409.01847833564,696.82826030872,-442.94322837613),(-57.333371688694,34.457180394033,-37.53481415173),(251.44,630.0725,-464.7),(416.56,516.5525,-410.3)),
((429.00353271082,575.53825257429,-365.18179813094),(-35.547129776839,51.267309656066,-50.716153937589),(300.1,617.53125,-445.21107594937),(520.9,594.53125,-373.2414556962)),
((256,1260,-1082),(7800,9385,15527.5),(253.64,1192.5093449782,-1126.4453097345),(412.36,1245.1849781659,-1056.9175221239)),
((232.82447516049,403.36788439702,-235.05555876853),(-.12062007883565,-.54570572281715,.72787513985843),(171.2,524.83225806452,-312.63455149502),(388.8,342.32903225806,-233.11295681063)),
((48.5,424,-282),(-1751,25412,22715.5),(94,384.5069124424,-283),(254,472.98617511521,-283)),
((392.53928393248,1096.8923284899,-902.06167299537),(-20.655678320137,40.087956321532,36.749650771783),(351,1040.8,-910.5),(479,1079.2,-974.5)),
((177.5,1278,-1149),(.098506087565283,.57988130121752,-.77986199791214),(144.56,1316.42,-1229.7066666667),(331.44,1328.58,-1145.0993034826))]
SPECIAL=[((0,0,0),n,tuple(-x for x in d),d) for n,d in [((1,2,3),(4,2,3)),((0,0,1),(0,0,1)),((0,1,0),(0,1,0)),((1,0,0),(1,0,0)),((1,2,3),(0,1,0)),((1,2,3),(0,0,1)),((0,0,1),(1,0,1)),((0,1,0),(1,1,0)),((1,0,0),(1,1,1)),((1,0,0),(1e-5,1,1))]]
ROOT=Path(__file__).resolve().parent

def check(args):
    p,n,a,b=args;g=geometry(*args);k=g['K'];d=g['direction'];s=g['section'];o=g['omega'];v=sub(b,a)
    assert abs(dot(g['normal'],sub(k,p)))<1e-7*max(1,math.hypot(*k),math.hypot(*p))
    assert math.hypot(*cross(sub(k,a),d))<1e-7*max(1,math.hypot(*k),math.hypot(*a))
    assert abs(dot(s,g['normal']))<1e-12 and abs(dot(s,o))<1e-12 and abs(dot(d,o))<1e-12
    assert abs(o[2 if g['primary']==0 else 1])<1e-12
    for i,axis in enumerate((2,1)):
        if n[axis]:
            for j,sign in enumerate((-1,1)):
                # Competitor on plane at identical projected coordinates.
                q=[sign*x for x in d];r=q.copy();r[axis]-=dot(n,q)/n[axis]
                assert g['visibility'][i][j]==(q[axis]>=r[axis])
                if sign==1:assert math.isclose(g['gaps'][i],q[axis]-r[axis],rel_tol=1e-10,abs_tol=1e-12)
        else:assert g['visibility'][i]==(True,True)
    text=svg(*args);assert text==svg(*args);root=ET.fromstring(text)
    ids={e.get('id'):e for e in root.iter() if e.get('id')};assert len(ids)==sum(bool(e.get('id')) for e in root.iter())
    for i,axis in ((0,1),(1,2)):
        def proj(q):return (315-77*q[0],(218 if i else 475)+(-1 if i else 1)*77*q[axis])
        for id,u,v in [(f'section-{i}',[-1.25*x for x in s],[1.25*x for x in s]),(f'line-{i}-0',[0,0,0],[-1.45*x for x in d]),(f'line-{i}-1',[0,0,0],[1.45*x for x in d])]:
            e=ids[id];assert all(abs(float(e.get(k))-x)<1e-6 for k,x in zip(('x1','y1','x2','y2'),(*proj(u),*proj(v))))
            if id.startswith('line'):assert bool(e.get('stroke-dasharray'))!=g['visibility'][i][int(id[-1])]
    return text

def run(out):
    out.mkdir(parents=True,exist_ok=True);rng=random.Random(925)
    for a in SOURCE+SPECIAL:check(a)
    for _ in range(600):check(tuple(tuple(rng.uniform(-100,100) for _ in range(3)) for j in range(4)))
    bad=0
    for args in [((0,0,0),(0,0,1),(0,0,1),(1,0,1)),((0,0,0),(0,0,1),(0,0,0),(1,0,0)),((0,0,0),(0,0,0),(0,0,0),(1,0,0)),((0,0,0),(1,0,0),(1,0,0),(1,0,0))]:
        try:geometry(*args)
        except ValueError:bad+=1
        else:raise AssertionError(args)
    samples=SOURCE[:4]+SPECIAL;sheet=Image.new('RGB',(1000,340*((len(samples)+1)//2)),'white')
    for i,args in enumerate(samples):
        s=svg(*args);(out/f'{i:02}.svg').write_text(s,encoding='utf-8')
        for width in (500,1000):
            im=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s.encode(),output_width=width))).convert('RGB')
            assert im.size==(width,width*680//1000)
            if width==500:sheet.paste(im,((i%2)*500,(i//2)*340))
            else:im.save(out/f'{i:02}.png')
    sheet.save(out/'overview.png');ink=shutil.which('inkscape')
    if ink:subprocess.run([ink,str(out/'00.svg'),'--export-type=png',f'--export-filename={out/"inkscape.png"}','--export-width=1000'],check=True,capture_output=True)
    subprocess.run([sys.executable,str(ROOT/'model.py'),*[str(x) for p in SOURCE[0] for x in p],'--out',str(out/'cli.svg')],check=True)
    assert (out/'cli.svg').read_text()==svg(*SOURCE[0])
    report=dict(source_cases=len(SOURCE),special_cases=len(SPECIAL),random_cases=600,geometry_svg_cases=len(SOURCE)+len(SPECIAL)+600,serialized_line_checks=6*(len(SOURCE)+len(SPECIAL)+600),invalid_inputs_rejected=bad,cairo_renders=2*len(samples),inkscape_renders=int(bool(ink)),cli_roundtrip=True,model_bytes=(ROOT/'model.py').stat().st_size,model_sha256=hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest())
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));run(p.parse_args().out)
