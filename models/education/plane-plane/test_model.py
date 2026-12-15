"""Independent numerical, SVG and raster regression."""
import argparse,hashlib,io,json,math,random,shutil,subprocess,sys
from pathlib import Path
import xml.etree.ElementTree as ET
import cairosvg
from PIL import Image
from model import geometry,svg,dot,cross,sub,add,mul

# SiteMath planeFromDef values, 14 significant digits, digitized units.
SOURCE=[
((.14212785232883,-.53432930592118,-.60930117666119),-109.7351604324,(29,0,-201),-262493,(874,1374,-1197)),
((-7836,11884.5,-10808.5),-22925761,(16.735695987777,43.790567517326,43.388041264791),-19809.363462129,(868,1365,-1120)),
((-1420,14635,18200),-1898725,(.18874895444192,.71042147778366,-.6146079945854),-421.38100823496,(190,380,-92)),
((-16628,23796,-192),-3588524,(.13158545590201,.45912844858475,.2377532485867),-133.357653998,(112,330,-79)),
((-6,9678,7680),-1546848,(-.0052087932906793,.70310148493337,.67885615386697),-105.86923333667,(143,350,-104)),
((-.026688212248253,-.58889441665523,-.37188122428142),123.2150655364,(-11400,17600,-22000),-2949000,(175,375,-90)),
((12993,22914,21609),-18324295.5,(-24.305762059006,50.109953646759,54.106706834857),25350.822084396,(1284,1892,-1650)),
((4.5557635337285,33.429069618058,54.387865114113),-3022.5736187219,(-90,179,0),-34341,(235.5,282,-102)),
((.0055583011303642,-.88607640045447,-.39201595795459),215.26987732336,(9.0605397864101,38.960321081568,43.830361216764),-8503.882873283,(430,385,-85)),
((6.2074534192658,54.084603240343,45.983322010146),-14985.507734984,(.24860915994187,-.42084583114987,-.45005573524453),-68.547355697001,(377,629,-350)),
((-18.806277296326,27.354445096945,21.942318983832),-578.15383628999,(0,0,-184),-27416,(292,266,-116)),
((-27.857230860689,58.257768391133,54.585137447454),-6043.8881149185,(.34400476798201,-.46569521077277,-.48444774842633),-97.39289610563,(197.5,465,-116)),
((.0028967450451547,-.55897216733715,.34616103289217),1591.3882956315,(-6766.227434555,-12490.24,-9363.5685863874),15032989.366283,(1095.5,1930,-1593)),
((.056692248199432,.53545770015505,.83925864709708),-9.2772287282829,(166,181,0),-136317,(471,618,-302)),
((110,0,-234),-103990,(-5417,24847,-30212.5),-22179851.5,(214,530,-287)),
((-9.3990998046977,41.177433149093,-3.1066973768575),-46414.335565161,(7.7029656688254,59.809672127388,-28.167770106741),-112416.25819534,(662,1313,-1037)),
((-37.005454994345,62.183093133875,49.81559194887),-8320.7547826604,(-.11057221480199,-.58215853618038,.24573428485682),531.23062477119,(170,666,-359)),
((-.011945950443077,-.81315710859992,-.34207929469263),251.61016103575,(.044397313508681,-.48208516844482,-.52274501441782),38.421883986604,(47.5,480,-263)),
((.17221991063623,.49730949169542,.2722946416771),-372.30940996379,(7450,-6050,11700),11888750,(605,1110,-902)),
((-3768,15398,17398.5),3209141,(5070,-1072.5,-17257.5),-22596600,(699.5,1308,-1128))]
SPECIAL=[((1,2,3),-50,(3,-1,1),20,(50,10,20)),((0,1,0),-10,(0,0,1),-20,(10,30,40)),((1,0,0),-10,(0,0,1),-20,(30,10,40)),((1,0,0),-10,(0,1,0),-20,(30,40,10)),((0,1,0),0,(0,0,1),0,(1,0,0)),((0,1,0),0,(0,0,1),0,(1,0,30)),((1,0,0),0,(1,1e-8,0),-1,(0,0,0)),((1e-200,0,0),0,(0,1e-200,0),0,(0,0,0)),((1,0,0),-1e9,(0,0,1),1e9,(1e9,1e9,-1e9)),((1,0,0),-1,(0,1,0),-2,(1,2,3))]
ROOT=Path(__file__).resolve().parent

