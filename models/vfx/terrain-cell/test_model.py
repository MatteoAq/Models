"""R020 cell QA: palette, zoom, exports and optional terrain-bloom integration."""
import argparse, hashlib, importlib.util, io, json, subprocess, sys
from pathlib import Path
import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from model import PALETTE, RIM_BASE, colors, rgba, svg
from reference import original

ROOT=Path(__file__).resolve().parent
SIZES=(1,2,3,5,6,10,14,18,24,36,64)


def run(out,bloom):
    out.mkdir(parents=True,exist_ok=True)
    palette_checks=0
    for z in (1,5,7.5,10,14,19,24,40):
        for m in range(6):
            prev=None
            for hp in range(1,256):
                c=np.array(colors(m,hp,z))
                assert np.all(c[1]<=c[2]) and np.all(c[2]<=c[0])
                if prev is not None:assert np.all(c>=prev),(m,hp,z)
                prev=c;palette_checks+=1
            assert colors(m,255,z)[0]==PALETTE[m]
            for hp in (1,20,255):assert colors(m,hp,z,True)==colors(m,255,z,True)
        for hp in range(1,256):assert len({colors(m,hp,z)[0] for m in range(6)})==6
    # Zoom continuity at fixed geometry, including exact threshold crossings.
    max_step=0;zoom_checks=0
    for m in range(6):
        for hp in (1,20,100,255):
            prev=None
            for z in np.linspace(1,32,621):
                c=np.array(colors(m,hp,float(z)))
                if prev is not None:
                    assert np.all(c<=prev);max_step=max(max_step,int(np.abs(c-prev).max()));zoom_checks+=1
                prev=c
    assert max_step<=4
    # Core equality, transparent destroyed cells, no shrinking or stray pixels.
    raster_checks=0;svg_checks=0
    for m in range(6):
        for hp in (0,1,20,100,255):
            for size in SIZES:
                for survey in (False,True):
                    for w,h in ((size,size),(size,size+3)):
                        a=rgba(m,hp,w,h,survey=survey)
                        assert a.shape==(h,w,4) and a.dtype==np.uint8
                        assert np.array_equal(a,rgba(m,hp,w,h,survey=survey))
                        assert np.all(a[:,:,3]==(255 if hp else 0))
                        if hp:
                            old=original(m,hp,w,h,min(w,h),survey)
                            assert np.array_equal(a[h//2,w//2],old[h//2,w//2])
                            if min(w,h)<3:assert np.all(a==a[0,0])
                        else:assert not a.any()
                        raster_checks+=1
                    # actual native-size SVG rasterization
                    v=svg(m,hp,size,size,survey=survey)
                    b=np.array(Image.open(io.BytesIO(cairosvg.svg2png(bytestring=v.encode()))).convert('RGBA'))
                    assert np.array_equal(b,rgba(m,hp,size,size,survey=survey)),(m,hp,size,survey)
                    svg_checks+=1
    invalid=0
    for args in ((-1,1,4,4),(6,1,4,4),(0,-1,4,4),(0,256,4,4),(0,1,0,4),(0,1,4,2049),(0,1,4,4,0),(0,1,4,4,float('nan')),(0,1,4,4,4,1),(True,1,4,4)):
        try:rgba(*args)
        except ValueError:invalid+=1
        else:raise AssertionError(args)
    for suffix in ('png','svg'):
        p=out/('cell.'+suffix)
        subprocess.run([sys.executable,str(ROOT/'model.py'),'--material','3','--hp','20','--width','24','--height','17','--zoom','24','--out',str(p)],check=True)
        if suffix=='png':a=np.array(Image.open(p))
        else:a=np.array(Image.open(io.BytesIO(cairosvg.svg2png(url=str(p)))).convert('RGBA'))
        assert np.array_equal(a,rgba(3,20,24,17,24))
    # Compare contiguous clusters at actual pixel sizes on the original dark green backdrop.
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
    sheet=Image.new('RGB',(960,860),'#081714');d=ImageDraw.Draw(sheet)
    for j,title in enumerate(('Source arithmetic','New material','New material + bloom')):d.text((12+320*j,8),title,font=font,fill='#eaf0e8')
    integrated=0;bloom_sha=None
    if bloom is not None:
        spec=importlib.util.spec_from_file_location('terrain_bloom',bloom);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        bloom_sha=hashlib.sha256(bloom.read_bytes()).hexdigest()
    for i,size in enumerate((2,6,12,24)):
        h,w=180,304
        old=np.full((h,w,3),RIM_BASE,np.uint8);new=old.copy();emit=np.zeros((h,w),bool)
        step=size+max(0,size//12)
        for y in range(15,h-size-4,step):
            for x in range(14,w-size-4,step):
                if y<75+18*np.sin(x/35) and not (42<x<110 and 18<y<52):continue
                if (x//step*13+y//step*7)%17==0:continue
                m=min(5,x*6//w);hp=(1,20,100,255)[(x//step*7+y//step*3)%4]
                old[y:y+size,x:x+size]=original(m,hp,size,size,size)[:,:,:3]
                new[y:y+size,x:x+size]=rgba(m,hp,size,size)[:,:,:3];emit[y:y+size,x:x+size]=True
        result=new
        if bloom is not None:
            result=mod.composite(new,emit)
            assert np.array_equal(new[emit],result[emit]);assert np.any(new[~emit]!=result[~emit]);integrated+=1
        y=36+i*205
        for j,im in enumerate((old,new,result)):
            if j==2 and bloom is None:continue
            d.text((12+320*j,y),f'{size}px cells',font=font,fill='#eaf0e8');sheet.paste(Image.fromarray(im),(8+320*j,y+22))
    sheet.save(out/'comparison.png')
    report={'palette_checks':palette_checks,'zoom_steps':zoom_checks,'max_channel_step':max_step,'raster_checks':raster_checks,'svg_roundtrips':svg_checks,'invalid_inputs_rejected':invalid,'cli_roundtrips':2,'bloom_scenes':integrated,'bloom_sha256':bloom_sha,'model_sha256':hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest()}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));p.add_argument('--bloom',type=Path);a=p.parse_args();run(a.out,a.bloom)
