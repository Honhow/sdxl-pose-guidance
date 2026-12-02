"""Run the shared all-step OpenPose evaluation for one add1 output folder."""
from pathlib import Path
import sys

import evaluate_uncorrected


if __name__ == '__main__':
    evaluate_uncorrected.ROOT = Path(sys.argv.pop(1)).resolve()
    import json
    with (evaluate_uncorrected.ROOT / 'protocol.json').open(encoding='utf-8') as stream:
        for label, _, _ in json.load(stream)['methods']:
            evaluate_uncorrected.LABELS[label] = label
    evaluate_uncorrected.main()
