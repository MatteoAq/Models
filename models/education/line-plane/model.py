"""Line-plane intersection with a projecting auxiliary plane and visibility."""
import argparse
import math
from fractions import Fraction
from pathlib import Path

INK='#233445'; GUIDE='#718497'; BLUE='#156eae'; RUST='#a54926'; GREEN='#287758'
def add(a,b):return tuple(x+y for x,y in zip(a,b))
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def mul(a,k):return tuple(x*k for x in a)
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def unit(a):
    m=math.hypot(*a)
    if not m:raise ValueError('zero direction')
    return mul(a,1/m)

def geometry(P,N,A,B):
    P,N,A,B=[tuple(map(float,p)) for p in (P,N,A,B)]
    if any(len(p)!=3 for p in (P,N,A,B)) or not all(math.isfinite(x) and abs(x)<=1e6 for p in (P,N,A,B) for x in p):raise ValueError('finite triples within ±1e6 required')
    p,n,a,b=[tuple(map(Fraction,v)) for v in (P,N,A,B)];v=sub(b,a)
    if not any(n) or not any(v):raise ValueError('nonzero normal and distinct endpoints required')
    den=dot(n,v);num=dot(n,sub(p,a))
    if not den:raise ValueError('line in plane' if not num else 'parallel line: no intersection')
    t=num/den;within=0<=t<=1;k=add(a,mul(v,t))
    try:K=tuple(map(float,k));t=float(t)
    except OverflowError:raise ValueError('intersection exceeds float range') from None
    if not all(math.isfinite(x) and abs(x)<=1e12 for x in K):raise ValueError('intersection outside supported display range ±1e12')
    # Use a scale-safe unit vector and select the projecting plane whose
    # section is most distinct from the given line in the opposite view.
    n=unit(tuple(x/max(map(abs,N)) for x in N));d=unit(tuple(float(x/max(map(abs,v))) for x in v))
    incidence=abs(dot(n,d)); candidates=[]
    for side,axis in enumerate(((0.,0.,1.),(0.,1.,0.))):
        c=cross(d,axis);size=math.hypot(*c)
        if size<1e-14:continue
        omega=unit(c);s=cross(n,omega);size2=math.hypot(*s)
        if size2<1e-14:continue
        s=unit(s);other=2 if side==0 else 1
        # projected determinant on opposite plane (x,z or x,y)
        det=abs(d[0]*s[other]-d[other]*s[0]);candidates.append((det,side,omega,s))
    if not candidates:raise ValueError('auxiliary section is numerically unresolved')
    _,side,omega,s=max(candidates,key=lambda x:x[0]);
    # Visibility at K±d: compare z (top view), y (front view).
    # If the plane is edge-on, it has no projected area to hide the line.
    vis=[];gaps=[]
    for axis in (2,1):
        if N[axis]==0:vis.append((True,True));gaps.append(None);continue
        sign=den*Fraction(N[axis])
        vis.append((sign<0,sign>0))
        try:gap=float(den/(Fraction(N[axis])*max(map(abs,v))))/math.hypot(*(float(x/max(map(abs,v))) for x in v))
        except OverflowError:gap=math.copysign(math.inf,1 if sign>0 else -1)
        gaps.append(gap)
    return dict(K=K,t=t,normal=n,direction=d,section=s,omega=omega,primary=side,visibility=vis,incidence=incidence,edge_on=(N[2]==0,N[1]==0),within=within,gaps=gaps)

