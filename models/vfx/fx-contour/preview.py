from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from model import render
from reference import original
OUT=Path('qa');OUT.mkdir(exist_ok=True)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
def bg(i,w=188,h=96):
    a=np.full((h,w,3),[(16,23,28),(245,245,245),(160,224,224),(16,23,28)][i],np.uint8)
    if i==3:
        for y in range(0,h,12):
            for x in range(0,w,12):
                a[y:y+11,x:x+11]=[(33,65,58),(112,165,148),(32,118,144),(210,187,94),(184,147,217)][(x//12+2*y//12)%5]
    return a

def comp(s,a):
    v=a[:,:,3,None].astype(float)/255
    return np.rint(s*(1-v)+a[:,:,:3]*v).astype(np.uint8)

shapes=[('ring',[(46.25,47.5)],20),('line',[(95.25,74.5),(119.5,25.25),(143.25,63.5),(173.5,23.5)],20)]
colors=['#65dfff','#ffca68','#d398ff','#65dfff']
sheet=Image.new('RGB',(5*198+8,4*130+28),'#10171c');d=ImageDraw.Draw(sheet)
for j,title in enumerate(('Source arithmetic','Border .65','Border 1.05','Border 1.45','Border 1.05 / alpha .65')):d.text((8+j*198,8),title,font=font,fill='#dce7f0')
for i in range(4):
    for j in range(5):
        s=bg(i);col=colors[i]
        for k,p,r in shapes:
            if j==0:s=original(s,k,p,radius=r,color=tuple(bytes.fromhex(col[1:])))
            else:s=comp(s,render((188,96),k,p,radius=r,border=[0,.65,1.05,1.45,1.05][j],opacity=.65 if j==4 else .85,color=col))
        sheet.paste(Image.fromarray(s),(8+j*198,30+i*130))
        d.text((8+j*198,128+i*130),['Dark','White','Cyan','Cell field'][i],font=font,fill='#dce7f0')
sheet.save(OUT/'variants.png')
