#!/usr/bin/env bash
# Check the preinstalled ws2 assets. Install only missing DPoser completion imports.
set -Eeuo pipefail
base=${POSE_HYPOTHESES_HOME:-/mnt/seagate10tb/haohong/pose_hypotheses}
base=$(realpath -e "$base")
case "${1:-}" in
    '') install=1 ;;
    --check) install=0 ;;
    *) echo 'Usage: setup_pose_hypotheses.sh [--check]' >&2; exit 2 ;;
esac
export CONDA_PKGS_DIRS="$base/cache/conda-pkgs" PIP_CACHE_DIR="$base/cache/pip"
export XDG_CACHE_HOME="$base/cache" TORCH_HOME="$base/cache/torch" HF_HOME="$base/cache/hf" TMPDIR="$base/tmp"
export PIP_CONFIG_FILE=/dev/null PIP_DISABLE_PIP_VERSION_CHECK=1 PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
mkdir -p "$CONDA_PKGS_DIRS" "$PIP_CACHE_DIR" "$TORCH_HOME" "$TMPDIR"
dposer="$base/envs/dposer/bin/python"
humr="$base/envs/humr/bin/python"
smplx="$HOME/HybrIK/model_files/smplx/SMPLX_NEUTRAL.npz"
smpl="$HOME/TokenHMR/data/body_models/smpl/SMPL_NEUTRAL.pkl"

require_file() {
    [[ -f "$1" ]] || { echo "Missing local asset: $1" >&2; exit 1; }
}
for file in "$dposer" "$humr" "$smplx" "$smpl" \
    "$base/DPoser-X/pretrained_models/body/BaseMLP/last.ckpt" \
    "$base/humr/data/ckpt/humr_best.ckpt" "$base/humr/data/ckpt/vitpose-h-multi-coco.pth" \
    "$base/humr/data/ckpt/bedlam_cliff_3dpw_ft_backbone.pth" \
    "$base/humr/data/utils/smpl_mean_params.npz" "$base/humr/data/utils/smplx2smpl.pkl"; do
    require_file "$file"
done

(
    cd "$base/DPoser-X"
    "$dposer" - "$install" <<'PY'
import importlib.util
import subprocess
import sys
import torch

if torch.__version__.split("+")[0] != "1.12.1" or torch.version.cuda != "11.3":
    raise SystemExit("DPoser requires the existing PyTorch 1.12.1 + CUDA 11.3 environment")
packages = {
    "numpy": "numpy<2", "scipy": "scipy", "tqdm": "tqdm",
    "ml_collections": "ml-collections==0.1.1", "torchgeometry": "torchgeometry==0.1.2",
    "smplx": "smplx==0.1.28", "absl": "absl-py", "yaml": "PyYAML",
    "contextlib2": "contextlib2", "six": "six",
}
missing = [pkg for name, pkg in packages.items() if importlib.util.find_spec(name) is None]
if missing:
    if sys.argv[1] == "0":
        raise SystemExit(f"DPoser completion dependencies missing: {missing}")
    # Torch and every already-installed package remain at their existing versions.
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", *missing], check=True)
PY
    "$dposer" - <<'PY'
from pathlib import Path
import numpy as np
import torch
import smplx
from configs.body.subvp.timefc import get_config
from lib.algorithms.advanced.model import create_model
from lib.algorithms.completion import DPoserComp
from lib.dataset.utils import Posenormalizer

config = get_config()
path = Path("data/body_data/body_normalizer") / (
    f"{config.data.rot_rep}_normalize{1 if config.data.min_max else 2}.pt")
if not path.is_file():
    raise SystemExit(f"Missing DPoser training normalizer: {path}")
torch.from_numpy(np.zeros(1, np.float32))
print("DPoser-X completion imports OK")
PY
)
(
    cd "$base/humr"
    "$humr" - <<'PY'
from easy_vitpose.model import ViTPose
from easy_vitpose.top_down_eval import keypoints_from_heatmaps
from smplx import SMPL
from train.dataset.demo_dataset import DetectDataset
from train.dataset.dataset import j2d_processing
from train.models.humr_model import Humr
print("HuMR and ViTPose-H imports OK")
PY
)
