"""Independent construction of a secant and a parallel through C, given segment AB."""
import argparse
import math
from fractions import Fraction
from pathlib import Path

INK='#233445'; GUIDE='#8698aa'; RUST='#a54926'; BLUE='#156eae'; GREEN='#287758'

def geometry(A,B,C,t=.5):
    p=[tuple(map(float,q)) for q in (A,B,C)]
    if any(len(q)!=3 for q in p) or not all(math.isfinite(x) and abs(x)<=1e6 for q in p for x in q):
        raise ValueError('three finite xyz triples within ±1e6 required')
    t=float(t)
    if not math.isfinite(t) or not 0<=t<=1:raise ValueError('t must be in [0,1]')
    # Exact rational predicates on the represented input floats, avoiding false
    # collinearity for points close to AB. Coordinates returned as floats.
    a,b,c=[tuple(map(Fraction,q)) for q in p]
    v=tuple(y-x for x,y in zip(a,b));w=tuple(y-x for x,y in zip(a,c))
    if not any(v):raise ValueError('A=B: line AB undefined')
    j=max(range(3),key=lambda j:abs(v[j]));s=w[j]/v[j]
    on=all(w[i]==s*v[i] for i in range(3))
    if on and not 0<=s<=1:raise ValueError('C on AB outside segment: no distinct secant')
    k=c if on else tuple(x+Fraction(t)*d for x,d in zip(a,v))
    d=tuple(x+u/2 for x,u in zip(c,v))
    # At K=C select a transverse coordinate axis, with deterministic length.
    j2=min(range(3),key=lambda i:abs(v[i]));size=max(map(abs,v))/2
    e=tuple(x+(size if i==j2 else 0) for i,x in enumerate(c)) if on else k
    def floats(q):return tuple(map(float,q))
    return dict(A=p[0],B=p[1],C=p[2],K=floats(k),D=floats(d),E=floats(e),
                t=float(s) if on else t,coincident=on,profile=v[0]==0,
                direction_parallel=floats(v),direction_secant=floats(tuple(y-x for x,y in zip(c,e))))


