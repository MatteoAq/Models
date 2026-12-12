"""Independent GLB inspection: mesh intersections, Fresnel/Snell transmission,
Beer absorption, approximate studio lighting. No external images. Not full path tracing.
"""
import argparse,json,struct
from pathlib import Path
import numpy as np
import trimesh
from numba import njit,prange
from PIL import Image,ImageDraw

def unpack(path):
    raw=Path(path).read_bytes();doc=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
    materials={m.get('name'):m for m in doc['materials']};sc=trimesh.load_scene(path,process=False)
    ts=[];ns=[];ids=[];uv=[];par=[];tex=[]
    for node in sc.graph.nodes_geometry:
        mat,g=sc.graph[node];m=sc.geometry[g].copy();m.apply_transform(mat);p=materials[m.visual.material.name];f=p.get('pbrMetallicRoughness',{});e=p.get('extensions',{})
        c=f.get('baseColorFactor',[1,1,1,1])[:3];t=e.get('KHR_materials_transmission',{}).get('transmissionFactor',0);ior=e.get('KHR_materials_ior',{}).get('ior',1.49);vol=e.get('KHR_materials_volume',{});att=-np.log(np.maximum(vol.get('attenuationColor',[1,1,1]),1e-5))/max(.001,vol.get('attenuationDistance',1)*1000)
        img=m.visual.material.baseColorTexture;tid=-1
        if img is not None:
            tid=len(tex);a=np.asarray(img.convert('RGB').resize((256,512)),np.float32)/255.;tex.append(np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4))
        par.append([*c,f.get('metallicFactor',0),f.get('roughnessFactor',.5),t,ior,*att,tid]);ids.extend([len(par)-1]*len(m.faces));ts.append(m.triangles*1000);ns.append(m.vertex_normals[m.faces]);u=m.visual.uv;uv.append(u[m.faces] if u is not None else np.zeros((len(m.faces),3,2)))
    tri=np.concatenate(ts);n=np.concatenate(ns);idx=np.array(ids,np.int32);uv=np.concatenate(uv);par=np.array(par);tex=np.array(tex) if tex else np.zeros((1,512,256,3),np.float32)
    lo=tri.min(1);hi=tri.max(1);cent=(lo+hi)/2;nodes=[];order=[]
    def bvh(ix):
        k=len(nodes);nodes.append(None);low=lo[ix].min(0);high=hi[ix].max(0)
        if len(ix)<=8:
            start=len(order);order.extend(ix);nodes[k]=[*low,*high,-1,-1,start,len(ix)]
        else:
            axis=np.argmax(np.ptp(cent[ix],axis=0));ix=ix[np.argsort(cent[ix,axis],kind='stable')];mid=len(ix)//2;l=bvh(ix[:mid]);r=bvh(ix[mid:]);nodes[k]=[*low,*high,l,r,0,0]
        return k
    bvh(np.arange(len(tri)));o=np.array(order);return tri[o],n[o],idx[o],uv[o],par,tex,np.array(nodes)

@njit(cache=True)
def unit(x):return x/max(1e-15,np.sqrt(np.dot(x,x)))

@njit(cache=True)
def hit(o,d,tri,nodes):
    stack=np.empty(96,np.int32);stack[0]=0;sp=1;best=1e9;bid=-1;bu=0.;bv=0.
    inv=1/np.where(np.abs(d)<1e-12,1e-12,d)
    while sp:
        sp-=1;nd=nodes[stack[sp]];near=0.;far=best
        for k in range(3):
            a=(nd[k]-o[k])*inv[k];b=(nd[k+3]-o[k])*inv[k];near=max(near,min(a,b));far=min(far,max(a,b))
        if near>far:continue
        if nd[6]>=0:
            stack[sp]=int(nd[6]);stack[sp+1]=int(nd[7]);sp+=2;continue
        for i in range(int(nd[8]),int(nd[8]+nd[9])):
            v=tri[i];ax=v[1,0]-v[0,0];ay=v[1,1]-v[0,1];az=v[1,2]-v[0,2];bx=v[2,0]-v[0,0];by=v[2,1]-v[0,1];bz=v[2,2]-v[0,2]
            px=d[1]*bz-d[2]*by;py=d[2]*bx-d[0]*bz;pz=d[0]*by-d[1]*bx;det=ax*px+ay*py+az*pz
            if abs(det)<1e-10:continue
            sx=o[0]-v[0,0];sy=o[1]-v[0,1];sz=o[2]-v[0,2];u=(sx*px+sy*py+sz*pz)/det
            if u<0 or u>1:continue
            qx=sy*az-sz*ay;qy=sz*ax-sx*az;qz=sx*ay-sy*ax;vv=(d[0]*qx+d[1]*qy+d[2]*qz)/det
            if vv<0 or u+vv>1:continue
            t=(bx*qx+by*qy+bz*qz)/det
            if 1e-4<t<best:best=t;bid=i;bu=u;bv=vv
    return best,bid,bu,bv

@njit(cache=True)
def studio(d,rough):
    c=np.array([.16,.19,.23])+.25*max(0.,d[1])
    for x,y,z,p in ((-.62,.55,.56,2.4),(.65,.25,-.72,1.9),(.05,.95,.1,1.4)):
        q=unit(np.array([x,y,z]));c+=p*np.exp((np.dot(d,q)-1)/(.018+.25*rough*rough))*np.array([1.,.98,.95])
    return c

