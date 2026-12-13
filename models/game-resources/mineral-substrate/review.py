"""R013 visual comparison after running test_model.py. The fibre is SVG, the
other seven icons are native fixture outputs; this is not a game screenshot."""
import argparse, io
from pathlib import Path
import cairosvg
from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageStat
HERE=Path(__file__).parent
BG=(18,23,28)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('qa',type=Path)
    parser.add_argument('--before',type=Path,required=True)
    parser.add_argument('--fibre',type=Path,default=HERE.parent/'living-fibre'/'model.svg')
    args=parser.parse_args();out=args.qa
    fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    f=ImageFont.truetype(fontpath,15)
    canvas=Image.new('RGB',(960,440),BG);d=ImageDraw.Draw(canvas)
    for i,(src,label) in enumerate([(args.before,'R013 v2'),(HERE/'model.svg','R013 v2.1'),(args.fibre,'R014 v3.1')]):
        x=8+i*320;d.text((x+10,9),label,font=f,fill='white')
        for y,b in [(34,'#12171c'),(158,'#1b2229'),(282,'#e8eee6')]:
            d.rectangle((x,y,x+305,y+117),fill=b)
            for n,dx in [(96,5),(48,112),(24,177),(20,214),(12,252)]:
                im=Image.open(io.BytesIO(cairosvg.svg2png(url=str(src),output_width=n,output_height=n))).convert('RGBA')
                canvas.paste(im,(x+dx,y+9+(96-n)//2),im)
    canvas.save(out/'backgrounds.png')
    canvas=Image.new('RGB',(980,390),BG);d=ImageDraw.Draw(canvas)
    names=['Original mineral','Original fibre','Contact','Prism','Alloy','Thermal core','R013 v2.1','R014 v3.1']
    for i,name in enumerate(names):
        x=i*122;d.text((x+3,10),name,font=ImageFont.truetype(fontpath,12),fill='white')
        for k,n in enumerate([256,32,24,20,12]):
            if i==7:
                im=Image.open(io.BytesIO(cairosvg.svg2png(url=str(args.fibre),output_width=n,output_height=n))).convert('RGBA')
                t=Image.new('RGB',im.size,BG);t.paste(im,(0,0),im);im=t
            else:
                im=Image.open(out/'native'/f'{n}-{i}.png').convert('RGB')
            if n==256:canvas.paste(im.resize((112,112),Image.Resampling.LANCZOS),(x+5,35))
            else:
                y=162+(k-1)*53;canvas.paste(im,(x+5,y));canvas.paste(im.resize((48,48),Image.Resampling.NEAREST),(x+57,y))
    canvas.save(out/'family.png')
    for n in (12,20,24,32,64,256):
        a=Image.open(out/'native'/f'{n}-6.png').convert('RGB')
        def mask(im):
            return {(x,y) for y in range(n) for x in range(n) if max(abs(k-v) for k,v in zip(im.getpixel((x,y)),BG))>12}
        A=mask(a);stats=[]
        for j in range(1,6):
            b=Image.open(out/'native'/f'{n}-{j}.png').convert('RGB');B=mask(b)
            stats.append((len(A&B)/len(A|B),ImageStat.Stat(ImageChops.difference(a.convert('L'),b.convert('L'))).mean[0]))
        print(n,'max iou',max(x[0] for x in stats),'min grey delta',min(x[1] for x in stats))
if __name__=='__main__':main()
