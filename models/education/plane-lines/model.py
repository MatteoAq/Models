"""Special lines of a plane: independent vector construction in two projections."""
import argparse
import math
from pathlib import Path

INK='#233445'; GUIDE='#718497'; BLUE='#156eae'; RUST='#a54926'; GREEN='#287758'

def dot(a,b):return sum(x*y for x,y in zip(a,b))
def mul(a,k):return tuple(x*k for x in a)
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def unit(a):
    m=math.hypot(*a)
    if not m:raise ValueError('zero direction')
    return tuple(x/m for x in a)

def geometry(normal):
    n=tuple(map(float,normal))
    if len(n)!=3 or not all(math.isfinite(x) and abs(x)<=1e6 for x in n) or not any(n):
        raise ValueError('nonzero finite normal, components within ±1e6 required')
    n=unit(tuple(x/max(map(abs,n)) for x in n))
    x,y,z=n; r=math.hypot(x,y)
    h=unit((y,-x,0)) if r else (1.,0.,0.)
    f=unit((-z,0,x)) if x or z else (1.,0.,0.)
    # Projection of upward vertical onto the plane, using a stable expression.
    s=unit((-z*(x/r),-z*(y/r),r)) if r else (0.,1.,0.)
    return dict(normal=n,h=h,f=f,s=s,alpha=math.degrees(math.atan2(r,abs(z))),horizontal_plane=not r,vertical_plane=not z)

def svg(normal):
    g=geometry(normal); W,H=1060,620; P=(0.,2.05,2.05); k=54
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Horizontal, frontal and greatest slope of a plane">','<rect width="1060" height="620" fill="white"/>','<g font-family="DejaVu Sans, sans-serif" font-size="14" fill="#233445">']
    def n(v):return f'{v:.6f}'.rstrip('0').rstrip('.') or '0'
    def line(a,b,c=INK,w=1.5,d='',id=''):
        out.append(f'<line id="{id}" x1="{n(a[0])}" y1="{n(a[1])}" x2="{n(b[0])}" y2="{n(b[1])}" stroke="{c}" stroke-width="{w}"'+(f' stroke-dasharray="{d}"' if d else '')+'/>')
    def txt(p,s,c=INK,size=14,weight='normal'):
        out.append(f'<text x="{n(p[0])}" y="{n(p[1])}" fill="{c}" font-size="{size}" font-weight="{weight}">{s}</text>')
    def point(p,c,id):out.append(f'<circle id="{id}" cx="{n(p[0])}" cy="{n(p[1])}" r="3" stroke="{c}" stroke-width="1.5" fill="white"/>')
    txt((24,32),'Главные линии плоскости Σ',INK,24,'bold')
    txt((24,57),'Горизонталь, фронталь и линия наибольшего ската к Π₁',GUIDE,14)
    line((24,72),(1036,72),'#dbe3eb',1,id='header');line((530,85),(530,538),'#dbe3eb',1,id='divider')
    # Same finite plane patch, same scale, different sets of lines.
    h,s=g['h'],g['s'];corners=[add(P,add(mul(h,u),mul(s,v))) for u,v in ((-1.42,-1.42),(1.42,-1.42),(1.42,1.42),(-1.42,1.42))]
    for panel,keys in enumerate((('h','s'),('f',))):
        ox=265+530*panel; oy=309;pre=str(panel)+'-'
        def ep(p,i):return (ox-k*p[0],oy+k*(p[1] if i==1 else -p[2]))
        txt((24+530*panel,100),('Горизонталь и линия ската','Фронталь')[panel],INK,17,'bold')
        line((24+530*panel,oy),(506+530*panel,oy),INK,1.2,id=pre+'axis');txt((28+530*panel,oy-8),'x₁₂',INK,13)
        txt((28+530*panel,130),'Π₂',GUIDE,14,'bold');txt((28+530*panel,515),'Π₁',GUIDE,14,'bold')
        for i in (1,2):
            pp=[ep(p,i) for p in corners];out.append('<polygon points="'+' '.join(n(x)+','+n(y) for x,y in pp)+'" fill="#dbe8f0" fill-opacity=".36" stroke="#9aacb9" stroke-width="1"/>')
        line(ep(P,1),ep(P,2),GUIDE,1,'4 4',pre+'center-guide')
        used=[]
        for key in keys:
            c={'h':BLUE,'f':RUST,'s':GREEN}[key];label={'h':'h','f':'f','s':'ЛС'}[key];d=g[key]
            A,B=add(P,mul(d,-1.08)),add(P,mul(d,1.08))
            for j,p in enumerate((A,B)):line(ep(p,1),ep(p,2),GUIDE,.8,'3 4',pre+key+'-guide-'+str(j))
            for i in (1,2):
                a,b=ep(A,i),ep(B,i);line(a,b,c,2.6,id=pre+key+str(i))
                for j,p in enumerate((a,b)):point(p,c,pre+key+str(i)+'-'+str(j))
                # Choose a label on the outer side of the projected endpoint.
                mid=ep(P,i)
                q=max((a,b),key=lambda p:(p[0],-p[1]));dx,dy=q[0]-mid[0],q[1]-mid[1];r=math.hypot(dx,dy)
                if r<1e-7:dx,dy,r=1,0,1
                t=label+'₁₂'[i-1]+(' •' if math.dist(a,b)<1e-7 else '')
                options=[(q[0]+10,q[1]-8),(q[0]+10,q[1]+18),(q[0]-45,q[1]-8),(q[0]-45,q[1]+18),(mid[0]+45,mid[1]-22)]
                u,v=next(((u,v) for u,v in options if not any(abs(u-x)<45 and abs(v-y)<20 for x,y in used)),options[-1]);used.append((u,v));txt((u,v),t,c,14,'bold')
        for i in (1,2):point(ep(P,i),INK,pre+'P'+str(i))
        if panel==0 and not g['vertical_plane'] and not g['horizontal_plane']:
            p=ep(P,1);u=(-h[0],h[1]);v=(-s[0],s[1]);r=math.hypot(*v)
            if r>1e-7:
                u=mul(u,10);v=mul(v,10/r);a=add(p,u);b=add(a,v);c=add(p,v)
                line(a,b,INK,.95,id='right-a');line(b,c,INK,.95,id='right-b')
    line((24,540),(1036,540),'#dbe3eb',1,id='footer')
    txt((24,565),'h₂ и f₁ параллельны x₁₂ или вырождены.',INK,14,'bold')
    if g['horizontal_plane']:txt((24,590),'Σ горизонтальна: скат 0°, направление ЛС выбрано условно.',GUIDE,13)
    elif g['vertical_plane']:txt((24,590),'Σ вертикальна: ЛС₁ – точка; скат 90°.',GUIDE,13)
    else:txt((24,590),'Угол наклона Σ к Π₁: '+f"{g['alpha']:.2f}"+'°',GREEN,14,'bold')
    txt((554,565),'ЛС₁ перпендикулярна h₁, если обе – прямые.',INK,14,'bold')
    txt((554,590),'• – проекция в точку. Штрихи – линии связи.',GUIDE,12)
    out.append('</g></svg>');return '\n'.join(out)+'\n'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('normal',nargs=3,type=float);p.add_argument('--out',required=True,type=Path);a=p.parse_args();a.out.write_text(svg(a.normal),encoding='utf-8')
