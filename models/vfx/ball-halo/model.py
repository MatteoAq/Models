"""Bounded screen-space particle halo, independent of AxiomFall."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image


def budget(radius, visible):
    n = max(1, visible)
    return max(radius+2, min(radius*3.1, math.sqrt(140000/n)/2)), max(16, 85/(1+.0015*max(0,n-32)))/255


def render(scene, balls, radius=4., strength=1., protect=None):
    """balls: iterable of (x,y,R,G,B); coordinates in pixel-edge space.
    Return RGB composite, float32 RGB halo layer (before cores), core coverage.
    Overlapping cores have deterministic lexicographic painter order.
    """
    if not isinstance(scene,np.ndarray) or scene.dtype!=np.uint8 or scene.ndim!=3 or scene.shape[2]!=3 or min(scene.shape[:2])<1:
        raise ValueError('scene must be nonempty uint8 RGB')
    if not math.isfinite(radius) or not 1.5<=radius<=7.5 or not math.isfinite(strength) or not 0<=strength<=2:
        raise ValueError('radius 1.5..7.5; strength 0..2')
    h,w=scene.shape[:2]
    if protect is not None and (not isinstance(protect,np.ndarray) or protect.dtype!=np.bool_ or protect.shape!=(h,w)):
        raise ValueError('protect must be bool HxW')
    visible=[]; margin=radius*3.1+2
    for ball in balls:
        x,y,*rgb=ball
        if not math.isfinite(x) or not math.isfinite(y) or len(rgb)!=3 or any(not isinstance(c,(int,np.integer)) or not 0<=c<=255 for c in rgb):
            raise ValueError('finite x,y and integer RGB required')
        if -margin<=x<w+margin and -margin<=y<h+margin:
            visible.append((x,y,*rgb))
    visible.sort(); R,a=budget(radius,len(visible))
    flux=np.zeros(scene.shape,np.float32); coverage=np.zeros((h,w),np.float32)
    def patch(x,y,r):
        l=max(0,math.floor(x-r-1)); t=max(0,math.floor(y-r-1))
        u=min(w,math.ceil(x+r+1)); b=min(h,math.ceil(y+r+1))
        if l>=u or t>=b:return None
        yy,xx=np.ogrid[t:b,l:u]
        return (slice(t,b),slice(l,u)), (xx+.5-x)**2+(yy+.5-y)**2
    for x,y,*rgb in visible:
        p=patch(x,y,R)
        if p is None:continue
        sl,d2=p; f=np.maximum(0,1-d2/(R*R))**2
        flux[sl]+= (f[...,None]*np.asarray(rgb,np.float32)*(a*strength/255)).astype(np.float32)
    # Screen-like headroom compression, no order-dependent darkening on bright ore.
    base=scene.astype(np.float32); delta=(255-base)*(-np.expm1(-flux))
    if protect is not None:delta[protect]=0
    result=base+delta
    for x,y,*rgb in visible:
        p=patch(x,y,radius)
        if p is None:continue
        sl,d2=p; c=np.clip((radius*radius-d2)/(2*radius)+.5,0,1).astype(np.float32)
        if protect is not None:c[protect[sl]]=0
        result[sl]=result[sl]*(1-c[...,None])+np.asarray(rgb,np.float32)*c[...,None]
        coverage[sl]=1-(1-coverage[sl])*(1-c)
    return np.clip(np.rint(result),0,255).astype(np.uint8),delta,coverage


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('scene',type=Path);p.add_argument('balls',type=Path)
    p.add_argument('--radius',type=float,default=4);p.add_argument('--strength',type=float,default=1)
    p.add_argument('--protect',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--light',type=Path)
    a=p.parse_args();s=np.array(Image.open(a.scene).convert('RGB'));b=json.loads(a.balls.read_text())
    m=np.array(Image.open(a.protect).convert('L'))>=128 if a.protect else None
    result,delta,_=render(s,b,a.radius,a.strength,m);Image.fromarray(result).save(a.out)
    if a.light:np.save(a.light,delta,allow_pickle=False)


if __name__=='__main__':main()
