"""Independent numerical and visual regression fixtures."""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from model import render, budget

COLORS=[(226,233,242),(104,255,145),(255,214,90),(82,230,255),(199,153,255),(255,112,83)]
ROOT=Path(__file__).resolve().parent


def original(scene,balls,r):
    # Reconstruct source glow and disk arithmetic, without trails/highlights.
    h,w=scene.shape[:2]; yy,xx=np.ogrid[:h,:w]; dst=scene.astype(float)
    margin=r*3.1+2; balls=[b for b in balls if -margin<=b[0]<w+margin and -margin<=b[1]<h+margin]
    R,a=budget(r,len(balls));a=round(a*255)/255
    for x,y,*rgb in balls:
        f=np.maximum(0,1-((xx-x)**2+(yy-y)**2)/R**2)**2
        alpha=np.floor(f*a*255)/255
        dst=dst*(1-alpha[...,None])+np.array(rgb)*alpha[...,None]
    for x,y,*rgb in balls:
        c=np.clip((r*r-(xx+.5-x)**2-(yy+.5-y)**2)/(2*r)+.5,0,1)
        dst=dst*(1-c[...,None])+np.array(rgb)*c[...,None]
    return np.clip(np.rint(dst),0,255).astype(np.uint8)


def run(out):
    out.mkdir(parents=True,exist_ok=True);checks=0
    for r in (1.5,4,7.5):
        prev=budget(r,1)
        for n in range(2,3001):
            R,a=budget(r,n);assert r<R<=prev[0]+1e-10 and 0<a<=prev[1]+1e-10;assert prev[0]-R<.25;prev=R,a;checks+=1
    cases=0
    for r in (1.5,4,7.5):
        for rgb in COLORS:
            for x in (24.,24.25,24.5,24.75):
                s=np.full((64,64,3),12,np.uint8);b=[(x,32.5,*rgb)]
                res,delta,cov=render(s,b,r);assert np.array_equal(res[cov==1],np.broadcast_to(rgb,res[cov==1].shape));assert np.any(delta[cov==0]>0);assert np.isfinite(delta).all();assert not delta[0].any();cases+=1
    s=np.full((100,150,3),20,np.uint8);b=[(64.5,50.5,*COLORS[3]),(71.5,50.5,*COLORS[5])];p=np.zeros(s.shape[:2],bool);p[45:55,70:73]=True
    a,d,c=render(s,b,4,protect=p);assert np.array_equal(a[p],s[p]);assert not d[p].any();assert np.array_equal(a,render(s,list(reversed(b)),4,protect=p)[0]);assert np.array_equal(a,render(s,b+[(10000,10000,*COLORS[0])]*3000,4,protect=p)[0]);assert np.array_equal(render(s,[],4)[0],s)
    assert not render(s,b,4,0)[1].any();assert np.all(d>=0)
    assert np.array_equal(render(s,b,4,protect=p)[0],a)
    bright=np.full_like(s,255);assert not render(bright,b,4)[1].any()
    edge,ed,_=render(s,[(-1,30,*COLORS[3])],4);assert ed[:,0].any() and not ed[:,-1].any()
    invalid=0
    for kwargs in ({'radius':0},{'radius':8},{'radius':float('nan')},{'strength':-1},{'strength':float('inf')},{'protect':p.astype(np.uint8)}):
        try:render(s,b,**kwargs)
        except ValueError:invalid+=1
        else:raise AssertionError(kwargs)
    for bad in ([(float('nan'),0,1,2,3)],[(0,0,256,2,3)],[(0,0,1,2)]):
        try:render(s,bad)
        except ValueError:invalid+=1
        else:raise AssertionError(bad)
    # Saturation must remain finite even in a dense, coincident fleet.
    dense=[(75.5,50.5,*COLORS[i%6]) for i in range(3000)]
    dense_img,dense_delta,_=render(s,dense,4)
    assert np.isfinite(dense_delta).all() and np.all(dense_delta>=0)
    assert np.all(dense_delta<=255-s)
    assert np.array_equal(dense_img,render(s,list(reversed(dense)),4)[0])
    Image.fromarray(s).save(out/'input.png');Image.fromarray(p.astype(np.uint8)*255).save(out/'protect.png');(out/'balls.json').write_text(json.dumps(b))
    subprocess.run([sys.executable,str(ROOT/'model.py'),str(out/'input.png'),str(out/'balls.json'),'--protect',str(out/'protect.png'),'--out',str(out/'export.png'),'--light',str(out/'light.npy')],check=True)
    assert np.array_equal(np.array(Image.open(out/'export.png')),a);assert np.array_equal(np.load(out/'light.npy',allow_pickle=False),d)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
    sheet=Image.new('RGB',(960,790),'#10171c');draw=ImageDraw.Draw(sheet)
    for j,label in enumerate(('No halo','Source profile','New halo')):draw.text((j*320+10,8),label,font=font,fill='white')
    for i,(r,n) in enumerate(((1.5,40),(4,18),(7.5,8),(4,220))):
        rng=np.random.default_rng(829);s=np.empty((160,310,3),np.uint8);s[:]=[8,23,20];s[:,220:]=[167,182,179]
        b=[(float(x),float(y),*COLORS[j%6]) for j,(x,y) in enumerate(zip(rng.uniform(12,298,n),rng.uniform(12,148,n)))]
        y=36+i*188;draw.text((8,y),f'Radius {r} px | {n} visible',font=font,fill='white')
        for j,img in enumerate((render(s,b,r,0)[0],original(s,b,r),render(s,b,r)[0])):sheet.paste(Image.fromarray(img),(j*320+5,y+22))
    sheet.save(out/'comparison.png')
    # Macro sample, three backgrounds, same center and identical radius.
    macro=Image.new('RGB',(900,330),'#10171c');dr=ImageDraw.Draw(macro)
    for i,bg in enumerate(([8,23,20],[100,130,140],[225,225,225])):
        s=np.full((64,64,3),bg,np.uint8);b=[(25.5,32.5,*COLORS[3]),(37.5,32.5,*COLORS[5])]
        for j,img in enumerate((original(s,b,4),render(s,b,4)[0])):macro.paste(Image.fromarray(img).resize((144,144),Image.Resampling.NEAREST),(i*300+j*148,30));dr.text((i*300+j*148,6),('Source','New')[j],font=font,fill='white')
        dr.text((i*300,185),f'Background {i+1}',font=font,fill='white')
    macro.crop((0,0,900,215)).save(out/'detail.png')
    report={'budget_steps':checks,'single_emitter_cases':cases,'offscreen_extra':3000,'coincident_emitters':3000,'invalid_inputs_rejected':invalid,'protected_pixels_changed':0,'deterministic_and_reversed_order':True,'cli_png_npy_roundtrip':True,'model_sha256':hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest()}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));run(p.parse_args().out)
