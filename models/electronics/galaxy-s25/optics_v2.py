"""R010A candidate: common angular lattice and adaptive S25 optical meridians.
Coordinates are (radius, depth) in mm, relative to rear glass.
"""
import numpy as np


def reduce_profile(points, tolerance):
    p = np.asarray(points, dtype=float)
    def walk(a, b):
        if b <= a + 1:
            return [a, b]
        v = p[b] - p[a]
        d = float(v @ v)
        q = p[a+1:b] - p[a]
        t = np.clip(q @ v / d, 0, 1) if d else np.zeros(len(q))
        e = np.linalg.norm(q - t[:, None] * v, axis=1)
        k = a + 1 + int(e.argmax())
        return walk(a, k)[:-1] + walk(k, b) if e.max() > tolerance else [a, b]
    return [tuple(p[i]) for i in walk(0, len(p)-1)]


def camera_profiles(pupil, *, dense=False):
    if not 0 < pupil < 3.10:
        raise ValueError('invalid pupil radius')
    def curve(points, tolerance=.0025):
        return list(points) if dense else reduce_profile(points, tolerance)
    shoulder, outer = 3.10, 5.42
    well = []
    for r in np.linspace(outer, shoulder, 65):
        t = (r-shoulder)/(outer-shoulder)
        u = min(1., t/.46)
        well.append((r, 1.32 + .06*t + .32*u*u*(3-2*u)))
    cone = [(r, 1.32 - .12*((shoulder-r)/(shoulder-pupil))**2)
            for r in np.linspace(shoulder, pupil, 49)]
    dome = [(r, 1.20 + .33*(1-(r/pupil)**2))
            for r in np.linspace(pupil, 0, 49)]
    return {
        'base gasket': [(5.9,-.025),(7.02,-.025),(7.08,.025),(7.08,.14),(5.9,.14)],
        'anodised sidewall': [(5.9,.14),(7.02,.14),(7.10,.19),(7.12,.28),(7.12,1.42),(7.10,1.48),(5.9,1.48)],
        'black crown': [(5.42,1.48),(7.10,1.48),(7.20,1.53),(7.18,1.65),(7.10,1.75),(6.98,1.82),(6.86,1.85),(5.66,1.85),(5.51,1.80),(5.42,1.70)],
        'optical backing': [(0,.50),(5.9,.50),(5.9,.64),(0,.64)],
        'optical stack': [(shoulder,.64),(outer,.64)] + curve(well),
        'inner optical cone': [(pupil,.64),(shoulder,.64)] + curve(cone,.0006),
        'convex pupil': [(0,.64),(pupil,.64)] + curve(dome,.0018),
    }


def angular_segments(dense=False):
    return 168 if dense else 96
