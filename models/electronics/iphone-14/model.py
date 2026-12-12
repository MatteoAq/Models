"""R003: iPhone 14 external visual proxy (international SIM-tray layout).
Independent measured profile for the notched flat-frame phone generator.
All dimensions in mm; exported glTF metres, Y-up. No copied CAD or art.
"""
import argparse
import importlib.util
from pathlib import Path
import numpy as np
import trimesh

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('r002_family',ROOT.parent/'iphone-13'/'model.py')
family=importlib.util.module_from_spec(spec);spec.loader.exec_module(family)
W,H,D=71.52,146.71,7.80
DW,DH=64.58,139.77
COLORS={
    'purple':((224,219,232),(183,176,194)),
    'blue':((177,199,218),(133,164,188)),
    'midnight':((26,31,37),(34,42,50)),
    'starlight':((239,235,226),(207,199,185)),
    'red':((203,30,44),(178,33,45)),
    'yellow':((248,226,112),(218,192,103)),
}
# Apple drawing dated 2022-09-21, detail A/B/D; approximate secondary radii.
# Camera plateau has a broad sloped transition to the larger 14.38 mm rims.
# Body profile follows the measured thickness and flat central sidewall.
PROFILE=family.PhoneProfile(
    dimensions=(W,H,D), display=(DW,DH), colors=COLORS,
    notch=(26.79,5.58,3.72,.82), corner=11.1,
    frame_profile=((-3.82,1.05),(-3.79,.49),(-3.54,.14),(-3.14,.07),(-2.71,0),
                   (2.71,0),(3.14,.07),(3.54,.14),(3.79,.49),(3.82,1.05)),
    glass=(69.42,144.61,10.05,.08),
    port_x=(19.14,22.16,25.18,46.34,48.9775,51.615,54.2525,56.89),
    connector=(8.52,2.1,.98,2.4),
    lens_centers=((11.88,11.88),(24.63,24.63)),
    camera_bounds=(1.15,35.90,34.75,10.7), camera_height=1.85,
    plateau_profile=((-0.018,.12),(.025,0),(.16,.18),(.44,.58),(.85,1.22),
                     (1.26,1.87),(1.60,2.18),(1.78,2.32),(1.85,2.35)),
    lens_radius=7.19,lens_height=1.57,
    flash=(26.30,10.21),microphone=(10.62,25.89,1.05),
    receiver=(11.95,.36,1.56,.075),
    control_positions=(52.53,45.43,59.63,31.98,110.04),
    control_lengths=(18.34,11.84,11.84,5.92,15.94),
    screws=(29.37-W/2,42.16-W/2),rear_roughness=.17,
    separated_display=True,
    antenna_bands=((1,0,58.8,.82),(1,0,-58.8,.82),(-1,0,58.8,.82),(-1,0,-58.8,.82),
                   (0,1,-23,.82),(0,-1,23,.82)),
    acoustic_grilles=True,
    # Dark optical cover with a curved surface and low-contrast internal pupil.
    # Rim max z=1.57 above the mesa; black baffle is recessed inside the lip.
    optics=(
        ('metal rim',((6.35,0),(6.93,0),(7.13,.14),(7.19,.34),(7.19,1.31),(7.08,1.49),(6.90,1.57),(6.52,1.57),(6.38,1.35),(6.35,.20)),None,0,.84,.19),
        ('dark baffle',((5.94,0),(6.50,0),(6.64,.12),(6.62,.36),(6.48,.46),(6.20,.46),(6.05,.34),(5.94,.14)),(7,10,14),.88,.18,.25),
        ('optical stack',((1.56,0),(6.23,0),(6.23,.035),(6.16,.10),(6.02,.16),(5.55,.20),(4.85,.245),(4.10,.28),(3.25,.31),(2.45,.335),(1.56,.35)),(6,9,15),1.03,.28,.10),
        ('inner glass',((0,0),(1.56,0),(1.56,.35),(1.33,.354),(.86,.36),(.40,.364),(0,.365)),(11,18,29),1.03,.25,.085),
    ),
)


def build(color='purple',screen='off'):
    return family.build(color,screen,profile=PROFILE)


def glb_scene(scene):
    return family.glb_scene(scene,profile=PROFILE)


def validate(scene):
    return family.validate(scene,profile=PROFILE)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--color',choices=COLORS,default='purple')
    p.add_argument('--screen',choices=('off','on'),default='off')
    p.add_argument('--out',type=Path,default=Path('exports/iphone14.glb'))
    a=p.parse_args();s=build(a.color,a.screen);validate(s)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_bytes(glb_scene(s).export(file_type='glb',include_normals=True))
    t=trimesh.load(a.out,force='scene')
    assert len(t.geometry)==len(s.geometry) and np.allclose(t.extents,s.extents[[0,2,1]],atol=1e-7)
    assert sum(len(m.faces) for m in t.geometry.values())==sum(len(m.faces) for m in s.geometry.values())
    print(a.out,a.out.stat().st_size,'bytes')

if __name__=='__main__':main()
