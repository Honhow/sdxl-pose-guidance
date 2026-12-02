"""Run the shared RGB/OpenPose evaluator for the two new T4a labels."""

from pathlib import Path
import sys

import evaluate_uncorrected


if __name__ == '__main__':
    evaluate_uncorrected.ROOT = Path(sys.argv.pop(1)).resolve()
    evaluate_uncorrected.LABELS.update(T4a_P2b='T4a P2b', T4a_P2f='T4a P2f')
    evaluate_uncorrected.main()
