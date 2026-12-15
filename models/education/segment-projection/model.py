"""Two-plane segment projection and two true-length triangle constructions."""
import argparse
import math
from pathlib import Path

INK='#233445'; GUIDE='#8596a7'; BLUE='#156eae'; RUST='#a54926'; GREEN='#287758'


def geometry(A,B):
    A,B=tuple(map(float,A)),tuple(map(float,B))
    if len(A)!=3 or len(B)!=3 or not all(math.isfinite(v) and abs(v)<=1e6 for v in A+B):
        raise ValueError('two triples of finite coordinates within ±1e6 required')
    dx,dy,dz=(b-a for a,b in zip(A,B)); L=math.hypot(dx,dy,dz)
    if not L:raise ValueError('coincident endpoints: inclination undefined')
    h,f=math.hypot(dx,dy),math.hypot(dx,dz)
    return dict(A=A,B=B,delta=(dx,dy,dz),length=L,
        epure=tuple(((-x,y),(-x,-z)) for x,y,z in (A,B)),
        triangles=((h,abs(dz)),(f,abs(dy))),
        angles=(math.degrees(math.atan2(abs(dz),h)),math.degrees(math.atan2(abs(dy),f))))


def svg(A,B):
    g=geometry(A,B); L=g['length']; a,b=g['A'],g['B']
    def n(v):return f'{v:.6f}'.rstrip('0').rstrip('.') or '0'
    def val(v):return f'{v:.6g}'.replace('-', '−')
    out=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 520" role="img" aria-label="Segment projections and true length">','<rect width="960" height="520" fill="white"/>','<g font-family="DejaVu Sans, sans-serif" font-size="14" fill="#233445">']
    def line(p,q,c=INK,w=1.5,d='',id=''):
        out.append(f'<line id="{id}" x1="{n(p[0])}" y1="{n(p[1])}" x2="{n(q[0])}" y2="{n(q[1])}" stroke="{c}" stroke-width="{w}"'+(f' stroke-dasharray="{d}"' if d else '')+'/>')
    def txt(x,y,s,c=INK,size=14,weight='normal'):
        out.append(f'<text x="{n(x)}" y="{n(y)}" fill="{c}" font-size="{size}" font-weight="{weight}">{s}</text>')
    def dot(p,c,id):
        out.append(f'<circle id="{id}" cx="{n(p[0])}" cy="{n(p[1])}" r="3" stroke="{c}" stroke-width="1.7" fill="white"/>')
    txt(24,30,'Отрезок AB · натуральная величина',INK,23,'bold')
    txt(24,54,'A ('+'; '.join(map(val,a))+')',GUIDE,13);txt(480,54,'B ('+'; '.join(map(val,b))+')',GUIDE,13)
    line((24,68),(936,68),'#dbe3eb',1,id='header');line((460,82),(460,487),'#dbe3eb',1,id='divider')
    txt(24,96,'Комплексный чертёж',INK,17,'bold');txt(484,96,'Метод прямоугольного треугольника',INK,17,'bold')
    O=(230,289);m=max(abs(v) for v in a+b) or 1.;k=145
    def ep(p):return (O[0]+(p[0]/m)*k,O[1]+(p[1]/m)*k)
    p,q=tuple(tuple(map(ep,s)) for s in g['epure'])
    line((34,O[1]),(426,O[1]),INK,1.3,id='axis-x');line((O[0],125),(O[0],454),GUIDE,.8,'3 4','axis-z-y')
    txt(35,O[1]-8,'x₁₂',INK,13);txt(35,128,'Π₂',RUST,15,'bold');txt(35,455,'Π₁',BLUE,15,'bold');txt(O[0]+6,128,'z',GUIDE,12);txt(O[0]+6,454,'y',GUIDE,12)
    for i,(r,s) in enumerate((p,q)):
        line(r,s,GUIDE,1,'4 4',f'projector-{i}')
    for i,c in enumerate((BLUE,RUST)):line(p[i],q[i],c,2.4,id=f'projection-{i+1}')
    groups={}
    for name,pair in (('A',p),('B',q)):
        for i,c in enumerate((BLUE,RUST)):
            r=pair[i];dot(r,c,name+str(i+1));groups.setdefault(tuple(round(v,5) for v in r),[]).append((name+'₁₂'[i],c))
    used=[(25,107,75,139),(25,267,75,289),(25,437,75,466),(O[0]+3,113,O[0]+25,133),(O[0]+3,438,O[0]+25,460)]
    points=list(groups)
    for r,items in groups.items():
        s=' / '.join(v[0] for v in items);c=items[0][1] if len(items)==1 else INK;w=8*len(s)+5
        for d in (7,14,24,36,55,80,120):
            options=[(d,-17-d),(d,d),(-w-d,-17-d),(-w-d,d),(d,-8),(-w-d,-8)]
            boxes=[(r[0]+x,r[1]+y,r[0]+x+w,r[1]+y+18) for x,y in options]
            good=[b for b in boxes if b[0]>=24 and b[1]>=108 and b[2]<=444 and b[3]<=470 and not any(b[0]<e[2]+2 and b[2]>e[0]-2 and b[1]<e[3]+2 and b[3]>e[1]-2 for e in used+[(x-5,y-5,x+5,y+5) for x,y in points])]
            if good:break
        if not good:raise ValueError('label layout exceeded bounds')
        box=good[0];used.append(box);x,y=box[:2]
        if math.dist(r,(x+w/2,y+9))>27:line(r,(min(max(r[0],x),x+w),min(max(r[1],y),y+18)),GUIDE,.7,id='leader-'+str(len(used)))
        out.append(f'<rect x="{n(x)}" y="{n(y)}" width="{w}" height="18" fill="white" fill-opacity=".94"/>');txt(x+2,y+14,s,c,13,'bold')
    # Triangles share a scale; they are rotated copies of the projection legs.
    for i,((base,leg),ang,c) in enumerate(zip(g['triangles'],g['angles'],(BLUE,RUST))):
        y=260+i*190; x=500; u=128*(base/L);v=128*(leg/L)
        P=(x,y);Q=(x+u,y);R=(x+u,y-v)
        sub='₁₂'[i];sym='αβ'[i];diff='zy'[i];title=('Горизонтальная','Фронтальная')[i]
        txt(484,120+i*190,title+' Π'+sub,c,15,'bold')
        if u>0 and v>0:out.append(f'<polygon points="{n(x)},{y} {n(x+u)},{y} {n(x+u)},{n(y-v)}" fill="{c}" fill-opacity=".07"/>')
        line(P,Q,c,2,id=f'base-{i}');line(Q,R,GUIDE,1.4,'4 3',f'leg-{i}');line(P,R,GREEN,2.2,id=f'true-{i}')
        if min(u,v)>=5:
            h=min(9,u/3,v/3);line((Q[0]-h,y),(Q[0]-h,y-h),INK,.9,id=f'right-a-{i}');line((Q[0]-h,y-h),(Q[0],y-h),INK,.9,id=f'right-b-{i}')
        if min(u,v)>=5:
            rad=min(26,u*.55,v*.85);end=(x+rad*math.cos(math.radians(ang)),y-rad*math.sin(math.radians(ang)))
            out.append(f'<path d="M{n(x+rad)} {y} A{n(rad)} {n(rad)} 0 0 0 {n(end[0])} {n(end[1])}" fill="none" stroke="{c}" stroke-width="1.2"/>')
        dot(P,c,f'angle-{i}');dot(R,GREEN,f'aux-{i}')
        if u<5 or v<5:txt(484,y+21,'Предельный случай' if min(base,leg)==0 else 'Тонкий треугольник',GUIDE,11)
        else:
            names=(('B₁','A₁','A₀'),('A₂','B₂','B₀'))[i]
            if u>=32 and v>=18:
                txt(x-5,y+20,names[0],c,12);txt(x+u-7,y+20,names[1],c,12);txt(x+u+7,y-v-3,names[2],GREEN,12)
            else:txt(x,y+21,'A'+sub+'B'+sub,c,12)
        txt(682,y-101,'A'+sub+'B'+sub+' = '+val(base),c,14)
        txt(682,y-75,'|Δ'+diff+'| = '+val(leg),GUIDE,14)
        txt(682,y-49,'AB = '+val(L),GREEN,16,'bold')
        txt(682,y-23,sym+' = '+val(ang)+'°',c,16,'bold')
    txt(24,488,'Знаки координат определяют сторону от оси x₁₂.',GUIDE,11)
    txt(24,503,'/ – совпадение маркеров на чертеже.',GUIDE,11)
    txt(484,495,'Треугольники в общем масштабе, отдельно от эпюра.',GUIDE,11)
    out.append('</g></svg>');return '\n'.join(out)+'\n'


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('coords',nargs=6,type=float);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.write_text(svg(a.coords[:3],a.coords[3:]),encoding='utf-8')
