"""Two plane intersections by parallel level cuts, and a parallel through K."""
import argparse
import math
from fractions import Fraction as F
from pathlib import Path

INK='#233445'; GUIDE='#718497'; BLUE='#156eae'; RUST='#a54926'; GREEN='#287758'; PURPLE='#7758a6'
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,k):return tuple(x*k for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def unit(a):
    m=max(map(abs,a));v=tuple(float(x/m) for x in a);return mul(v,1/math.hypot(*v))

def geometry(N,c,M,e,K):
    N,M,K=[tuple(map(float,p)) for p in (N,M,K)];c,e=float(c),float(e)
    if any(len(p)!=3 for p in (N,M,K)) or not all(math.isfinite(x) and abs(x)<=1e9 for x in (*N,*M,*K,c,e)) or not any(N) or not any(M):raise ValueError('finite triples and offsets within ±1e9; nonzero normals')
    n,m,k=[tuple(map(F,p)) for p in (N,M,K)];c,e=F(c),F(e);v=cross(n,m)
    if not any(v):raise ValueError('coincident planes' if all(n[i]*e==m[i]*c for i in range(3)) else 'parallel planes')
    d=unit(v);peak=max(map(abs,v));axis=next(i for i in (2,1,0) if abs(v[i])>=peak/2)
    # Exact closest point C on r to K, then two distinct level cuts.
    O=mul(cross(sub(mul(n,e),mul(m,c)),v),1/dot(v,v));C=add(O,mul(v,dot(sub(k,O),v)/dot(v,v)))
    if max(map(abs,C))>1e12:raise ValueError('intersection outside supported range ±1e12')
    delta=sub(k,C);span=max(50.,math.hypot(*map(float,delta)));u=F(span*.68*d[axis]);levels=(C[axis]-u,C[axis]+u)
    i,j=[i for i in range(3) if i!=axis];det=n[i]*m[j]-n[j]*m[i]
    def cut(level):
        a=-c-n[axis]*level;b=-e-m[axis]*level;q=[F(0)]*3;q[axis]=level;q[i]=(a*m[j]-n[j]*b)/det;q[j]=(n[i]*b-a*m[i])/det;return tuple(q)
    p,q=map(cut,levels);ax=tuple(int(i==axis) for i in range(3));h,g=unit(cross(n,ax)),unit(cross(m,ax))
    fl=lambda a:tuple(map(float,a));local=lambda a:fl(mul(sub(a,C),1/F(span)))
    return dict(P=fl(p),Q=fl(q),C=fl(C),K=K,direction=d,axis=axis,levels=fl(levels),sections=(h,g),span=span,localP=local(p),localQ=local(q),localK=local(k),coincident_line=not any(delta),contains_K=(dot(n,k)+c==0,dot(m,k)+e==0),angle=math.degrees(math.asin(min(1.,math.hypot(*cross(unit(n),unit(m)))))))

def svg(N,c,M,e,K):
    g=geometry(N,c,M,e,K);p,q,k=(g[x] for x in ('localP','localQ','localK'));d=g['direction'];axis=g['axis'];h,j=g['sections'];names=('профильные','фронтальные','горизонтальные');dim='xyz'[axis]
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1060 700" role="img" aria-label="Intersection of two planes by level cuts">','<rect width="1060" height="700" fill="white"/>','<g font-family="DejaVu Sans, sans-serif" font-size="14" fill="#233445">']
    def num(x):return f'{x:.6f}'.rstrip('0').rstrip('.') or '0'
    def val(x):return f'{x:.6g}'.replace('-','−')
    def line(a,b,col=GUIDE,w=1.2,dash='',id=''):
        out.append(f'<line id="{id}" x1="{num(a[0])}" y1="{num(a[1])}" x2="{num(b[0])}" y2="{num(b[1])}" stroke="{col}" stroke-width="{w}"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
    def text(x,y,s,col=INK,size=14,b=False):out.append(f'<text x="{num(x)}" y="{num(y)}" fill="{col}" font-size="{size}" font-weight="{"bold" if b else "normal"}">{s}</text>')
    def circle(a,col):out.append(f'<circle cx="{num(a[0])}" cy="{num(a[1])}" r="3.4" fill="white" stroke="{col}" stroke-width="1.7"/>')
    text(24,34,'Пересечение двух плоскостей',INK,24,True);text(24,59,'Σ ∩ Θ = r;  ℓ через K имеет направление r',GUIDE,14)
    line((24,76),(1036,76),'#dbe3eb',1,id='header');line((610,88),(610,626),'#dbe3eb',1,id='divider')
    text(24,106,'Согласованные проекции',INK,17,True);text(634,106,'Два сечения уровня',INK,17,True)
    text(634,128,names[axis].capitalize()+' плоскости · '+dim+' = const',GUIDE,13)
    # A shared scale and x translation; vertical origins fit each view independently.
    # Plane patches join the two real section segments, not arbitrary quadrilaterals.
    patches=[[add(pt,mul(u,sign*.55)) for pt,sign in ((p,-1),(p,1),(q,1),(q,-1))] for u in (h,j)]
    allpts=[p,q,k,add(k,mul(d,-.68)),add(k,mul(d,.68))]+[v for patch in patches for v in patch]
    lo=[min(v[i] for v in allpts) for i in range(3)];hi=[max(v[i] for v in allpts) for i in range(3)];mid=[(a+b)/2 for a,b in zip(lo,hi)]
    sc=min(190,440/max(hi[0]-lo[0],.001),166/max(hi[1]-lo[1],hi[2]-lo[2],.001));ox=308
    def proj(a,i):
        ax=2 if i else 1;return (ox-sc*(a[0]-mid[0]),(248 if i else 500)+(-1 if i else 1)*sc*(a[ax]-mid[ax]))
    positions={(i,name):proj(a,i) for i in (0,1) for name,a in [('P',p),('Q',q),('K',k)]}
    for name in ('P','Q','K'):line(positions[1,name],positions[0,name],'#aab8c5',.95,'4 4',f'link-{name}')
    line((24,369),(590,369),'#dbe3eb',1,id='band')
    for i,oy in ((1,248),(0,500)):
        text(24,oy-116,'Π'+('₂' if i else '₁')+' · '+('фронтальная' if i else 'горизонтальная'),GUIDE,13,True)
        for z,(patch,col) in enumerate(zip(patches,(BLUE,PURPLE))):
            v=[proj(a,i) for a in patch]
            out.append(f'<polygon id="plane-{i}-{z}" points="'+ ' '.join(num(x)+','+num(y) for x,y in v)+f'" fill="{col}" fill-opacity=".075" stroke="{col}" stroke-opacity=".4" stroke-width=".8"/>')
        for b,pt in enumerate((p,q)):
            for z,(u,col) in enumerate(((h,BLUE),(j,PURPLE))):line(proj(add(pt,mul(u,-.55)),i),proj(add(pt,mul(u,.55)),i),col,1.65,'',f'cut-{i}-{b}-{z}')
        line(proj(p,i),proj(q,i),GREEN,4.2,id=f'r-{i}')
        line(proj(add(k,mul(d,-.68)),i),proj(add(k,mul(d,.68)),i),RUST,2.1,id=f'l-{i}')
        groups={}
        for name,col in [('P',GREEN),('Q',GREEN),('K',RUST)]:
            x,y=positions[i,name];groups.setdefault((round(x,4),round(y,4)),[]).append((name+('₂' if i else '₁'),col))
        occupied=[]
        for (x,y),items in groups.items():
            s=' / '.join(v[0] for v in items);col=items[0][1] if len(items)==1 else INK;circle((x,y),col);w=8*len(s)+5
            candidates=[]
            for gap in (9,18,30,46):
                for dx,dy in ((gap,-gap),(-w-gap,-gap),(gap,gap+14),(-w-gap,gap+14)):
                    box=(x+dx,y+dy-14,x+dx+w,y+dy+3)
                    if 24<box[0] and box[2]<590 and oy-110<box[1] and box[3]<oy+121 and not any(box[0]<b[2]+2 and box[2]>b[0]-2 and box[1]<b[3]+2 and box[3]>b[1]-2 for b in occupied+[(a-5,b-5,a+5,b+5) for a,b in groups]):candidates.append((box,gap))
                if candidates:break
            if not candidates:continue
            box,gap=candidates[0];occupied.append(box);tx,ty=box[0],box[1]+14
            if gap>18:line((x,y),(min(max(x,box[0]),box[2]),min(max(y,box[1]),box[3])),GUIDE,.65,id=f'label-{i}-{len(occupied)}')
            out.append(f'<rect x="{num(box[0])}" y="{num(box[1])}" width="{w}" height="17" fill="white" fill-opacity=".94"/>');text(tx+2,ty,s,col,13,True)
    # The cut planes are shown face-on in a separate, local equal-scale view.
    axes=[i for i in range(3) if i!=axis];a,b=axes
    levels=[val(v) for v in g['levels']]
    if levels[0]==levels[1]:levels=[format(v,'.12g').replace('-','−') for v in g['levels']]
    for i,(pt,oy) in enumerate(((p,255),(q,493))):
        ox=824;sc=119
        def proj(v):return (ox+sc*v[a],oy-sc*v[b])
        text(634,oy-100,('α · P' if not i else 'β · Q')+'   '+dim+' = '+levels[i],INK,15,True)
        for z,(v,col) in enumerate(((h,BLUE),(j,PURPLE))):line(proj(mul(v,-.72)),proj(mul(v,.72)),col,2.5,id=f'detail-{i}-{z}')
        circle((ox,oy),GREEN);text(ox+12,oy-12,'P' if not i else 'Q',GREEN,15,True)
        text(634,oy+99,'Σ ∩ '+('α' if not i else 'β')+'   /   Θ ∩ '+('α' if not i else 'β'),GUIDE,12)
    text(634,615,'Угол плоскостей: '+val(g['angle'])+'°',GUIDE,13)
    if g['angle']<1:text(24,625,'Малый угол: линии сечений могут сливаться.',RUST,12)
    elif g['coincident_line']:text(24,625,'K лежит на r; искомая ℓ совпадает с r.',RUST,12)
    elif any(g['contains_K']):text(24,625,'ℓ лежит в '+('Σ' if g['contains_K'][0] else 'Θ')+' и параллельна другой плоскости.',RUST,12)
    line((24,638),(1036,638),'#dbe3eb',1,id='footer')
    for x,col,s in [(24,BLUE,'Σ · сечения'),(244,PURPLE,'Θ · сечения'),(464,GREEN,'r = PQ'),(684,RUST,'ℓ через K')]:line((x,657),(x+25,657),col,3,id='legend-'+str(x));text(x+32,662,s,col,13)
    text(24,687,'Виды Π₁/Π₂ в общем масштабе; справа увеличенные сечения. Плоскости показаны условными фрагментами.',GUIDE,12)
    out.append('</g></svg>');return '\n'.join(out)+'\n'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('coords',nargs=11,type=float);p.add_argument('--out',type=Path,required=True);a=p.parse_args();v=a.coords;a.out.write_text(svg(v[:3],v[3],v[4:7],v[7],v[8:]),encoding='utf-8')
