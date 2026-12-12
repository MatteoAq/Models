"""Equal-scale comparison of two exported navy models."""
import argparse
import importlib.util
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
spec=importlib.util.spec_from_file_location('s24_preview',Path(__file__).resolve().parent.parent/'galaxy-s24'/'preview.py')
preview=importlib.util.module_from_spec(spec);spec.loader.exec_module(preview)

def compare(s25,plus,out):
    out.mkdir(parents=True,exist_ok=True)
    sheet=Image.new('RGB',(1400,1740),'#e8edf1');d=ImageDraw.Draw(sheet);font=ImageFont.load_default(size=24)
    for i,(name,dimensions,path) in enumerate([('Galaxy S25','70.5 x 146.9 x 7.2 mm',s25),('Galaxy S25+','75.8 x 158.4 x 7.3 mm',plus)]):
        p=preview.Preview(path,(700,800));d.text((i*700+24,14),name+'  |  '+dimensions,font=font,fill='#263340')
        for j,(n,v) in enumerate([('REAR',(0,0,1)),('FRONT',(0,0,-1))]):
            y=55+j*830;d.text((i*700+24,y+4),n,fill='#263340');sheet.paste(p.shot(out/f'comparison-{i}-{j}.png',v,(0,0,0),.091),(i*700,y+25))
        p.close()
    sheet.save(out/'comparison.png')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('s25',type=Path);p.add_argument('plus',type=Path);p.add_argument('--out',type=Path,default=Path('renders/comparison'));a=p.parse_args();compare(a.s25,a.plus,a.out)
