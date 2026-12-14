"""R012 v2: adaptive integral covered controls and chamfered apertures on R011 shell.
Coordinates mm in rear view; all outputs use the same R011 metre/Z-up convention.
"""
import argparse
import math
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
import importlib.util

spec=importlib.util.spec_from_file_location('r012_case',Path(__file__).parent.parent/'phone-case/model_v2.py')
case=importlib.util.module_from_spec(spec);spec.loader.exec_module(case)
PRESETS=case.PRESETS;MATERIALS=case.MATERIALS

@dataclass(frozen=True)
class Detail:
    side:str
    name:str
    center:float
    width:float
    height:float
    radius:float
    kind:str='hole'

# Rear-view positions derived from the accepted R001/R004 button/port geometry.
# Grouped acoustic apertures leave webs between USB and speaker openings.
DETAILS={
 'iphone-15':(
    Detail('left','power',20.43,19.5,3.8,1.15,'button'),
    Detail('right','volume up',27.53,12.6,3.8,1.15,'button'),
    Detail('right','volume down',13.33,12.6,3.8,1.15,'button'),
    Detail('right','mute',40.97,8.0,3.5,1.3),
    Detail('bottom','USB-C',0,12.6,4.0,1.5),
    Detail('bottom','microphone',-13.7,7.3,2.4,1.05),
    Detail('bottom','speaker',16.7,12.3,2.4,1.05)),
 'iphone-15-plus':(
    Detail('left','power',27.955,19.5,3.8,1.15,'button'),
    Detail('right','volume up',35.055,12.6,3.8,1.15,'button'),
    Detail('right','volume down',20.855,12.6,3.8,1.15,'button'),
    Detail('right','mute',48.505,8.0,3.5,1.3),
    Detail('bottom','USB-C',0,12.6,4.0,1.5),
    Detail('bottom','speaker',-17.1,14.1,2.4,1.05),
    Detail('bottom','microphone',14.7,9.8,2.4,1.05))}

