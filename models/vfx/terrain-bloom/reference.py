"""Scalar-equivalent AxiomFall neon.go full-scan arithmetic for QA only.

No game objects, tracking or fast sampling; explicit mask replaces P!=Back.
Tile expansion uses the full blurred grid (not the sparse tile skip).
"""
import numpy as np


def original(scene, emit, protect=None):
    h, w = emit.shape
    ny, nx = (h+3)//4, (w+3)//4
    a = np.zeros((ny,nx,3), np.int32)
    for y in range(ny):
        for x in range(nx):
            e = emit[y*4:y*4+4,x*4:x*4+4]
            n = int(e.sum())
            if n:
                c = scene[y*4:y*4+4,x*4:x*4+4][e]
                a[y,x] = c.sum(axis=0)//min(e.size,max(4,n*4))
    for axis in (1,0):
        pad = [(0,0)]*3; pad[axis] = (1,1)
        q = np.pad(a,pad,mode='edge')
        a = (np.take(q,range(a.shape[axis]),axis=axis)+2*a+np.take(q,range(2,a.shape[axis]+2),axis=axis))//4
    yy = np.maximum(0,np.arange(h)-2); xx = np.maximum(0,np.arange(w)-2)
    y0,x0 = yy//4,xx//4
    y1,x1 = np.minimum(y0+1,ny-1),np.minimum(x0+1,nx-1)
    fy,fx = (yy%4)[:,None,None],(xx%4)[None,:,None]
    v = (a[y0]*(4-fy)+a[y1]*fy)//4
    v = (v[:,x0]*(4-fx)+v[:,x1]*fx)//4
    v //= 2
    v[emit if protect is None else emit|protect] = 0
    return np.minimum(scene.astype(np.int32)+v,255).astype(np.uint8)
