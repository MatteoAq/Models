"""Compare R016 against the accepted R013/R014/R015 SVGs at matching sizes and backgrounds."""
import argparse, hashlib, io, json
from pathlib import Path
import cairosvg
import numpy as np
from PIL import Image, ImageDraw, ImageOps

ROOT=Path(__file__).resolve().parent
SIZES=(12,20,24,32,64,160)
NAMES=('mineral-substrate','living-fibre','conducting-contact','faceted-prism')
EXPECTED=('67b4aaf56a8e0da8e326c19b9e020ebb6b409d03d3e9fb13125c9527edf0771c','72c80c1d6c53d7fd4995891eb4e7895971af3aaf02b3e78db4df0d503d6c06e7','bd5128ad279574550490397b6b9b596a92a7b044b0a93a5407d7dc45bd9a0835','7a56bc119c578837de1e6fd02c77b644f6bcfe589481fd9b992d594da9e8ca6b')
def sha(raw):return hashlib.sha256(raw).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('--siblings',type=Path,default=ROOT.parent);p.add_argument('--out',type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    files=[a.siblings/n/'model.svg' for n in NAMES[:3]]+[ROOT/'model.svg'];raw=[f.read_bytes() for f in files];hashes=tuple(sha(x) for x in raw);assert hashes==EXPECTED,hashes
    frames={(i,n):Image.open(io.BytesIO(cairosvg.svg2png(bytestring=s,output_width=n,output_height=n))).convert('RGBA') for i,s in enumerate(raw) for n in SIZES}
    result={'input_sha256':dict(zip(NAMES,hashes)),'pairs':{},'sheets':{}}
    for i in range(3):
        rows={}
        for n in SIZES:
            aa=np.asarray(frames[i,n]);bb=np.asarray(frames[3,n]);ma=aa[:,:,3]>64;mb=bb[:,:,3]>64
            iou=float(np.count_nonzero(ma&mb)/np.count_nonzero(ma|mb));assert iou<.90,(NAMES[i],n,iou)
            xa=np.asarray(ImageOps.grayscale(Image.alpha_composite(Image.new('RGBA',(n,n),'#1b2229'),frames[i,n]))).astype(float)
            xb=np.asarray(ImageOps.grayscale(Image.alpha_composite(Image.new('RGBA',(n,n),'#1b2229'),frames[3,n]))).astype(float)
            gray=float(np.abs(xa-xb).mean());assert gray>8,(NAMES[i],n,gray)
            rows[str(n)]={'silhouette_iou':iou,'mean_grayscale_delta':gray}
        result['pairs'][NAMES[i]]=rows
    for bg in ('#12171c','#1b2229','#e8eee6'):
        for mono in (False,True):
            sheet=Image.new('RGB',(960,760),bg);draw=ImageDraw.Draw(sheet);fg='white' if bg!='#e8eee6' else '#20252a'
            for i,name in enumerate(NAMES):
                y=i*190;draw.text((18,y+4),name,fill=fg)
                for j,n in enumerate(SIZES):
                    im=frames[i,n]
                    if mono:
                        g=ImageOps.grayscale(im);im=Image.merge('RGBA',(g,g,g,im.getchannel('A')))
                    x=20+j*138;sheet.paste(im,(x,y+20),im);draw.text((x,y+180),str(n),fill=fg)
            path=a.out/f'family-{bg[1:]}-{int(mono)}.png';sheet.save(path);result['sheets'][path.name]=sha(path.read_bytes())
    (a.out/'family.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
