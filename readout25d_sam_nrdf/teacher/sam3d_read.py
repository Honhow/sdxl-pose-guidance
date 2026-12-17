"""SAM 3D Body (dinov3, full inference, default FOV) with the fixed bbox on the masked images and, as reference, the originals. argv: ckpt_dir batch out.json"""
import json, sys
from pathlib import Path
import numpy as np, torch, cv2
K, batch, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
real = torch.load
def safe(*a, **k): k['weights_only'] = True; return real(*a, **k)
torch.load = safe
torch.cuda.set_per_process_memory_fraction(min(.9, 11*1024**3/torch.cuda.mem_get_info()[1]))
import sam_3d_body.build_models as bm
def load(model, sd, strict=False):
    r = model.load_state_dict(sd, strict=False); print('missing', len(r.missing_keys), r.missing_keys[:8], 'unexpected', len(r.unexpected_keys), r.unexpected_keys[:5], flush=True)
bm.load_state_dict = load
from sam_3d_body.sam_3d_body_estimator import SAM3DBodyEstimator
model, cfg = bm.load_sam_3d_body(str(K/'model.ckpt'), 'cuda', str(K/'mhr_model.pt')); est = SAM3DBodyEstimator(model, cfg)
from sam_3d_body.metadata.mhr70 import mhr_names as N
S = {16: 'left-shoulder', 18: 'left-elbow', 20: 'left-wrist', 17: 'right-shoulder', 19: 'right-elbow', 21: 'right-wrist', 1: 'left-hip', 4: 'left-knee', 7: 'left-ankle', 2: 'right-hip', 5: 'right-knee', 8: 'right-ankle'}
I = {j: N.index(n) for j, n in S.items()}; res = {}; V = {}
for row in json.loads((batch/'ready.json').read_text()):
    c = row['id']; res[c] = {}
    for kind, f in (('masked', batch/'runtime_inputs'/c/'available_rgb.png'),):
        im = cv2.cvtColor(cv2.imread(str(f)), cv2.COLOR_BGR2RGB); assert im.shape == (1024, 1024, 3)
        o = est.process_one_image(im, bboxes=np.array([row['bbox']], np.float32)); assert len(o) == 1; o = o[0]
        k2, k3 = np.asarray(o['pred_keypoints_2d'], float), np.asarray(o['pred_keypoints_3d'], float)+np.asarray(o['pred_cam_t'], float)
        f_ = float(np.ravel(o['focal_length'])[0]); gap = float(np.abs(k3[:, :2]/k3[:, 2:]*f_+512-k2)[:15].max())
        uv, xyz = np.full((24, 2), np.nan), np.full((24, 3), np.nan)
        for j, i in I.items(): uv[j], xyz[j] = k2[i], k3[i]
        res[c][kind] = dict(uv=uv.tolist(), xyz=xyz.tolist(), focal=f_, gap=gap, kp2d=k2.tolist(), kp3d=k3.tolist())
        if kind == 'masked': V[c] = (np.asarray(o['pred_vertices'])+np.asarray(o['pred_cam_t'])).astype('float32')
    print(c, 'gap', round(res[c]['masked']['gap'], 2), flush=True)
out.write_text(json.dumps(res)); np.savez(out.with_name('sam3d_verts.npz'), **V); print('DONE', len(res))