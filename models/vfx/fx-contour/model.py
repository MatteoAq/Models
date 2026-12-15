"""Independent outlined ring/polyline VFX; no game state or external art."""
import argparse
import math
from pathlib import Path
import re
import numpy as np
from PIL import Image


def _color(value):
    if not isinstance(value, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', value):
        raise ValueError('color must be #RRGGBB')
    return tuple(int(value[i:i+2],16) for i in (1,3,5))


def _validate(size, kind, points, radius, width, border, opacity, color, backing):
    if len(size)!=2 or any(type(v) is not int or not 1<=v<=4096 for v in size):
        raise ValueError('size must be two integers in 1..4096')
    if kind not in ('ring','line'):
        raise ValueError('kind must be ring or line')
    p=np.asarray(points,dtype=np.float64)
    if p.ndim!=2 or p.shape[1]!=2 or not (1<=len(p)<=256) or not np.isfinite(p).all() or np.max(np.abs(p))>1e6:
        raise ValueError('invalid points')
    if (kind=='ring' and len(p)!=1) or (kind=='line' and len(p)<2):
        raise ValueError('ring needs one center; line needs at least two points')
    if not all(math.isfinite(v) for v in (radius,width,border,opacity)) or not 0.5<=width<=32 or not 0<=border<=16 or not 0<=opacity<=1:
        raise ValueError('invalid stroke parameters')
    if kind=='ring' and not width/2+border<radius<=1e5:
        raise ValueError('ring radius must exceed half-width plus border')
    return p,_color(color),_color(backing)


def render(size, kind, points, *, radius=20., width=1.5, border=1.05, opacity=.85, color='#65dfff', backing='#10171c', samples=8):
    """Straight-alpha RGBA, integer viewport; union of round-capped segments.

    Supersample coverage on a clipped ROI, then composite the two strokes
    once per pixel. Opacity is applied to the combined group, not each join.
    """
    p,col,back=_validate(size,kind,points,radius,width,border,opacity,color,backing)
    if type(samples) is not int or samples not in (2,4,8,16):
        raise ValueError('samples must be 2, 4, 8 or 16')
    w,h=size; out=np.zeros((h,w,4),np.uint8)
    if opacity==0:return out
    extent=width/2+border+(radius if kind=='ring' else 0)+1
    lo=np.maximum(0,np.floor(p.min(axis=0)-extent).astype(int))
    hi=np.minimum([w,h],np.ceil(p.max(axis=0)+extent).astype(int))
    x0,y0=lo; x1,y1=hi
    if x0>=x1 or y0>=y1:return out
    # Process bounded row blocks rather than allocating a supersampled frame.
    offs=(np.arange(samples)+.5)/samples
    xx=(np.arange(x0,x1)[:,None]+offs).reshape(1,-1)
    block=max(1,min(32,262144//max(1,(x1-x0)*samples*samples)))
    for ya in range(y0,y1,block):
        yb=min(y1,ya+block)
        yy=(np.arange(ya,yb)[:,None]+offs).reshape(-1,1)
        if kind=='ring':
            d=np.abs(np.hypot(xx-p[0,0],yy-p[0,1])-radius)
        else:
            d=np.full((len(yy),xx.shape[1]),np.inf)
            for a,b in zip(p[:-1],p[1:]):
                v=b-a; den=float(v@v)
                t=np.clip(((xx-a[0])*v[0]+(yy-a[1])*v[1])/den,0,1) if den else 0
                np.minimum(d,np.hypot(xx-a[0]-t*v[0],yy-a[1]-t*v[1]),out=d)
        def coverage(limit):
            return (d<=limit).reshape(yb-ya,samples,x1-x0,samples).mean(axis=(1,3))
        c=coverage(width/2); b=coverage(width/2+border)
        # Disjoint subsample masks: opaque color over an opaque backing.
        # Group opacity preserves the same brightness at all joins.
        rgb=c[...,None]*np.array(col)+(b-c)[...,None]*np.array(back)
        rgb=np.divide(rgb,b[...,None],out=np.zeros_like(rgb),where=b[...,None]>0)
        a=np.rint(255*opacity*b).astype(np.uint8)
        out[ya:yb,x0:x1,:3]=np.where(a[...,None]>0,np.rint(rgb),0).astype(np.uint8)
        out[ya:yb,x0:x1,3]=a
    return out


def svg(size,kind,points,*,radius=20.,width=1.5,border=1.05,opacity=.85,color='#65dfff',backing='#10171c'):
    p,_,_=_validate(size,kind,points,radius,width,border,opacity,color,backing)
    w,h=size
    if kind=='ring':
        shape=f'circle cx="{p[0,0]:.10g}" cy="{p[0,1]:.10g}" r="{radius:.10g}"'
    else:
        coords=' '.join(f'{x:.10g},{y:.10g}' for x,y in p)
        shape=f'polyline points="{coords}"'
        if np.all(p==p[0]):
            c=f'cx="{p[0,0]:.10g}" cy="{p[0,1]:.10g}"'
            return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
                    f'  <g opacity="{opacity:.10g}">\n'
                    f'    <circle {c} r="{width/2+border:.10g}" fill="{backing}"/>\n'
                    f'    <circle {c} r="{width/2:.10g}" fill="{color}"/>\n'
                    '  </g>\n</svg>\n')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
            f'  <g fill="none" stroke-linecap="round" stroke-linejoin="round" opacity="{opacity:.10g}">\n'
            f'    <{shape} stroke="{backing}" stroke-width="{width+2*border:.10g}"/>\n'
            f'    <{shape} stroke="{color}" stroke-width="{width:.10g}"/>\n'
            '  </g>\n</svg>\n')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('kind',choices=('ring','line'));p.add_argument('--size',nargs=2,type=int,required=True)
    p.add_argument('--point',nargs=2,type=float,action='append',required=True)
    p.add_argument('--radius',type=float,default=20);p.add_argument('--width',type=float,default=1.5)
    p.add_argument('--border',type=float,default=1.05);p.add_argument('--opacity',type=float,default=.85)
    p.add_argument('--color',default='#65dfff');p.add_argument('--backing',default='#10171c')
    p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    kw={k:getattr(a,k) for k in ('radius','width','border','opacity','color','backing')}
    if a.out.suffix.lower()=='.svg':a.out.write_text(svg(a.size,a.kind,a.point,**kw))
    elif a.out.suffix.lower()=='.png':Image.fromarray(render(a.size,a.kind,a.point,**kw)).save(a.out)
    else:p.error('output must be SVG or PNG')


if __name__=='__main__':main()
