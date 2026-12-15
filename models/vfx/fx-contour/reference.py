"""Scalar reconstruction of the source contour passes for visual QA."""
import math
import numpy as np


def original(scene,kind,points,radius=20.,width=1.5,opacity=.85,color=(101,223,255)):
    out=scene.copy(); h,w=out.shape[:2]; alpha=int(255*opacity); back=(16,23,28)
    def dot(x,y,col,a):
        if a<=0 or not(0<=x<w and 0<=y<h):return
        out[y,x]=col if a>=255 else (out[y,x].astype(int)*(255-a)+np.array(col)*a)//256
    def disk(x,y,r,col,a):
        if r<.6:dot(int(x),int(y),col,a);return
        for yy in range(max(0,int(y-r-1)),min(h-1,int(y+r+1))+1):
            for xx in range(max(0,int(x-r-1)),min(w-1,int(x+r+1))+1):
                d2=(xx+.5-x)**2+(yy+.5-y)**2
                cov=max(0,min(1,(r*r-d2)/(2*r)+.5))
                dot(xx,yy,col,int(a*cov))
    def line(a,b,ww,col,aa):
        dx,dy=b[0]-a[0],b[1]-a[1];l=math.hypot(dx,dy)
        if l<.01:disk(*a,ww/2,col,aa);return
        n=int(l)+1 if ww<=1.1 else max(1,int(l/(ww*.42)))
        for i in range(n+1):
            x,y=a[0]+dx*i/n,a[1]+dy*i/n
            if ww<=1.1:
                ix,iy=int(x),int(y);fx,fy=x-ix,y-iy
                for xx,yy,c in ((ix,iy,(1-fx)*(1-fy)),(ix+1,iy,fx*(1-fy)),(ix,iy+1,(1-fx)*fy),(ix+1,iy+1,fx*fy)):
                    dot(xx,yy,col,int(aa*c))
            else:disk(x,y,ww/2,col,aa)
    if kind=='line':
        for a,b in zip(points[:-1],points[1:]):
            line(a,b,width+1.8,back,alpha*3//4);line(a,b,width,color,alpha)
    else:
        x,y=points[0];half=max(.6,width/2);extent=radius+half+1.6
        for yy in range(max(0,math.floor(y-extent)),min(h-1,math.ceil(y+extent))+1):
            for xx in range(max(0,math.floor(x-extent)),min(w-1,math.ceil(x+extent))+1):
                d=abs((xx-x)**2+(yy-y)**2-radius**2)/(2*radius)
                b=max(0,min(1,half+1.6-d));c=max(0,min(1,half+.65-d))
                if b>0:
                    dot(xx,yy,back,int(alpha*b*.77));dot(xx,yy,color,int(alpha*c))
    return out
