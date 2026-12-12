"""Independent GLB inspection for S25+, reusing Samsung studio cameras."""
import argparse
import importlib.util
from pathlib import Path
from model import W,H,D
ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('s24_preview',ROOT.parent/'galaxy-s24'/'preview.py')
studio=importlib.util.module_from_spec(spec);spec.loader.exec_module(studio)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('glb',type=Path);p.add_argument('--out',type=Path,required=True);p.add_argument('--mode',choices=('views','edges','materials','palette'),default='views');a=p.parse_args()
    studio.render(a.glb,a.out,a.mode,dimensions=(W,H,D))
