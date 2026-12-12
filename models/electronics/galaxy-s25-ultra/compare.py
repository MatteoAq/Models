"""Equal-scale comparison of accepted S24 Ultra and S25 Ultra GLBs."""
import argparse
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from preview import Preview


def compare(s24,s25,out):
    out.mkdir(parents=True,exist_ok=True)
    sheet=Image.new('RGB',(1400,1740),'#e8edf1');d=ImageDraw.Draw(sheet);font=ImageFont.load_default(size=24)
    for i,(name,dimensions,path) in enumerate([('Galaxy S24 Ultra','79.0 x 162.3 x 8.6 mm',s24),('Galaxy S25 Ultra','77.6 x 162.8 x 8.2 mm',s25)]):
        p=Preview(path,(700,800));d.text((i*700+24,14),name+'  |  '+dimensions,font=font,fill='#263340')
        for j,(n,v,t,sc) in enumerate([('REAR',(0,0,1),(0,0,0),.093),('CAMERAS',(-.40,.17,1),(-.016,.047,.004),.036)]):
            y=55+j*830;d.text((i*700+24,y+4),n,fill='#263340');sheet.paste(p.shot(out/f'comparison-{i}-{j}.png',v,t,sc,j==0),(i*700,y+25))
        p.close()
    sheet.save(out/'comparison.png')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('s24',type=Path);p.add_argument('s25',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();compare(a.s24,a.s25,a.out)
