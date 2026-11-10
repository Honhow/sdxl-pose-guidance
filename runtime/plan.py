"""Predeclared matched experiment; no learned 3D readout head."""
import numpy as np
VERSION='sdxl_hybrik_action6_s1_black_wider_v1'
PROMPT='a realistic photograph';NEGATIVE='';CFG=7.5
STRENGTH=1.;ACTUAL=100;LR=.02;FIELDS=('B','A')
METHODS=('baseline','spatial','projection_hybrik','projection_nrdf','direct_nrdf','nrdf_only')
ARMS=tuple(dict(tag=m+'_'+f,method=m,mode='noise',noise=f) for f in FIELDS for m in METHODS)
TEACHER_STEPS=20;TEACHER_ETA=.05;VISIBLE_WEIGHT=.1;VISIBLE_SLACK_PX=6.;VISIBLE_SCALE_PX=32.
LINE_SCALES=12
def pure_noise_initial(noise,init_noise_sigma):return noise*init_noise_sigma
def available_rgb(source,mask):
    out=source.copy();out[mask]=0;return out
def gates(i,method):return dict(active=0<=i<50 and method!='baseline')