def check(args):
    n,c,m,e,k=args;g=geometry(*args);p,q,d=(g[x] for x in ('P','Q','direction'));axis=g['axis'];h,g2=g['sections']
    for normal,offset,u in ((n,c,h),(m,e,g2)):
        scale=max(map(abs,normal));normal=tuple(x/scale for x in normal);offset/=scale
        for pt in (p,q,g['C']):assert abs(dot(normal,pt)+offset)<1e-8*max(1,math.hypot(*pt),abs(offset))
        assert abs(dot(normal,d))<1e-12 and abs(dot(normal,u))<1e-12 and abs(u[axis])<1e-12
    assert p[axis]==g['levels'][0] and q[axis]==g['levels'][1] and p[axis]!=q[axis]
    assert abs(dot(g['localK'],d))<1e-10
    assert math.hypot(*cross(sub(g['localQ'],g['localP']),d))<1e-12
    s=svg(*args);assert svg(*args)==s;root=ET.fromstring(s);ids={e.get('id'):e for e in root.iter() if e.get('id')};assert len(ids)==sum(bool(e.get('id')) for e in root.iter())
    labels=[t.text.split(' = ')[-1] for t in root.iter('{http://www.w3.org/2000/svg}text') if t.text and t.text.startswith(('α · P','β · Q'))]
    assert len(labels)==2 and labels[0]!=labels[1]
    def ends(id):
        a=ids[id];return tuple(float(a.get(k)) for k in ('x1','y1','x2','y2'))
    def vec(id):a,b,c,d=ends(id);return (c-a,d-b)
    def close(a,b):return all(abs(x-y)<3e-6 for x,y in zip(a,b))
    lp,lq,lk=(g[x] for x in ('localP','localQ','localK'))
    allpts=[lp,lq,lk,add(lk,mul(d,-.68)),add(lk,mul(d,.68))]+[add(t,mul(u,sign*.55)) for t in (lp,lq) for u in (h,g2) for sign in (-1,1)]
    lo=[min(v[i] for v in allpts) for i in range(3)];hi=[max(v[i] for v in allpts) for i in range(3)];mid=[(a+b)/2 for a,b in zip(lo,hi)];sc=min(190,440/max(hi[0]-lo[0],.001),166/max(hi[1]-lo[1],hi[2]-lo[2],.001))
    for i in (0,1):
        def proj(a):return (308-sc*(a[0]-mid[0]),(248 if i else 500)+(-1 if i else 1)*sc*(a[2 if i else 1]-mid[2 if i else 1]))
        for id,a,b in [(f'r-{i}',lp,lq),(f'l-{i}',add(lk,mul(d,-.68)),add(lk,mul(d,.68)))]+[(f'cut-{i}-{z}-{j}',add(t,mul(u,-.55)),add(t,mul(u,.55))) for z,t in enumerate((lp,lq)) for j,u in enumerate((h,g2))]:assert close(ends(id),(*proj(a),*proj(b)))
        assert close(vec(f'r-{i}'),vec(f'l-{i}'))
        for name,pt in [('P',lp),('Q',lq),('K',lk)]:assert close(ends('link-'+name)[0:2] if i else ends('link-'+name)[2:],proj(pt))
        for j in (0,1):
            v=[tuple(map(float,p.split(','))) for p in ids[f'plane-{i}-{j}'].get('points').split()];assert all(75<x<541 and 160<y<585 for x,y in v)
    a,b=[i for i in range(3) if i!=axis]
    for i in (0,1):
        for z,u in enumerate((h,g2)):assert close(vec(f'detail-{i}-{z}'),(2*.72*119*u[a],-2*.72*119*u[b]))
    return s

def run(out):
    out.mkdir(parents=True,exist_ok=True);rng=random.Random(926)
    for args in SOURCE+SPECIAL:check(args)
    for _ in range(600):
        n,m,k=[tuple(rng.uniform(-100,100) for _ in range(3)) for i in range(3)];check((n,rng.uniform(-100,100),m,rng.uniform(-100,100),k))
    bad=0
    for args in [((1,0,0),1,(2,0,0),2,(0,0,0)),((1,0,0),1,(2,0,0),3,(0,0,0)),((0,0,0),0,(1,0,0),0,(0,0,0)),((1,0,0),0,(1,1e-16,0),1,(0,0,0))]:
        try:geometry(*args)
        except ValueError:bad+=1
        else:raise AssertionError(args)
    samples=SOURCE[:4]+SPECIAL;sheet=Image.new('RGB',(1060,350*((len(samples)+1)//2)),'white')
    for i,args in enumerate(samples):
        s=svg(*args);(out/f'{i:02}.svg').write_text(s,encoding='utf-8')
        for w in (530,1060):
            im=Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s.encode(),output_width=w))).convert('RGB');assert im.size==(w,w*700//1060)
            if w==530:sheet.paste(im,((i%2)*530,(i//2)*350))
            else:im.save(out/f'{i:02}.png')
    sheet.save(out/'overview.png');ink=shutil.which('inkscape')
    if ink:subprocess.run([ink,str(out/'00.svg'),'--export-type=png',f'--export-filename={out/"inkscape.png"}','--export-width=1060'],check=True,capture_output=True)
    subprocess.run([sys.executable,str(ROOT/'model.py'),'1','2','3','-50','3','-1','1','20','50','10','20','--out',str(out/'cli.svg')],check=True);assert (out/'cli.svg').read_text()==svg(*SPECIAL[0])
    count=len(SOURCE)+len(SPECIAL)+600;report=dict(source_cases=len(SOURCE),special_cases=len(SPECIAL),random_cases=600,geometry_svg_cases=count,serialized_line_checks=19*count,invalid_inputs_rejected=bad,cairo_renders=2*len(samples),inkscape_renders=int(bool(ink)),cli_roundtrip=True,model_bytes=(ROOT/'model.py').stat().st_size,model_sha256=hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest());(out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));run(p.parse_args().out)
