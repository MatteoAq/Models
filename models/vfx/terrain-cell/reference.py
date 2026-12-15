"""Numerical reconstruction of AxiomFall material_render.go, for QA only."""
import numpy as np
from model import PALETTE, RIM_BASE, _smooth


def original(material,hp,width,height,zoom,survey=False):
    a=np.zeros((height,width,4),np.uint8)
    if hp==0:return a
    hue=PALETTE[material]
    core=hue if survey else tuple(int(c*(.2+.8*np.log2(hp+1)/8)) for c in hue)
    rim=tuple(int(b+(c-b)*.48) for b,c in zip(RIM_BASE,core))
    def mix(w):
        q=int(w*256+.5)
        return tuple((c*(256-q)+r*q)//256 for c,r in zip(core,rim))
    a[:]=(*core,255)
    if min(width,height)>=3:
        a[:]=(*mix(_smooth(zoom,5,10)),255)
        a[1:-1,1:-1]=(*core,255)
        if min(width,height)>=5 and _smooth(zoom,14,24)>0:
            a[1:-1,1:-1]=(*mix(_smooth(zoom,14,24)),255)
            a[2:-2,2:-2]=(*core,255)
    return a
