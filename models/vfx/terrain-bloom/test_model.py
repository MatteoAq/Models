"""Reproducible visual fixtures and numerical tests for terrain bloom."""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from model import light, composite
from reference import original

PALETTE=np.array([[226,233,242],[104,255,145],[255,214,90],[82,230,255],[199,153,255],[255,112,83]],np.uint8)
ROOT=Path(__file__).resolve().parent


def fixture(cell, w=480, h=288):
    # Synthetic test terrain; no borrowed game art. Same material hue/HP law.
    yy,xx=np.mgrid[:h,:w]
    scene=np.stack([9+xx//120,15+yy//96,22+xx//160],axis=-1).astype(np.uint8)
    emit=np.zeros((h,w),bool)
    rng=np.random.default_rng(829)
    for y in range(18,h-20,cell+max(1,cell//9)):
        for x in range(15,w-18,cell+max(1,cell//9)):
            u,v=x/w,y/h
            if not (v>0.50+0.12*np.sin(u*11) or (0.18<u<0.44 and 0.16<v<0.36) or (0.64<u<0.87 and 0.19<v<0.40)):
                continue
            if rng.random()<0.11: continue
            m=min(5,int(u*6)); hp=int(rng.choice([1,20,100,255],p=[.12,.18,.35,.35]))
            c=(PALETTE[m]*(.20+.80*np.log2(hp+1)/8)).astype(np.uint8)
            scene[y:y+cell,x:x+cell]=c; emit[y:y+cell,x:x+cell]=True
    protect=np.zeros_like(emit)
    protect[12:22,32:160]=True
    scene[protect]=[212,221,233]
    return scene,emit,protect


def run(out):
    out.mkdir(parents=True,exist_ok=True)
    rows=[]; comparisons=[]
    for cell in (1,4,12,24):
        s,e,p=fixture(cell); old=original(s,e,p); new=composite(s,e,p)
        assert np.array_equal(new[e|p],s[e|p]); assert np.array_equal(composite(s,e,p),new)
        assert not np.shares_memory(s,new)
        assert np.any(new[~(e|p)]!=s[~(e|p)])
        comparisons.append((cell,s,old,new))
        rows.append({'cell_px':cell,'emitting_pixels':int(e.sum()),'old_lit_pixels':int(np.any(old!=s,axis=2).sum()),'new_lit_pixels':int(np.any(new!=s,axis=2).sum()),'protected_pixels_changed':int(np.any(new[e|p]!=s[e|p],axis=1).sum())})
    # 6 hues, 3 brightnesses, 16 phases; compare recentered floating layers.
    # Discard only the source pixel, which is intentionally protected.
    drift=0.; old_spread=[]; low_visible=0; cases=0
    for c in PALETTE:
        for hp in (1,20,255):
            color=(c*(.20+.80*np.log2(hp+1)/8)).astype(np.uint8)
            baseline=None; energies=[]
            for dy in range(4):
                for dx in range(4):
                    s=np.zeros((73,77,3),np.uint8);e=np.zeros(s.shape[:2],bool)
                    y,x=34+dy,36+dx; s[y,x]=color;e[y,x]=True
                    d=light(s,e); v=d[y-25:y+26,x-25:x+26]
                    if baseline is None:baseline=v.copy()
                    drift=max(drift,float(np.max(np.abs(v-baseline))))
                    old=original(s,e);energies.append(int(old.sum())-int(s.sum()))
                    assert np.array_equal(composite(s,e)[e],s[e]);assert d.sum()>0
                    low_visible+=int(np.any(composite(s,e)[~e]>0));cases+=1
            old_spread.append(max(energies)-min(energies))
    assert drift<1e-5 and low_visible==cases
    # Edge tiles, odd sizes, protected non-emitter, no wrap, exact zero cases.
    for h,w in ((1,1),(2,3),(5,7),(65,97)):
        s=np.zeros((h,w,3),np.uint8);e=np.zeros((h,w),bool);e[-1,-1]=True;s[-1,-1]=PALETTE[3]
        d=light(s,e);assert not d[-1,-1].any();assert np.isfinite(d).all()
        if h>32:assert not d[0,0].any() and d[-1,-2].sum()>0
        assert np.array_equal(composite(s,e,strength=0),s)
        assert np.array_equal(composite(s,np.zeros_like(e)),s)
        assert np.array_equal(composite(s,np.ones_like(e)),s)
    s,e,p=fixture(12);a=light(s,e,p,strength=.5);b=light(s,e,p,strength=1)
    assert np.allclose(b,2*a,rtol=1e-6,atol=1e-5)
    bright=np.full((21,21,3),255,np.uint8); mask=np.zeros((21,21),bool);mask[9:12,9:12]=True
    assert np.array_equal(composite(bright,mask,strength=3),bright)
    assert light(s,e,p).dtype==np.float32
    assert np.all(light(s,e,p)[e|p]==0)
    errors=0
    for kwargs in ({'radius':0},{'radius':33},{'radius':float('nan')},{'strength':-1},{'strength':4},{'strength':float('inf')}):
        try: light(s,e,p,**kwargs)
        except ValueError: errors+=1
        else: raise AssertionError(kwargs)
    for bad in (e.astype(np.uint8),e[:-1],None):
        try: light(s,bad,p)
        except ValueError: errors+=1
        else: raise AssertionError('bad mask')
    # Independent protected object never contributes emission.
    no=np.zeros_like(e);assert not light(s,no,p).any()
    flat=np.full((41,41,3),120,np.uint8);m=np.zeros((41,41),bool);m[20,20]=True
    assert light(flat,m)[20,21].sum()>0
    for name,array in [('input',s),('emit',e.astype(np.uint8)*255),('protect',p.astype(np.uint8)*255)]:Image.fromarray(array).save(out/(name+'.png'))
    subprocess.run([sys.executable,str(ROOT/'model.py'),str(out/'input.png'),str(out/'emit.png'),'--protect',str(out/'protect.png'),'--out',str(out/'export.png'),'--light',str(out/'light.npy')],check=True)
    assert np.array_equal(np.array(Image.open(out/'export.png')),composite(s,e,p))
    assert np.array_equal(np.load(out/'light.npy',allow_pickle=False),light(s,e,p))
    # Actual comparison sheets, natural scale plus single-pixel enlargement.
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
    sheet=Image.new('RGB',(3*480+32,4*320+40),'#10171f');draw=ImageDraw.Draw(sheet)
    for j,title in enumerate(('No bloom','Source arithmetic','Independent bloom')):draw.text((8+j*488,8),title,font=font,fill='#dce7f0')
    for i,(cell,*images) in enumerate(comparisons):
        y=36+i*320;draw.text((8,y),f'Cell {cell}px',font=font,fill='#dce7f0')
        for j,img in enumerate(images):sheet.paste(Image.fromarray(img),(8+j*488,y+26))
    sheet.save(out/'comparison.png')
    micro=Image.new('RGB',(3*320,4*186+28),'#10171f');d=ImageDraw.Draw(micro)
    for j,title in enumerate(('No bloom','Source arithmetic','Independent bloom')):d.text((j*320+8,5),title,font=font,fill='#dce7f0')
    for i,(dx,dy) in enumerate(((0,0),(1,1),(2,2),(3,3))):
        s=np.zeros((40,80,3),np.uint8);s[:]=[9,15,22];e=np.zeros((40,80),bool);e[18+dy,38+dx]=True;s[e]=PALETTE[3]
        for j,img in enumerate((s,original(s,e),composite(s,e))):
            y=28+i*186;d.text((j*320+8,y),f'Offset {dx},{dy}',font=font,fill='#dce7f0');micro.paste(Image.fromarray(img).resize((320,160),Image.Resampling.NEAREST),(j*320,y+24))
    micro.save(out/'phase.png')
    report={'fixtures':rows,'sparse_cases':cases,'sparse_visible_8bit':low_visible,'max_recentered_float_delta':drift,'source_integer_energy_phase_span_max':max(old_spread),'invalid_inputs_rejected':errors,'cli_png_and_npy_roundtrip':True,'model_sha256':hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest()}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));run(p.parse_args().out)