def svg(P,N,A,B):
    g=geometry(P,N,A,B);d=g['direction'];s=g['section'];n=g['normal'];K=g['K'];w=unit(cross(n,s))
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 680" role="img" aria-label="Intersection of a line and plane with visibility">','<rect width="1000" height="680" fill="white"/>','<g font-family="DejaVu Sans, sans-serif" font-size="14" fill="#233445">']
    def num(x):return f'{x:.6f}'.rstrip('0').rstrip('.') or '0'
    def val(x):return f'{x:.5g}'.replace('-','−')
    def line(a,b,c=INK,sw=1.5,dash='',id=''):
        out.append(f'<line id="{id}" x1="{num(a[0])}" y1="{num(a[1])}" x2="{num(b[0])}" y2="{num(b[1])}" stroke="{c}" stroke-width="{sw}"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>')
    def text(x,y,t,c=INK,fs=14,b=False):out.append(f'<text x="{num(x)}" y="{num(y)}" fill="{c}" font-size="{fs}" font-weight="{"bold" if b else "normal"}">{t}</text>')
    def circle(p,c,r=3):out.append(f'<circle cx="{num(p[0])}" cy="{num(p[1])}" r="{r}" stroke="{c}" stroke-width="1.5" fill="white"/>')
    text(24,33,'Пересечение прямой с плоскостью',INK,24,True)
    text(24,58,'K ('+'; '.join(map(val,K))+')   ·   t = '+val(g['t'])+('   ·   внутри AB' if g['within'] else '   ·   на продолжении AB'),GUIDE,13)
    line((24,74),(976,74),'#dbe3eb',1,id='header');line((610,88),(610,607),'#dbe3eb',1,id='divider')
    # K-centered local coordinates; same isotropic scale on both views.
    # Patch is a symbolic piece of an infinite plane, not a finite occluder.
    for i,axis in ((1,2),(0,1)):
        oy=218 if i==1 else 475;ox=315;sc=77;sign=-1 if i==1 else 1
        def proj(q):return (ox-sc*q[0],oy+sign*sc*q[axis])
        def pl(a,b,c,sw,dash,id):line(proj(a),proj(b),c,sw,dash,id)
        text(24,oy-110,'Π'+('₂' if i else '₁')+' · '+('фронтальная' if i else 'горизонтальная'),INK,15,True)
        patch=[add(mul(s,u),mul(w,v)) for u,v in ((-1.25,-.85),(1.25,-.85),(1.25,.85),(-1.25,.85))]
        out.append('<polygon points="'+' '.join(num(x)+','+num(y) for x,y in map(proj,patch))+'" fill="#e5eef5" stroke="#9ab1c3" stroke-width="1.1"/>')
        # Shared projector; drawn between views after both panels.
        pl(mul(s,-1.25),mul(s,1.25),BLUE,3 if i==g['primary'] else 2,'','section-'+str(i))
        for j,sgn in enumerate((-1,1)):
            pl((0,0,0),mul(d,1.45*sgn),RUST,2.4,'' if g['visibility'][i][j] else '6 4',f'line-{i}-{j}')
        if math.hypot(d[0],d[axis])>.08:
            for j,sgn in enumerate((-1,1)):
                x,y=proj(mul(d,1.45*sgn));dx,dy=x-ox,y-oy
                text(x+(7 if dx>=0 else -35),y+(15 if dy>=0 else -7),('−d','+d')[j],RUST,11)
        else:text(380,oy+25,'ℓ – точечная проекция' if not (d[0] or d[axis]) else 'ℓ – почти точечная проекция',RUST,12)
        # Put K in the clearest nearby sector without moving the marker.
        directions=[(proj(q)[0]-ox,proj(q)[1]-oy) for q in (d,s)]+[(0,1)]
        def clearance(p):
            x,y=p;return min(abs((x+10)*v-(y-5)*u)/math.hypot(u,v) for u,v in directions if u or v)
        lx,ly=max(((x,y) for x in (-40,-29,9,20) for y in (-25,-14,19,30)),key=clearance)
        circle(proj((0,0,0)),GREEN,4);text(ox+lx,oy+ly,'K'+('₂' if i else '₁'),GREEN,14,True)
        text(24,oy+115,'Ω: проецирующая плоскость' if i==g['primary'] else 'm: линия сечения Σ и Ω',BLUE,12)
    line((315,222),(315,471),GUIDE,.9,'3 5','projector-K')
    text(634,110,'01   Вспомогательная плоскость',BLUE,16,True)
    text(634,136,'Ω содержит прямую ℓ и перпендикулярна')
    text(634,157,'Π'+('₁' if g['primary']==0 else '₂')+'. Здесь m и ℓ имеют общий след Ω.')
    text(634,205,'02   Линия сечения',BLUE,16,True)
    text(634,231,'m = Σ ∩ Ω; K лежит на m и ℓ.')
    text(634,252,'На другом виде определяется пересечение.')
    text(634,300,'03   Видимость относительно Σ',BLUE,16,True)
    for i,ax in enumerate((2,1)):
        y=330+100*i;name='Π'+('₁' if i==0 else '₂');component='z' if i==0 else 'y'
        text(634,y,name+' · сравнение '+component,INK,14,True)
        if g['edge_on'][i]:text(634,y+25,'Плоскость видна с ребра: скрытия нет.',GUIDE,12);continue
        # A point on the + half and its competitor on plane at same projection.
        ahead=g['visibility'][i][1];text(634,y+25,'На стороне +d: '+component+'ℓ '+('больше' if ahead else 'меньше')+' '+component+'Σ.',GUIDE,13)
        text(634,y+46,'На стороне −d: наоборот. Смена в K.',GUIDE,13)
        gap=g['gaps'][i];text(634,y+66,'Разность при K + d: '+component+'ℓ − '+component+'Σ = '+(val(gap) if math.isfinite(gap) else 'вне диапазона'),GUIDE,12)
    text(634,560,'|n · d| = '+val(g['incidence']),GUIDE,13)
    if g['incidence']<.01:text(634,582,'Почти параллельно: K чувствительна к вводу.',RUST,12)
    line((24,610),(976,610),'#dbe3eb',1,id='footer')
    line((24,633),(54,633),RUST,2.4,id='legend-visible');text(62,638,'ℓ видимая',RUST,13)
    line((220,633),(250,633),RUST,2.4,'6 4','legend-hidden');text(258,638,'ℓ скрытая',RUST,13)
    line((418,633),(448,633),BLUE,2.4,id='legend-section');text(456,638,'m сечение',BLUE,13)
    text(24,663,'Виды вокруг K, общий масштаб. Показаны условные отрезки ℓ и Σ; видимость относительно бесконечной плоскости.',GUIDE,12)
    out.append('</g></svg>');return '\n'.join(out)+'\n'

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('coords',nargs=12,type=float);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.write_text(svg(*(a.coords[i:i+3] for i in range(0,12,3))),encoding='utf-8')
