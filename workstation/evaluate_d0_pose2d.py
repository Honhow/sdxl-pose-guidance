"""Use the shared RGB/OpenPose evaluator for D0, with a CPU offline preflight."""

import os
from pathlib import Path
import sys


if __name__ == '__main__':
    if sys.argv[1:] == ['--preflight']:
        if os.environ.get('HF_HUB_OFFLINE') != '1' or not os.environ.get('HF_HOME'):
            raise RuntimeError('OpenPose preflight requires the configured offline Hugging Face cache')
        from controlnet_aux import OpenposeDetector

        OpenposeDetector.from_pretrained('lllyasviel/ControlNet').to('cpu')
        print('OpenPose offline model loaded on CPU', flush=True)
    else:
        import evaluate_uncorrected

        evaluate_uncorrected.ROOT = Path(sys.argv.pop(1)).resolve()
        evaluate_uncorrected.LABELS.update(D0_off='D0 Official', D0_P2b='D0 P2b', D0_P2f='D0 P2f')
        evaluate_uncorrected.main()
