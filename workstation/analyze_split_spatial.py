"""Split Spatial metrics with reused B0 first and per-step visible/hidden Spatial drops.

python analyze_split_spatial.py BATCH [--source-pose-dir DIR] [--out DIR]
Both component observations bracket Spatial only (before Direct in V3/V4).
"""
from analyze_t4 import main

LABELS=('B0_sdxl_baseline','V1_split_l1','V2_split_l4','V3_direct_front_fullvis','V4_frozen_direct_fullvis')

if __name__=='__main__':
    main(labels=LABELS,prefix='split_spatial',early_label='V3_direct_front_fullvis',components=True)