class Walls:
    """Replace only planar central bands; all other loft faces remain R011.
    Hole tunnels and integral button crowns share exact ring vertices with panels.
    """
    def __init__(self,details,wall,dense=False):
        self.dense=dense
        self.details=details;self.bevel=min(.20,wall*.15);self.relief=min(.24,wall*.19)
        self.rise=.55;self.seen=set()
    def ring(self,d,delta):
        # Per-detail chord error; constant angular lattice across the loft.
        r=d.radius+self.bevel
        n=32 if self.dense else max(4,math.ceil(math.pi/(4*math.acos(1-.006/r))))
        return case.base.outline(d.width+2*delta,d.height+2*delta,d.radius+delta,n)+[d.center,0]
    def xyz(self,q,side,s,w,h):
        u,z=q
        if side=='bottom':return [u,-h/2-s,z]
        if side=='left':return [-w/2-s,u,z]
        if side=='right':return [w/2+s,u,z]
        raise ValueError(side)
    def sign(self,side,outer):return (side!='left')==outer
    def entries(self,side):return [d for d in self.details if d.side==side]
    def panel(self,kind,a,b,z0,z1,s,w,h):
        side=None
        if abs(a[1]+h/2+s)<1e-8 and abs(b[1]+h/2+s)<1e-8:side='bottom';u,v=a[0],b[0]
        elif abs(a[0]+w/2+s)<1e-8 and abs(b[0]+w/2+s)<1e-8:side='left';u,v=a[1],b[1]
        elif abs(a[0]-w/2-s)<1e-8 and abs(b[0]-w/2-s)<1e-8:side='right';u,v=a[1],b[1]
        if side is None or not self.entries(side):return None
        self.seen.add((side,kind));outer=kind=='outer';holes=[]
        panel=Polygon([(u,z0),(v,z0),(v,z1),(u,z1)])
        for d in self.entries(side):
            # Buttons have a raised outer crown and a small blind inner relief.
            q=self.ring(d,self.bevel if d.kind=='hole' else (0 if outer else -.22));p=Polygon(q)
            if not panel.contains(p) or any(p.distance(Polygon(r))<.25 for r in holes):raise ValueError('detail too close to panel edge or neighbour: '+d.name)
            holes.append(q)
        patch=Polygon(panel.exterior.coords,holes)
        return self.cap(patch,side,s,w,h,self.sign(side,outer))
    def cap(self,p,side,s,w,h,ccw):
        out=[]
        for t in shapely.constrained_delaunay_triangles(orient(p,1)).geoms:
            q=np.asarray(orient(t,1).exterior.coords)[:3]
            out.append([self.xyz(v,side,s,w,h) for v in (q if ccw else q[::-1])])
        return out
    def loft(self,d,levels,w,h,ccw):
        out=[]
        for (s0,r0),(s1,r1) in zip(levels,levels[1:]):
            a=self.ring(d,r0);b=self.ring(d,r1)
            if not ccw:a=a[::-1];b=b[::-1]
            for k in range(len(a)):
                j=(k+1)%len(a);q=[self.xyz(v,d.side,s,w,h) for v,s in [(a[k],s0),(a[j],s0),(b[j],s1),(b[k],s1)]]
                out.extend([[q[0],q[1],q[2]],[q[0],q[2],q[3]]])
        return out
    def connect(self,o,i,w,h):
        if self.seen!={(d.side,k) for d in self.details for k in ('outer','inner')}:raise ValueError('missing side panel')
        out=[];b=self.bevel
        for d in self.details:
            ccw=self.sign(d.side,True)
            if d.kind=='hole':out+=self.loft(d,[(o,b),(o-b,0),(i+b,0),(i,b)],w,h,ccw)
            else:
                # Tangent-ended cosine crown and relief: smoother optical transitions
                # at the wall and cap without increasing the outer envelope.
                levels=[(o+self.rise*(.5-.5*math.cos(math.pi*t/6)),-.43*t/6) for t in range(7)]
                out+=self.loft(d,levels,w,h,ccw);out+=self.cap(Polygon(self.ring(d,-.43)),d.side,o+self.rise,w,h,ccw)
                levels=[(i+self.relief*(.5-.5*math.cos(math.pi*t/4)),-.22-.18*t/4) for t in range(5)]
                out+=self.loft(d,levels,w,h,not ccw);out+=self.cap(Polygon(self.ring(d,-.40)),d.side,i+self.relief,w,h,not ccw)
        return out

def builder(profile,kw):
    name=next((k for k,p in PRESETS.items() if p==profile),None)
    if name is None:raise ValueError('unsupported control profile')
    return Walls(DETAILS[name],kw.get('wall',1.5),kw.get('dense',False))

def shell(profile=PRESETS['iphone-15'],**kw):return case.shell(profile,wall_builder=builder(profile,kw),**kw)
def build(profile=PRESETS['iphone-15'],finish='clear',**kw):return case.build(profile,finish,wall_builder=builder(profile,kw),**kw)
def export(profile=PRESETS['iphone-15'],finish='clear',**kw):return case.export(profile,finish,wall_builder=builder(profile,kw),**kw)

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--profile',choices=PRESETS,default='iphone-15');a.add_argument('--finish',choices=MATERIALS,default='clear');a.add_argument('--phone',action='store_true');a.add_argument('--phone-color',choices=case.base.COLORS,default='blue');a.add_argument('--screen',choices=['on','off'],default='on');a.add_argument('--out',type=Path,required=True)
    for n,v in [('wall',1.5),('back',1.45),('clearance',.65),('lip',1.05)]:a.add_argument('--'+n,type=float,default=v)
    a.add_argument('--dense',action='store_true');p=a.parse_args();p.out.parent.mkdir(parents=True,exist_ok=True);p.out.write_bytes(export(PRESETS[p.profile],p.finish,phone=p.phone,phone_color=p.phone_color,screen=p.screen,wall=p.wall,back=p.back,clearance=p.clearance,lip=p.lip,dense=p.dense))
