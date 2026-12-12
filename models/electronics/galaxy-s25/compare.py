"""Equal-scale rear, front and camera comparisons of exported S24 and S25."""
import argparse
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from preview import studio

def compare(s24,s25,out):
    out.mkdir(parents=True,exist_ok=True)
    sheet=Image.new('RGB',(1400,1740),'#e8edf1');d=ImageDraw.Draw(sheet);font=ImageFont.load_default(size=24)
    for i,(name,dimensions,path) in enumerate([('Galaxy S24','70.6 x 147.0 x 7.6 mm',s24),('Galaxy S25','70.5 x 146.9 x 7.2 mm',s25)]):
        p=studio.Preview(path,(700,800));d.text((i*700+24,14),name+'  |  '+dimensions,font=font,fill='#263340')
        for j,(n,v,t,sc) in enumerate([('REAR',(0,0,1),(0,0,0),.084),('CAMERAS',(-.24,.08,1),(-.019,.044,.004),.030)]):
            y=55+j*830;d.text((i*700+24,y+4),n,fill='#263340');sheet.paste(p.shot(out/f'comparison-{i}-{j}.png',v,t,sc),(i*700,y+25))
        p.close()
    sheet.save(out/'comparison.png')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('s24',type=Path);p.add_argument('s25',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();compare(a.s24,a.s25,a.out)
