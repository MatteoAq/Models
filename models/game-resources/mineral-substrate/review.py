"""Contact sheet from the actual QA raster outputs, not a game screenshot."""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BG = '#12171c'
RAISED = '#1b2229'
TEXT = '#e6e9ed'
MUTED = '#9caab6'
COLORS = ['#e2e9f2','#68ff91','#ffd65a','#52e6ff','#c799ff','#ff7053']
NAMES = ['Субстрат','Биоволокно','Контакт','Призма','Сплав','Термоядро']


def main():
    p=argparse.ArgumentParser();p.add_argument('qa',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--font',default='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf');a=p.parse_args()
    im=Image.new('RGB',(1160,810),BG); d=ImageDraw.Draw(im)
    fonts={n:ImageFont.truetype(a.font,n) for n in (12,14,16,18,22,32)}
    def text(x,y,s,n=16,c=TEXT):d.text((x,y),s,font=fonts[n],fill=c)
    def native(n,m):return Image.open(a.qa/'native'/f'{n}-{m}.png').convert('RGB')
    def put(icon,x,y,z=1):
        if z!=1:icon=icon.resize((icon.width*z,icon.height*z),Image.Resampling.NEAREST)
        if icon.mode=='RGBA': im.paste(icon,(x,y),icon)
        else:im.paste(icon,(x,y))
    text(32,24,'R013  /  ИГРОВЫЕ РЕСУРСЫ',14,MUTED)
    text(32,48,'Слоистый минеральный субстрат',32)
    text(32,91,'11 векторных граней · три слоя · исходная палитра Pixels',16,MUTED)
    d.line((32,126,1128,126),fill='#34414c')
    text(44,144,'Исходная форма',18);text(326,144,'Новая форма',18)
    put(native(256,0),42,170)
    put(Image.open(a.qa/'cairo-256.png').convert('RGBA'),322,170)
    d.line((608,145,608,424),fill='#34414c')
    text(632,144,'Контекст интерфейса',18)
    text(632,174,'Реконструкция строк, не снимок игры',14,MUTED)
    # Match the source's 24 px component slot and 16 px text scale.
    d.rectangle((632,207,1128,392),fill=RAISED)
    # The native fixture has BG baked in; use BG cells to avoid pretending
    # that the old antialiased edge can be recomposited exactly.
    d.rectangle((642,217,1118,382),fill=BG)
    for i,name in enumerate(NAMES):
        col=i//3; row=i%3; x=658+col*237;y=228+row*49
        put(native(24,6 if i==0 else i),x,y+5)
        text(x+34,y+3,name,16);text(x+34,y+24,['12 480','620','134','86','72','41'][i],14,COLORS[i])
    text(32,444,'Проверка малых размеров',22)
    text(32,475,'Оригинал и новая версия – нативный Go-стенд, увеличено ×4',14,MUTED)
    for i,n in enumerate((12,20,24,32)):
        x=180+i*236; text(x,505,f'{n} px',14,MUTED)
        for row,m in enumerate((0,6)):
            y=530+row*140
            icon=native(n,m); sz=n*4
            put(icon,x+(128-sz)//2,y+(128-sz)//2,4)
    text(32,581,'Было',16,MUTED);text(32,721,'Стало',16)
    # Keep the sheet self-contained and deterministic.
    a.output.parent.mkdir(parents=True,exist_ok=True);im.save(a.output)


if __name__=='__main__':main()
