"""Extract pose anchors from the masked RGB input on CPU."""

from pathlib import Path
import json
import sys

import numpy as np
from PIL import Image

from pose_helpers import in_mask, normalized_points


def visible_geometry(poses, mask):
    candidates = []
    for pose in poses:
        points = normalized_points([
            None if joint is None else dict(x=joint.x, y=joint.y)
            for joint in pose.body.keypoints
        ])
        candidates.append([point if point is not None and not in_mask(point, mask) else None for point in points])
    points = max(candidates, key=lambda row: sum(point is not None for point in row), default=[None] * 18)
    height, width = mask.shape
    pixels = [(point['x'] * width, point['y'] * height) for point in points if point is not None]
    if len(pixels) < 2:
        return points, [0, 0, width, height]
    y, x = np.where(mask)
    if x.size:
        pixels.extend([(int(x.min()), int(y.min())), (int(x.max()) + 1, int(y.max()) + 1)])
    x0, y0 = np.min(pixels, axis=0)
    x1, y1 = np.max(pixels, axis=0)
    pad = max(16, 0.1 * max(x1 - x0, y1 - y0))
    bbox = [max(0, x0 - pad), max(0, y0 - pad), min(width, x1 + pad), min(height, y1 + pad)]
    return points, [float(value) for value in bbox]


def main(directory):
    import torch
    from controlnet_aux import OpenposeDetector

    rgb = np.array(Image.open(directory / 'available_rgb.png').convert('RGB'))
    mask = np.array(Image.open(directory / 'mask.png').convert('L')) > 127
    if rgb.shape != (1024, 1024, 3) or mask.shape != rgb.shape[:2] or np.any(rgb[mask]):
        raise ValueError('Expected 1024x1024 RGB with a black masked region')
    torch.set_num_threads(8)
    detector = OpenposeDetector.from_pretrained('lllyasviel/ControlNet').to('cpu')
    with torch.no_grad():
        poses = detector.detect_poses(rgb, include_hand=False, include_face=False)
    points, bbox = visible_geometry(poses, mask)
    (directory / 'visible_pose.json').write_text(json.dumps(dict(points=points, bbox=bbox)), encoding='utf-8')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
