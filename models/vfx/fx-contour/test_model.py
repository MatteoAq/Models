"""Numerical, export and visual regression for the independent contour."""
import argparse,hashlib,io,json,subprocess,sys
from pathlib import Path
import cairosvg
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from model import render,svg
from reference import original

ROOT=Path(__file__).resolve().parent
COLORS=('#65dfff','#ffca68','#d398ff')

def composite(s,a):
    v=a[:,:,3,None].astype(float)/255
    return np.rint(s*(1-v)+a[:,:,:3]*v).astype(np.uint8)

def premul(a):
    v=a.astype(float);v[:,:,:3]*=v[:,:,3,None]/255
    return v

def vector(size,kind,points,**kw):
    return np.array(Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg(size,kind,points,**kw).encode()))).convert('RGBA'))

def run(out):
    out.mkdir(parents=True,exist_ok=True)
    cases=0;worst=0.;mae=0.;min_iou=1.;clipped=0
    for col in COLORS:
        for width in (.65,1.1,1.5,2.1,4.):
            for opacity in (.2,.7,1.):
                for dx,dy in ((0.,0.),(.25,.5),(.75,.25),(.5,.75)):
                    for kind,p,r in [('ring',[(32+dx,30+dy)],20.),('line',[(7+dx,48+dy),(30+dx,11+dy),(55+dx,45+dy)],20.)]:
                        kw=dict(radius=r,width=width,opacity=opacity,color=col)
                        a=render((64,64),kind,p,**kw);b=vector((64,64),kind,p,**kw)
                        assert a[:,:,3].max()<=round(opacity*255) and a[:,:,3].max()>0
                        assert np.all(a[a[:,:,3]==0,:3]==0)
                        if kind=='ring':assert not a[30,32].any()
                        err=np.abs(premul(a)-premul(b));mae=max(mae,float(err.mean()));worst=max(worst,float(err.max()))
                        am,bm=a[:,:,3]>=round(opacity*128),b[:,:,3]>=round(opacity*128)
                        iou=float((am&bm).sum()/(am|bm).sum());min_iou=min(min_iou,iou)
                        assert err.mean()<1.8 and iou>.78,(kind,width,opacity,dx,dy,iou,err.mean())
                        cases+=1
    # Small and large rings: the actual raster aperture may be subpixel.
    scale_cases=0;scale_iou=1.;scale_mae=0.
    for r in (2.5,3,5,10,40,120):
        size=(max(24,int(r*2+10)),)*2;cx=size[0]/2
        for dx,dy in ((0,0),(.25,.5),(.75,.25),(.5,.75)):
            a=render(size,'ring',[(cx+dx,cx+dy)],radius=r,width=1.3,opacity=.7)
            b=vector(size,'ring',[(cx+dx,cx+dy)],radius=r,width=1.3,opacity=.7)
            am,bm=a[:,:,3]>=90,b[:,:,3]>=90
            iou=float((am&bm).sum()/(am|bm).sum());err=float(np.abs(premul(a)-premul(b)).mean())
            assert iou>.9 and err<1.
            scale_iou=min(scale_iou,iou);scale_mae=max(scale_mae,err);scale_cases+=1
    # Translation/crop equivalence: full contour partly beyond viewport.
    for kind,p,r in [('ring',[(-12.25,28.5)],29.),('ring',[(50.75,60.25)],25.),('line',[(-15.5,-8.25),(22.5,29.75),(88.25,69.5)],20.)]:
        a=render((64,64),kind,p,radius=r);b=render((160,160),kind,[(x+48,y+48) for x,y in p],radius=r)
        assert np.array_equal(a,b[48:112,48:112]);clipped+=1
    # Extra vertices, repeated and reversed segments have no effect on a straight path.
    line=[(5.5,32.5),(58.5,32.5)];kw=dict(width=2.,opacity=.4)
    a=render((64,64),'line',line,**kw)
    for p in (line[::-1],[line[0],(32.5,32.5),line[1]],[line[0],line[0],line[1],line[0],line[1]]):assert np.array_equal(a,render((64,64),'line',p,**kw))
    assert a[32,32,3]==102 and a[32,32,3]==a[32,20,3]
    for p in ([(22.,22.),(22.,22.)],[(22.,22.),(22.,22.),(22.,22.)]):
        a=render((64,64),'line',p);b=vector((64,64),'line',p);assert a[:,:,3].max()>0 and b[:,:,3].max()>0
    assert not render((64,64),'ring',[(300.,300.)]).any()
    assert not render((64,64),'line',[(0,0),(50,50)],opacity=0).any()
    rejected=0
    for kind,p,kw in [('ring',[(30,30)],{'radius':1}),('line',[(3,4)],{}),('line',[(3,4),(float('nan'),5)],{}),('ring',[(4,4)],{'width':0}),('ring',[(4,4)],{'opacity':1.1}),('ring',[(4,4)],{'border':-1}),('ring',[(4,4)],{'color':'red'}),('ring',[(4,4)],{'samples':3})]:
        try:render((64,64),kind,p,**kw)
        except ValueError:rejected+=1
        else:raise AssertionError((kind,p,kw))
    # CLI roundtrip: PNG and vector, including repeated export bytes.
    cmd=[sys.executable,str(ROOT/'model.py'),'ring','--size','64','64','--point','32.25','31.75']
    for ext in ('png','svg'):
        f=out/('contour.'+ext);subprocess.run(cmd+['--out',str(f)],check=True);data=f.read_bytes();subprocess.run(cmd+['--out',str(f)],check=True);assert f.read_bytes()==data
    assert np.array_equal(np.array(Image.open(out/'contour.png')),render((64,64),'ring',[(32.25,31.75)]))
    assert (out/'contour.svg').read_text()==svg((64,64),'ring',[(32.25,31.75)])
    # Comparison on identical synthetic fields. Source is a reconstruction, not native capture.
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',16)
    sheet=Image.new('RGB',(960,760),'#10171c');d=ImageDraw.Draw(sheet)
    for j,title in enumerate(('Source arithmetic','Independent contour','Macro (4x)')):d.text((12+320*j,10),title,font=font,fill='#dce7f0')
    for i,bg in enumerate(((16,23,28),(245,245,245),(160,224,224),(16,23,28))):
        s=np.full((144,300,3),bg,np.uint8)
        if i==3:
            for y in range(0,144,12):
                for x in range(0,300,12):s[y:y+11,x:x+11]=[(33,65,58),(112,165,148),(32,118,144),(210,187,94),(184,147,217)][(x//12+2*y//12)%5]
        old=s.copy();new=s.copy();col=COLORS[i%3]
        for kind,p,r,w in [('ring',[(37.25,55.5)],22.,1.5),('ring',[(-14.,113.5)],32.,2.1),('line',[(80.25,100.5),(115.5,26.25),(144.25,86.5),(175.5,25.5)],20.,1.5),('line',[(188.,97.),(227.,33.),(280.,88.)],20.,1.1)]:
            old=original(old,kind,p,radius=r,width=w,color=tuple(bytes.fromhex(col[1:])))
            new=composite(new,render((300,144),kind,p,radius=r,width=w,color=col))
        y=36+i*180;sheet.paste(Image.fromarray(old),(10,y));sheet.paste(Image.fromarray(new),(330,y))
        # Same crop of the old/new kink, 4x nearest neighbor.
        for j,img in enumerate((old,new)):
            crop=Image.fromarray(img[13:49,97:133]).resize((144,144),Image.Resampling.NEAREST);sheet.paste(crop,(650+j*150,y))
        d.text((10,y+148),('Dark','White','Cyan','Cell field')[i],font=font,fill='#dce7f0')
    sheet.save(out/'comparison.png')
    tiny=Image.new('RGB',(960,340),'#10171c');d=ImageDraw.Draw(tiny)
    for i,r in enumerate((2.5,3,5,10,20)):
        x=10+i*190;d.text((x,8),f'Radius {r:g}px',font=font,fill='#dce7f0')
        for j,bg in enumerate(((16,23,28),(245,245,245))):
            s=np.full((48,48,3),bg,np.uint8);p=[(24.25,24.5)]
            old=original(s,'ring',p,radius=r,width=1.3);new=composite(s,render((48,48),'ring',p,radius=r,width=1.3))
            for k,img in enumerate((old,new)):
                tiny.paste(Image.fromarray(img).resize((84,84),Image.Resampling.NEAREST),(x+k*90,36+j*150))
                tiny.paste(Image.fromarray(img),(x+k*90,123+j*150))
    tiny.save(out/'scales.png')
    report={'svg_png_cases':cases,'max_premultiplied_rgba_mae':round(mae,6),'max_single_channel_error':round(worst,6),'min_mask_iou':round(min_iou,6),'scale_cases':scale_cases,'scale_min_iou':round(scale_iou,6),'scale_max_mae':round(scale_mae,6),'crop_equivalence_cases':clipped,'subdivision_reverse_overlap_equal':3,'degenerate_lines':2,'invalid_inputs_rejected':rejected,'cli_roundtrips':2,'model_bytes':(ROOT/'model.py').stat().st_size,'model_sha256':hashlib.sha256((ROOT/'model.py').read_bytes()).hexdigest()}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=Path('qa'));run(p.parse_args().out)