@njit(cache=True)
def bg(o,d,pattern,view,right,up):
    # Plane behind the subject with optional stripes to reveal refraction.
    den=np.dot(d,view);t=max(0.,(-140-np.dot(o,view))/den) if den<-.001 else 0.;p=o+t*d
    a=.68+.12*np.tanh(np.dot(p,up)/110)
    if pattern:
        x=np.dot(p,right);a*=.31 if -12<x<12 else (.72 if 22<x<28 else 1.)
    return np.array([a*.95,a*.98,a])

@njit(cache=True)
def shade(o,d,tri,ns,ids,uv,par,tex,nodes,pattern,seed,view,right,up):
    col=np.zeros(3);weight=np.ones(3);medium=-1
    for step in range(12):
        t,i,u,v=hit(o,d,tri,nodes)
        if i<0:return col+weight*bg(o,d,pattern,view,right,up)
        m=par[ids[i]];pos=o+t*d
        if medium>=0:weight*=np.exp(-par[medium,7:10]*t)
        gn=unit(np.cross(tri[i,1]-tri[i,0],tri[i,2]-tri[i,0]));n=unit(ns[i,0]*(1-u-v)+ns[i,1]*u+ns[i,2]*v);enter=np.dot(d,gn)<0
        if not enter:gn=-gn;n=-n
        if np.dot(d,n)>=-1e-6:n=gn
        cos=max(0.,-np.dot(d,n));refl=unit(d+2*cos*n);rgb=m[:3].copy();rough=m[4];metal=m[3];tr=m[5]
        if m[10]>=0:
            a=uv[i,0]*(1-u-v)+uv[i,1]*u+uv[i,2]*v;rgb*=tex[int(m[10]),min(511,max(0,int((1-a[1])*511))),min(255,max(0,int(a[0]*255)))]
        if tr<=0:
            diffuse=.40+.48*max(0.,np.dot(n,unit(np.array([-.45,.65,.7]))))+.18*max(0.,np.dot(n,unit(np.array([.5,.4,-.65]))));spec=(.04*(1-metal)+metal*rgb)*(.88+(1-cos)**5)
            return col+weight*(rgb*diffuse*(1-metal*.65)+studio(refl,rough)*spec)
        # Approximate rough dielectric by deterministic stratified normal perturbation.
        if rough>.2:
            a=unit(np.cross(n,np.array([0.,1.,0.]) if abs(n[1])<.9 else np.array([1.,0.,0.])));b=np.cross(n,a)
            phase=seed*6.2831853+step*2.399963;mag=rough*rough*.65*(.35+.65*((seed*7.13+step*.31)%1.))
            n=unit(n+mag*(a*np.cos(phase)+b*np.sin(phase)));cos=max(0.,-np.dot(d,n));refl=unit(d+2*cos*n)
            if np.dot(d,n)>=0:n=gn;cos=max(0.,-np.dot(d,n));refl=unit(d+2*cos*n)
        eta=1/m[6] if enter else m[6];f0=((m[6]-1)/(m[6]+1))**2;f=f0+(1-f0)*(1-cos)**5;k=1-eta*eta*(1-cos*cos)
        if k>=0 and np.dot(eta*d+(eta*cos-np.sqrt(k))*n,gn)>=-1e-6:
            n=gn;cos=max(0.,-np.dot(d,n));refl=unit(d+2*cos*n);k=1-eta*eta*(1-cos*cos);f=f0+(1-f0)*(1-cos)**5
        if k<0 and np.dot(refl,gn)<=0:refl=unit(d-2*np.dot(d,gn)*gn)
        if k<0:d=refl;o=pos+gn*.002;continue
        col+=weight*(f*studio(refl,rough)+(1-tr)*(1-f)*rgb*.55);weight*=tr*(1-f)
        d=unit(eta*d+(eta*cos-np.sqrt(k))*n);o=pos-gn*.002;medium=ids[i] if enter else -1
        if np.max(weight)<.002:return col
    return col+weight*bg(o,d,pattern,view,right,up)

@njit(parallel=True,cache=True)
def pixels(w,h,scale,view,target,tri,ns,ids,uv,par,tex,nodes,pattern):
    view=unit(view);up=np.array([0.,1.,0.]) if abs(view[1])<.95 else np.array([0.,0.,1.]);right=unit(np.cross(up,view));up=unit(np.cross(view,right));cam=target+view*260
    out=np.zeros((h,w,3),np.uint8)
    spp=32 if np.any((par[:,5]>0)&(par[:,4]>.2)) else 8
    for y in prange(h):
        for x in range(w):
            c=np.zeros(3)
            for k in range(spp):
                sx=(k%4+.5)/4;sy=((k//4)+((k%4)*.61803398875%1)+.0625)/(spp//4)
                origin=cam+right*((x+sx-w/2)*scale/h)+up*((h/2-y-sy)*scale/h);seed=((k+.5)/spp+x*.75487766+y*.56984029)%1
                c+=shade(origin,-view,tri,ns,ids,uv,par,tex,nodes,pattern,seed,view,right,up)
            c=np.clip(c/spp,0.,1.);c=np.where(c<.0031308,12.92*c,1.055*c**(1/2.4)-.055);out[y,x]=np.round(c*255).astype(np.uint8)
    return out

def render(path,view=(.38,.16,1),target=(0,0,0),scale=180,size=(460,620),pattern=False):
    return Image.fromarray(pixels(*size,float(scale),np.array(view,float),np.array(target,float),*unpack(path),pattern))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--view',nargs=3,type=float,default=(.38,.16,1));p.add_argument('--scale',type=float,default=180);p.add_argument('--pattern',action='store_true');a=p.parse_args();a.out.parent.mkdir(parents=True,exist_ok=True);render(a.glb,a.view,scale=a.scale,pattern=a.pattern).save(a.out)
