import argparse,re
from pathlib import Path

def export(color='#e6e9ed'):
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',color):
        raise ValueError('color must be #RRGGBB')
    return Path(__file__).with_name('model.svg').read_text().replace('#e6e9ed',color.lower())

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--color',default='#e6e9ed');p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    try:a.out.write_text(export(a.color))
    except ValueError as e:p.error(str(e))