def svg(A,B,C,t=.5):
    g=geometry(A,B,C,t);W,H=1160,840
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Intersecting and parallel lines through C">','<rect width="1160" height="840" fill="white"/>','<g font-family="DejaVu Sans, sans-serif" font-size="14" fill="#233445">']
    def n(v):return f'{v:.6f}'.rstrip('0').rstrip('.') or '0'
    def val(v):return f'{v:.6g}'.replace('-','−')
    def line(p,q,c=INK,w=1.5,d='',id=''):
        out.append(f'<line id="{id}" x1="{n(p[0])}" y1="{n(p[1])}" x2="{n(q[0])}" y2="{n(q[1])}" stroke="{c}" stroke-width="{w}"'+(f' stroke-dasharray="{d}"' if d else '')+'/>')
    def txt(p,s,c=INK,size=14,weight='normal'):
        out.append(f'<text x="{n(p[0])}" y="{n(p[1])}" fill="{c}" font-size="{size}" font-weight="{weight}">{s}</text>')
    def dot(p,c,id):
        out.append(f'<circle id="{id}" cx="{n(p[0])}" cy="{n(p[1])}" r="3" stroke="{c}" stroke-width="1.7" fill="white"/>')
    txt((24,32),'Прямые через точку C',INK,24,'bold')
    for i,name in enumerate('ABC'):txt((24+380*i,57),name+' ('+'; '.join(map(val,g[name]))+')',GUIDE,13)
    line((24,74),(1136,74),'#dbe3eb',1,id='header');line((580,87),(580,764),'#dbe3eb',1,id='divider')
    # Shared isotropic scale across both main diagrams; profile views use a
    # second common scale. Tails are finite samples of the same straight lines.
    def tail(P,Q,f):return tuple(x+f*(y-x) for x,y in zip(P,Q))
    triples=[g[k] for k in ('A','B','C','K','D','E')]
    for q in (g['D'],g['E']):triples.extend([tail(g['C'],q,-.18),tail(g['C'],q,1.18)])
    m=max(map(abs,(v for p in triples for v in p))) or 1
    def hits(box,a,b):
        lo,hi=0.,1.
        for j in (0,1):
            v=b[j]-a[j]
            if not v:
                if not box[j]<=a[j]<=box[j+2]:return False
            else:
                t,u=sorted(((box[j]-a[j])/v,(box[j+2]-a[j])/v))
                lo=max(lo,t);hi=min(hi,u)
                if lo>hi:return False
        return True
    def plot(panel,profile=False):
        x=panel*580; color=(RUST,GREEN)[panel]; key='D' if panel else ('E' if g['coincident'] else 'K');name='T' if key=='E' else key
        names=[('A','A',INK),('B','B',INK),('C','C',color),(key,name,color)]
        if g['coincident'] and not panel:names.append(('K','K',color))
        O=(x+290,313 if not profile else 640);scale=172 if not profile else 90
        def project(p,i):
            X,Y,Z=p;u,v=((-X,Y),(-X,-Z),(Y,-Z))[i]
            return (O[0]+scale*(u/m),O[1]+scale*(v/m))
        ns=('₁','₂','₃');ids=[2] if profile else [0,1];prefix=f'{panel}-{int(profile)}-'
        if profile:
            line((x+24,510),(x+556,510),'#dbe3eb',1,id=prefix+'separator');txt((x+24,534),'Π₃ · профильная проверка',GUIDE,13,'bold')
            line((x+165,O[1]),(x+415,O[1]),GUIDE,1,id=prefix+'y');line((O[0],544),(O[0],746),GUIDE,1,id=prefix+'z');txt((x+422,O[1]+4),'y',GUIDE,12);txt((O[0]+8,552),'z',GUIDE,12)
            bounds=(x+24,539,x+556,756)
        else:
            line((x+24,O[1]),(x+556,O[1]),INK,1.2,id=prefix+'axis');txt((x+27,O[1]-7),'x₁₂',INK,13);txt((x+27,142),'Π₂',GUIDE,14,'bold');txt((x+27,493),'Π₁',GUIDE,14,'bold')
            txt((x+24,115),('Пересечение · ℓ','Параллельное направление · a')[panel],color,19,'bold')
            bounds=(x+24,132,x+556,502)
            for k,_,_ in names:
                line(project(g[k],0),project(g[k],1),GUIDE,1,'4 4',prefix+'guide-'+k)
        groups={O:[('O',GUIDE)]};dot(O,GUIDE,prefix+'origin')
        segments=[]
        for i in ids:
            a,b,c,q=(project(g[k],i) for k in ('A','B','C',key))
            segments.extend([(a,b),(c,q)])
            line(a,b,INK,2.7,id=prefix+'AB-'+str(i))
            line(project(tail(g['C'],g[key],-.18),i),c,color,1.2,'4 3',prefix+'tail-a-'+str(i))
            line(q,project(tail(g['C'],g[key],1.18),i),color,1.2,'4 3',prefix+'tail-b-'+str(i))
            line(c,q,color,1.9,'5 2' if panel and g['coincident'] else '',prefix+'result-'+str(i))
            for k,name,col in names:
                r=project(g[k],i);dot(r,col,prefix+k+str(i));groups.setdefault(tuple(round(v,5) for v in r),[]).append((name+ns[i],col))
        used=[(x+24,132,x+63,148),(x+24,294,x+68,313),(x+24,475,x+63,500)] if not profile else [(x+24,515,x+250,538),(O[0]+3,539,O[0]+30,556),(x+415,O[1]-8,x+445,O[1]+8)]
        obstacles=[(u-4,v-4,u+4,v+4) for u,v in groups]
        for r,items in groups.items():
            s=' / '.join(v[0] for v in items);col=items[0][1] if len(items)==1 else INK;w=max(20,7.5*len(s)+5)
            good=[]
            for d in (6,13,22,34,48,70,95,125,155):
                for dx,dy in ((d,-18-d),(d,d),(-w-d,-18-d),(-w-d,d),(d,-9),(-w-d,-9),(-w/2,-18-d),(-w/2,d)):
                    box=(r[0]+dx,r[1]+dy,r[0]+dx+w,r[1]+dy+18)
                    if box[0]>=bounds[0] and box[1]>=bounds[1] and box[2]<=bounds[2] and box[3]<=bounds[3] and not any(box[0]<e[2]+2 and box[2]>e[0]-2 and box[1]<e[3]+2 and box[3]>e[1]-2 for e in used+obstacles):good.append(box)
                if good:
                    clear=[b for b in good if not any(hits(b,a,z) for a,z in segments)]
                    if clear:good=clear;break
                    if d>=34:break
            if not good:raise ValueError('label layout exceeded bounds')
            box=good[0];used.append(box);u,v=box[:2]
            near=(min(max(r[0],u),u+w),min(max(r[1],v),v+18))
            if math.dist(r,near)>12:line(r,near,GUIDE,.7,id=prefix+'leader-'+str(len(used)))
            out.append(f'<rect x="{n(u)}" y="{n(v)}" width="{n(w)}" height="18" fill="white" fill-opacity=".94"/>');txt((u+2,v+14),s,col,13,'bold')
    for p in (0,1):plot(p);plot(p,True)
    txt((24,780),'K = C; ℓ проходит через C и T' if g['coincident'] else 'K = A + '+val(g['t'])+' · (B − A); ℓ проходит через C и K',RUST,14,'bold')
    txt((604,780),'a совпадает с AB' if g['coincident'] else 'D = C + 0,5 · (B − A); a проходит через C и D',GREEN,14,'bold')
    txt((24,805),'Тёмный: AB; цветной: искомая прямая; штриховые концы – продолжения. / – совпадение проекций.',GUIDE,12)
    txt((24,824),'Положительные x – влево, y – вниз, z – вверх на эпюре. Эпюры в общем масштабе; профильные виды уменьшены.',GUIDE,12)
    out.append('</g></svg>');return '\n'.join(out)+'\n'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('coords',nargs=9,type=float);p.add_argument('--t',type=float,default=.5);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.write_text(svg(a.coords[:3],a.coords[3:6],a.coords[6:],a.t),encoding='utf-8')
