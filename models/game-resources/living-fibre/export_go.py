"""Derive the native Canvas renderer using the unchanged R013 polygon adapter."""
from pathlib import Path
import importlib.util
SOURCE=Path(__file__).with_name('model.svg')
BASE=SOURCE.parent.parent/'mineral-substrate'/'export_go.py'
spec=importlib.util.spec_from_file_location('r013_export',BASE)
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
def generate():
    return base.generate(SOURCE).replace('R013/model.svg','R014/model.svg').replace('substrate','fibre').replace('Substrate','Fibre')
if __name__=='__main__':print(generate(),end='')
