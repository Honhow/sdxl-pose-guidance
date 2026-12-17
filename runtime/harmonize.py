"""CPU-only harmonic extension of the observed RGB offset."""
import cv2
import numpy as np

try:
    from scipy import sparse
    from scipy.sparse.linalg import spsolve
except ImportError:
    spsolve = None

VERSION = "1.0"
_LAP = np.array([[0, -1, 0], [-1, 4, -1], [0, -1, 0]], dtype=float)


def _laplace(x):
    # Replicating the centre at missing neighbours gives zero normal flux.
    return cv2.filter2D(x, -1, _LAP, borderType=cv2.BORDER_REPLICATE)


def _cg(rhs, unknown):
    """Solve each channel on the grid, keeping search vectors zero outside."""
    solution = np.zeros_like(rhs)
    for c in range(3):
        r = rhs[..., c].copy()
        p = r.copy()
        rr = np.sum(r * r)
        tol = rr * 1e-22
        if not rr:
            continue
        for _ in range(8 * sum(unknown.shape)):
            ap = _laplace(p)
            ap[~unknown] = 0
            alpha = rr / np.sum(p * ap)
            solution[..., c] += alpha * p
            r -= alpha * ap
            new = np.sum(r * r)
            if new <= tol:
                break
            p = r + (new / rr) * p
            rr = new
        else:
            raise RuntimeError("harmonic offset CG did not converge")
    return solution[unknown]


def _solve(field, unknown):
    rhs = -_laplace(field.astype(float))
    rhs[~unknown] = 0
    if spsolve is None:
        return _cg(rhs, unknown)

    # Build the grid Laplacian from horizontal and vertical edges, then
    # restrict to unknowns, retaining degrees from the full grid.
    grid = np.arange(unknown.size).reshape(unknown.shape)
    a = np.r_[grid[:-1].ravel(), grid[:, :-1].ravel()]
    b = np.r_[grid[1:].ravel(), grid[:, 1:].ravel()]
    ones = np.ones(a.size)
    lap = sparse.csr_matrix((np.r_[ones, ones, -ones, -ones],
                             (np.r_[a, b, a, b], np.r_[a, b, b, a])),
                            shape=(grid.size, grid.size))
    ids = grid[unknown]
    return spsolve(lap[ids][:, ids].tocsc(), rhs[unknown])


def poisson_harmonize(raw_rgb, source_rgb, mask):
    """Return uint8 RGB. Mask is boolean or binary with nonzero inside."""
    m = np.asarray(mask, dtype=bool)
    h, w = m.shape
    if raw_rgb.shape != (h, w, 3) or source_rgb.shape != raw_rgb.shape:
        raise ValueError("RGB and mask dimensions must match")
    out = source_rgb.astype(np.uint8, copy=True)
    if not m.any():
        return out
    outside = (~m).astype(np.float32)
    diff = (source_rgb.astype(np.float32) - raw_rgb) * outside[..., None]
    size = (max(1, w // 4), max(1, h // 4))
    den = cv2.resize(outside, size, interpolation=cv2.INTER_AREA)
    num = cv2.resize(diff, size, interpolation=cv2.INTER_AREA)
    unknown = den < 0.5
    if unknown.all():
        raise ValueError("no exterior cell for Dirichlet boundary")
    field = num / np.maximum(den, 1e-6)[..., None]
    field[unknown] = 0
    if unknown.any():
        field[unknown] = _solve(field, unknown)
    full = cv2.resize(field, (w, h), interpolation=cv2.INTER_CUBIC)
    out[m] = np.rint(np.clip(raw_rgb[m] + full[m], 0, 255)).astype(np.uint8)
    return out


def boundary_stats(img, source_rgb, mask, band=4):
    """Return nearest-exterior jump and mean RGB band shift in 0–255 units."""
    m = np.asarray(mask, dtype=bool)
    if not m.any() or m.all() or band < 1:
        raise ValueError("boundary statistics require both regions and positive band")
    # Exact Euclidean disk. Resolve ties by x then y as in scipy's EDT.
    offsets = range(-band, band + 1)
    disk = sorted((x*x + y*y, x, y) for x in offsets for y in offsets
                  if x*x + y*y <= band*band)
    kernel = np.zeros((2*band+1, 2*band+1), np.uint8)
    for _, x, y in disk:
        kernel[y+band, x+band] = 1
    inner = m & cv2.dilate((~m).astype(np.uint8), kernel).astype(bool)
    outer = ~m & cv2.dilate(m.astype(np.uint8), kernel).astype(bool)
    iy, ix = np.nonzero(inner)
    nearest = np.empty((iy.size, 3), dtype=np.uint8)
    pending = np.arange(iy.size)
    h, w = m.shape
    for _, dx, dy in disk:
        y, x = iy[pending] + dy, ix[pending] + dx
        valid = (y >= 0) & (y < h) & (x >= 0) & (x < w)
        valid[valid] = ~m[y[valid], x[valid]]
        nearest[pending[valid]] = source_rgb[y[valid], x[valid]]
        pending = pending[~valid]
        if not pending.size:
            break
    inside = img[inner].astype(float)
    return (float(np.abs(inside - nearest).mean()),
            float(np.abs(inside.mean(0) - source_rgb[outer].mean(0)).mean()))
