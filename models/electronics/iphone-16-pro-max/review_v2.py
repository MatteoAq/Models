"""Build like-for-like contact sheets from actual R007B audit PNGs (no retouching)."""
import argparse
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont

FONT='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'

def sheet(columns,rows,out,thumb=(320,400)):
    w,h=thumb;im=Image.new('RGB',(len(columns)*w,len(rows)*(h+28)),'#f2f3f5');d=ImageDraw.Draw(im);f=ImageFont.truetype(FONT,16)
    for i,(label,folder) in enumerate(columns):
        for j,view in enumerate(rows):
            x,y=i*w,j*(h+28);d.text((x+10,y+5),label+' / '+view,font=f,fill='#25323e')
            pic=Image.open(folder/(view+'.png')).convert('RGB');pic.thumbnail((w,h),Image.Resampling.LANCZOS);im.paste(pic,(x+(w-pic.width)//2,y+28+(h-pic.height)//2))
    im.save(out)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--qa',type=Path,required=True);p.add_argument('--before',type=Path,required=True,help='parent of before-soft and before-contrast folders');p.add_argument('--pro-scale',type=Path,help='Pro rendered in the same Max framing (rear/front)');a=p.parse_args();qa=a.qa;root=a.before
    for rig in ('soft','contrast'):
        sheet([('v1',root/('before-'+rig)),('v2',qa/('desert-off-'+rig))],['rear-3q','camera','camera-edge'],qa/('comparison-'+rig+'.png'),(480,600))
        sheet([(c,qa/(c+'-off-'+rig)) for c in ('desert','natural','white','black')],['rear','rear-3q'],qa/('colors-'+rig+'.png'))
        sheet([(c,qa/(c+'-on-'+rig)) for c in ('desert','natural','white','black')],['front','front-3q'],qa/('lit-'+rig+'.png'))
        sheet([('v1',root/('before-'+rig)),('v2',qa/('desert-off-'+rig))],['port','buttons','sim','camera-control','screen-detail'],qa/('edges-'+rig+'.png'),(480,600))
        views=['rear','front','rear-3q','front-3q','power-side','volume-side','top','bottom']
        w,h=320,400;im=Image.new('RGB',(4*w,2*(h+28)),'#f2f3f5');d=ImageDraw.Draw(im);f=ImageFont.truetype(FONT,16)
        for i,v in enumerate(views):
            x,y=(i%4)*w,(i//4)*(h+28);d.text((x+10,y+5),v,font=f,fill='#25323e');pic=Image.open(qa/('desert-off-'+rig)/(v+'.png')).convert('RGB');pic.thumbnail((w,h),Image.Resampling.LANCZOS);im.paste(pic,(x+(w-pic.width)//2,y+28+(h-pic.height)//2))
        im.save(qa/('body-'+rig+'.png'))
    if a.pro_scale:
        sheet([('16 Pro',a.pro_scale),('16 Pro Max',qa/'desert-off-soft')],['rear','front'],qa/'same-scale.png',(320,400))
    print('Audit sheets created.')

if __name__=='__main__':main()
