"""SAM 3D Body mesh (camera coordinates) -> SMPL topology with Meta's barycentric map. argv: mhr_model.pt map.npz sam3d_verts.npz out.npz"""
import sys, numpy as np, torch
m = torch.jit.load(sys.argv[1], map_location='cpu'); z = np.load(sys.argv[2]); V = np.load(sys.argv[3])
F = None
for n, b in list(m.named_buffers())+list(m.named_parameters()):
    if b.ndim == 2 and b.shape[1] == 3 and not b.is_floating_point() and b.shape[0] > 36000: F = b.numpy(); print('faces', n, F.shape); break
v = {c: V[c] for c in V.files}; n = len(next(iter(v.values()))); assert F is not None and F.max() == n-1 and z['triangle_ids'].max() < len(F), (n, None if F is None else F.max())
np.savez(sys.argv[4], **{c: np.einsum('ijk,ij->ik', x[F[z['triangle_ids']]], z['baryc_coords']).astype('float32') for c, x in v.items()}); print('DONE', len(v), n)