"""Independent SVG of a point and its three orthogonal projections."""
import argparse
import math
from pathlib import Path
import re
from xml.sax.saxutils import escape

W,H=920,480
INK='#233445'
GUIDE='#8092a4'
COLORS=('#156eae','#a54926','#287758')
PLANE=('#d7eaf6','#fae6da','#dceee4')
SUBS='₁₂₃'


def geometry(x,y,z):
    p=tuple(float(v) for v in (x,y,z))
    if not all(math.isfinite(v) and abs(v)<=1e6 for v in p):
        raise ValueError('coordinates must be finite and within ±1e6')
    x,y,z=p
    return {'point':p,'planes':((x,y,0.),(x,0.,z),(0.,y,z)),
            'epure':((-x,y),(-x,-z),(y,-z))}


def svg(x,y,z,name='A'):
    if not isinstance(name,str) or not re.fullmatch('[A-Z]',name):
        raise ValueError('name must be one uppercase Latin letter')
    g=geometry(x,y,z);x,y,z=g['point'];m=max(1.,abs(x),abs(y),abs(z))
    def n(v):return format(0. if abs(v)<5e-8 else v,'.5f').rstrip('0').rstrip('.') or '0'
    def f(v):return format(v,'.8g').replace('-','−')
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Point {name}: three projections">',
         '<rect width="920" height="480" fill="white"/>',
         '<g font-family="DejaVu Sans, sans-serif" font-size="14" fill="#233445">']
    def line(a,b,color=GUIDE,w=1.15,dash='',arrow=False):
        if math.dist(a,b)<1e-7:return
        d=f' stroke-dasharray="{dash}"' if dash else ''
        out.append(f'<path d="M{n(a[0])} {n(a[1])}L{n(b[0])} {n(b[1])}" fill="none" stroke="{color}" stroke-width="{w}"{d}/>')
        if arrow:
            dx,dy=(b[0]-a[0],b[1]-a[1]);l=math.hypot(dx,dy);u,v=dx/l,dy/l
            poly([b,(b[0]-8*u+3.3*v,b[1]-8*v-3.3*u),(b[0]-8*u-3.3*v,b[1]-8*v+3.3*u)],color,color,0)
    def poly(pts,fill,stroke,w=1,opacity=1):
        out.append(f'<polygon points="'+ ' '.join(n(a)+','+n(b) for a,b in pts)+f'" fill="{fill}" stroke="{stroke}" stroke-width="{w}" opacity="{opacity}"/>')
    def text(p,s,color=INK,size=14,weight='normal'):
        out.append(f'<text x="{n(p[0])}" y="{n(p[1])}" font-size="{size}" font-weight="{weight}" fill="{color}">{escape(s)}</text>')
    def dot(p,color,r=3.3):
        out.append(f'<circle cx="{n(p[0])}" cy="{n(p[1])}" r="{r}" fill="white" stroke="{color}" stroke-width="1.7"/>')
    def labels(items,bounds,obstacles):
        # Merge only exact (within numerical drawing precision) screen coincidences.
        groups={}
        for p,s,c in items:groups.setdefault(tuple(round(v,5) for v in p),[]).append((s,c))
        used=list(obstacles)
        for p,values in groups.items():
            s=' / '.join(v[0] for v in values);c=values[0][1] if len(values)==1 else INK
            ww=max(15,9*len(s)+5);hh=20
            # Prefer short offsets, then use a thin leader; never move the point.
            found=None
            for gap in (7,15,24,36,52,70,95,120,145):
                for dx,dy in ((gap,-hh-gap),(gap,gap),(-ww-gap,-hh-gap),(-ww-gap,gap),(gap,-hh/2),(-ww-gap,-hh/2),(-ww/2,-hh-gap),(-ww/2,gap)):
                    box=(p[0]+dx,p[1]+dy,p[0]+dx+ww,p[1]+dy+hh)
                    if box[0]<bounds[0] or box[1]<bounds[1] or box[2]>bounds[2] or box[3]>bounds[3]:continue
                    if any(box[0]<q[2]+2 and box[2]>q[0]-2 and box[1]<q[3]+2 and box[3]>q[1]-2 for q in used):continue
                    found=box;break
                if found:break
            if not found:raise ValueError('label layout exceeded bounds')
            used.append(found);a,b,cx,cy=found
            near=(min(max(p[0],a),cx),min(max(p[1],b),cy))
            if math.dist(p,near)>12:line(p,near,GUIDE,.7)
            out.append(f'<rect x="{n(a)}" y="{n(b)}" width="{n(ww)}" height="20" fill="white" fill-opacity="0.92"/>')
            text((a+2,b+15),s,c,14,'bold')
    text((28,32),f'{name} ({f(x)}; {f(y)}; {f(z)})',INK,23,'bold')
    text((28,57),'Точка в системе трёх плоскостей проекций',GUIDE,14)
    text((28,92),'Комплексный чертёж',INK,17,'bold');text((488,92),'Наглядное изображение',INK,17,'bold')
    line((460,85),(460,414),'#dbe3eb',1)
    O=(230,260);k=112/m
    def ep(p):return (O[0]+p[0]*k,O[1]+p[1]*k)
    p1,p2,p3=map(ep,g['epure'])
    # The 45-degree miter transfers signed y between unfolded axes.
    Q=ep((y,y)); line(p1,p2);line(p2,p3)
    if y:
        line(p1,Q,GUIDE,1,'4 3');line(Q,p3,GUIDE,1,'4 3')
        line(O,ep((math.copysign(abs(y)+m*.08,y),math.copysign(abs(y)+m*.08,y))),'#a6b6c3',.9,'3 4')
    line(O,(50,260),INK,1.4,arrow=True)
    line(O,(410,260),INK,1.4,arrow=True)
    line(O,(230,117),INK,1.4,arrow=True)
    line(O,(230,406),INK,1.4,arrow=True)
    axis=[((50,260),'x',INK),((410,260),'y₃',INK),((230,117),'z',INK),((230,406),'y₁',INK), (O,'O',INK)]
    for p,c in zip((p1,p2,p3),COLORS):dot(p,c)
    pts=[p1,p2,p3]
    labels(axis+[(p,name+s,c) for p,s,c in zip(pts,SUBS,COLORS)],(12,101,448,430),[(p[0]-4,p[1]-4,p[0]+4,p[1]+4) for p in pts+[O]])
    # Spatial view: same point and orthogonal feet, oblique projection only.
    S=(690,260);a=90/m
    def ax(p):
        u,v,w=p;return (S[0]+a*.78*(v-u),S[1]+a*(.44*(u+v)-w))
    # Finite translucent plane patches in the point's signed octant.
    L=[math.copysign(1.16*m,v if v else 1.) for v in (x,y,z)]
    for i,(j,k2) in enumerate(((0,1),(0,2),(1,2))):
        v=[0.,0.,0.];v[j]=L[j];w=v.copy();w[k2]=L[k2];q=[0.,0.,0.];q[k2]=L[k2]
        poly([S,ax(v),ax(w),ax(q)],PLANE[i],COLORS[i],.8,.56)
    apts=list(map(ax,g['planes']));P=ax(g['point'])
    for p,c in zip(apts,COLORS):line(P,p,c,1.45,'5 3')
    tips=[]
    for i,s in enumerate('xyz'):
        v=[0.,0.,0.];v[i]=1.45*m;tip=ax(v);v[i]*=-1;neg=ax(v)
        line(neg,S,GUIDE,.9,'4 4');line(S,tip,INK,1.4,arrow=True);tips.append((tip,s,INK))
    for p,c in zip(apts,COLORS):dot(p,c)
    dot(P,INK,4.2)
    labels(tips+[(S,'O',INK)]+[(p,name+s,c) for p,s,c in zip(apts,SUBS,COLORS)]+[(P,name,INK)],(476,101,908,430),[(p[0]-4,p[1]-4,p[0]+4,p[1]+4) for p in apts+[P,S]])
    for i,s in enumerate(('Π₁ · горизонтальная','Π₂ · фронтальная','Π₃ · профильная')):
        u=28+302*i;line((u,453),(u+19,453),COLORS[i],2.5);text((u+26,458),s,COLORS[i],13)
    text((28,474),'Общая отметка (/) – совпадение на изображении. Плоскости условно прозрачны.',GUIDE,11)
    out.append('</g></svg>');return '\n'.join(out)+'\n'


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('xyz',nargs=3,type=float);p.add_argument('--name',default='A');p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.write_text(svg(*a.xyz,name=a.name),encoding='utf-8')
