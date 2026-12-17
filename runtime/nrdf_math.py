"""Quaternion projection helpers adapted from NRDF (He et al., CVPR 2024)."""
# Upstream copyright (c) 2024 Yannan He, University of Tübingen.
# NRDF research-use terms are included in LICENSES/NRDF.txt.
import torch
import torch.nn.functional as F

def canonicalize_quat(q):
    """
    Quaternion convention: wxyz.
    Canonical sign: w >= 0.
    """
    return torch.where(
        q[..., 0:1] < 0,
        -q,
        q,
    )

def quaternion_hamilton_product(a, b):
    """
    Hamilton product for wxyz quaternions.

    a, b: [..., 4]
    """
    aw, ax, ay, az = (
        a[..., 0],
        a[..., 1],
        a[..., 2],
        a[..., 3],
    )

    bw, bx, by, bz = (
        b[..., 0],
        b[..., 1],
        b[..., 2],
        b[..., 3],
    )

    return torch.stack(
        (
            aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
        ),
        dim=-1,
    )

def egrad2rgrad(egrad, q, norm=True, norm_mode='joint'):
    """
    Project Euclidean gradient to quaternion tangent space,
    normalize per joint or across the supplied free joints of each sample.

    egrad: [B,21,4]
    q:     [B,21,4]
    """

    bs, n_joints, _ = q.shape

    # P = I - q q^T
    eye = torch.eye(
        4,
        device=q.device,
        dtype=q.dtype,
    )

    eye = eye.view(
        1, 1, 4, 4
    ).expand(
        bs, n_joints, 4, 4
    )

    qqt = torch.einsum(
        "...i,...j->...ij",
        q,
        q,
    )

    P = eye - qqt

    # Tangent projection.
    v = torch.einsum(
        "...ij,...j->...i",
        P,
        egrad,
    )

    if norm_mode not in ('joint', 'global'):
        raise ValueError(f'Invalid NRDF norm_mode: {norm_mode}')
    if norm and norm_mode == 'global':
        v = F.normalize(v, p=2, dim=(1, 2), eps=1e-12) * (n_joints ** 0.5)
    elif norm:
        # Official NRDF normalizes EACH JOINT independently.
        v = F.normalize(
            v,
            p=2,
            dim=-1,
            eps=1e-12,
        )

    # Same matrix used by official rdfgrad.py.
    rmat = torch.eye(
        4,
        device=q.device,
        dtype=q.dtype,
    ).view(
        1, 1, 4, 4
    ).repeat(
        bs, n_joints, 1, 1
    )

    rmat[:, :, 0, 0] = 0.0

    denom = 1.0 + q[:, :, 0]

    rmat[:, :, 1, 0] = (
        -q[:, :, 1] / denom
    )
    rmat[:, :, 2, 0] = (
        -q[:, :, 2] / denom
    )
    rmat[:, :, 3, 0] = (
        -q[:, :, 3] / denom
    )

    rgrad = torch.einsum(
        "...ij,...j->...i",
        rmat,
        v,
    )

    return rgrad

def exp_map(q, rgrad):
    """
    NRDF exponential map on unit quaternions.
    """

    alpha = torch.linalg.vector_norm(
        rgrad[..., 1:],
        dim=-1,
    )

    # Stable sin(alpha) / alpha.
    beta = torch.where(
        alpha > 0,
        torch.sin(alpha) /
        torch.clamp(alpha, min=1e-12),
        torch.ones_like(alpha),
    )

    exp_v = torch.ones_like(rgrad)

    exp_v[..., 0] = torch.cos(alpha)

    exp_v[..., 1:] = (
        rgrad[..., 1:]
        * beta.unsqueeze(-1)
    )

    prod = quaternion_hamilton_product(
        q,
        exp_v,
    )

    prod = F.normalize(
        prod,
        p=2,
        dim=-1,
        eps=1e-8,
    )

    prod = canonicalize_quat(prod)

    return prod

def nrdf_rdfgrad(
    egrad,
    q,
    dist,
    step_size=0.01,
    norm_mode='joint',
):
    """
    Official NRDF-style update:

        egrad
          -> tangent-space rgrad
          -> -step_size * dist * rgrad
          -> exp_map(q, rgrad)
    """

    rgrad = egrad2rgrad(
        egrad,
        q,
        norm=True,
        norm_mode=norm_mode,
    )

    rgrad = (
        -float(step_size)
        * dist
        * rgrad
    )

    return exp_map(
        q,
        rgrad,
    )

def nrdf_one_step_target(
    q,
    nrdf_model,
    step_size=0.01,
):
    """
    One official NRDF Riemannian projection step.

    Projection is detached from the RG graph.
    q_target becomes a stop-gradient target.
    """

    with torch.enable_grad():

        q0 = q.detach().to(
            dtype=torch.float32
        )

        q0 = F.normalize(
            q0,
            p=2,
            dim=-1,
            eps=1e-8,
        )

        q0 = canonicalize_quat(q0)

        q0.requires_grad_(True)

        # [B]
        dist = nrdf_model(q0)

        egrad = torch.autograd.grad(
            dist.sum(),
            q0,
            create_graph=False,
            retain_graph=False,
        )[0]

        q1 = nrdf_rdfgrad(
            egrad=egrad,
            q=q0,
            dist=dist.detach().reshape(
                -1, 1, 1
            ),
            step_size=step_size,
        )

    return (
        q1.detach(),
        dist.detach(),
    )
