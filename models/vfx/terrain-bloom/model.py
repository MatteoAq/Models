"""R020 terrain bloom: deterministic, mask-aware display-space light."""
import argparse
import math
from pathlib import Path
import numpy as np
import cv2
from PIL import Image


def _inputs(scene, emit, protect):
    if not isinstance(scene, np.ndarray) or scene.dtype != np.uint8 or scene.ndim != 3 or scene.shape[2] != 3 or min(scene.shape[:2]) < 1:
        raise ValueError('scene must be a nonempty uint8 HxWx3 RGB array')
    for mask in (emit, protect):
        if mask is not None and (not isinstance(mask, np.ndarray) or mask.dtype != np.bool_ or mask.shape != scene.shape[:2]):
            raise ValueError('masks must be bool HxW arrays')
    if emit is None:
        raise ValueError('emission mask required')
    return emit if protect is None else emit | protect


def light(scene, emit, protect=None, *, radius=2.6, strength=0.65):
    """Return float32 RGB additive contribution (0..255 units), not RGBA.

    radius is the near-lobe sigma in screen pixels. Zero outside the frame.
    Only selected emitters generate light (emit takes precedence if masks overlap);
    all emitter and protected pixels
    are excluded from the output. Add and clamp to reproduce the composite.
    """
    blocked = _inputs(scene, emit, protect)
    if not math.isfinite(radius) or not 0.6 <= radius <= 32 or not math.isfinite(strength) or not 0 <= strength <= 3:
        raise ValueError('radius must be 0.6..32 and strength 0..3')
    if strength == 0 or not emit.any() or blocked.all():
        return np.zeros(scene.shape, np.float32)
    source = scene.astype(np.float32) * emit[..., None]
    # Two normalized lobes: compact coloured edge, softer surrounding spill.
    def blur(sigma):
        half = int(3.5*sigma+0.5)
        kernel = cv2.getGaussianKernel(2*half+1, sigma, cv2.CV_32F)
        return cv2.sepFilter2D(source, -1, kernel, kernel, borderType=cv2.BORDER_CONSTANT)
    near = blur(radius)
    far = blur(radius*2.15)
    near *= np.float32(0.78*strength)
    near += far * np.float32(0.22*strength)
    near[blocked] = 0
    return near


def composite(scene, emit, protect=None, **params):
    delta = light(scene, emit, protect, **params)
    return np.clip(np.rint(scene.astype(np.float32)+delta), 0, 255).astype(np.uint8)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('scene', type=Path)
    p.add_argument('emit', type=Path, help='grayscale PNG; >=128 emits')
    p.add_argument('--protect', type=Path, help='grayscale PNG; >=128 preserves pixel; emission mask still takes precedence')
    p.add_argument('--radius', type=float, default=2.6)
    p.add_argument('--strength', type=float, default=0.65)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--light', type=Path, help='optional lossless float32 NPY additive layer')
    a = p.parse_args()
    scene = np.array(Image.open(a.scene).convert('RGB'))
    def mask(path):
        return np.array(Image.open(path).convert('L')) >= 128
    delta = light(scene, mask(a.emit), mask(a.protect) if a.protect else None, radius=a.radius, strength=a.strength)
    result = np.clip(np.rint(scene.astype(np.float32)+delta), 0, 255).astype(np.uint8)
    Image.fromarray(result).save(a.out)
    if a.light:
        np.save(a.light, delta, allow_pickle=False)


if __name__ == '__main__':
    main()
