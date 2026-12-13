"""Render R014 alongside the unchanged Pixels glyphs and R013, using the R013 Go fixture."""
from pathlib import Path
import argparse, subprocess, tempfile, hashlib
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageStat
from export_go import generate
import cairosvg,io
HERE=Path(__file__).parent
BASE=HERE.parent/'mineral-substrate'
SIZES=(12,20,24,32,64,256)
NAMES=('Substrate','Original fibre','Contact','Prism','Alloy','Thermal core','R013 library','R014 new')
BG=(18,23,28)

def render(out):
    src=(BASE/'native_fixture.go').read_text()
    src=src.replace('\n\t"slices"','')
    a=src.index('func testPlacement()'); b=src.index('func main()',a)
    src=src[:a]+src[b:];src=src.replace('\n\ttestPlacement()','').replace('m <= 6','m <= 7')
    src=src.replace('if m == 6 {','if m == 7 {\n                c.componentFibre(float64(n)/2, float64(n)/2, float64(n)/2)\n            } else if m == 6 {')
    with tempfile.TemporaryDirectory() as t:
        t=Path(t);(t/'main.go').write_text(src);(t/'fibre.go').write_text(generate())
        (t/'substrate.go').write_bytes(subprocess.check_output(['python',str(BASE/'export_go.py')]))
        subprocess.run(['go','run',str(t/'main.go'),str(t/'fibre.go'),str(t/'substrate.go'),str(out)],check=True,timeout=90)

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True);render(out)
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
    sheet=Image.new('RGB',(968,440),BG);d=ImageDraw.Draw(sheet)
    d.text((12,10),'Native Canvas: original Pixels glyphs / library assets',font=font,fill='white')
    for i,name in enumerate(NAMES):
        x=8+i*120;d.text((x,40),name,font=font,fill='white')
        im=Image.open(out/f'256-{i}.png').convert('RGB');sheet.paste(im.resize((108,108),Image.Resampling.LANCZOS),(x,64))
        for j,n in enumerate((32,24,20,12)):
            im=Image.open(out/f'{n}-{i}.png').convert('RGB');sheet.paste(im,(x+4,184+j*60));sheet.paste(im.resize((48,48),Image.Resampling.NEAREST),(x+50,178+j*60))
    sheet.save(out/'family.png')
    # Transparent SVG is inspected over the three backgrounds; not a game screenshot.
    s=Image.new('RGB',(820,340),BG);d=ImageDraw.Draw(s)
    for j,bg in enumerate((BG,(27,34,41),(232,238,230))):
        x=10+j*270;d.rectangle((x,40,x+260,330),fill=bg);d.text((x,10),str(bg),font=font,fill='white')
        for n,px,py in ((256,0,45),(24,16,308),(20,92,308),(12,170,308)):
            im=Image.open(io.BytesIO(cairosvg.svg2png(url=str(HERE/'model.svg'),output_width=n,output_height=n))).convert('RGBA');s.paste(im,(x+px,py),im)
    s.save(out/'backgrounds.png')
    for n in SIZES:
        a=Image.open(out/f'{n}-7.png').convert('RGB');m=lambda im:{(x,y) for y in range(n) for x in range(n) if max(abs(k-v) for k,v in zip(im.getpixel((x,y)),BG))>12};p=m(a)
        vals=[]
        for i in (0,2,3,4,5,6):
            b=Image.open(out/f'{n}-{i}.png').convert('RGB');q=m(b);iou=len(p&q)/len(p|q);diff=ImageStat.Stat(ImageChops.difference(a.convert('L'),b.convert('L'))).mean[0];vals.append((iou,diff,i))
        print(n,'max IoU',round(max(v[0] for v in vals),3),'min grayscale delta',round(min(v[1] for v in vals),3), 'coverage',round(len(p)/(n*n),3))
    print('family.png sha256',hashlib.sha256((out/'family.png').read_bytes()).hexdigest())
    print('backgrounds.png sha256',hashlib.sha256((out/'backgrounds.png').read_bytes()).hexdigest())
if __name__=='__main__':main()
