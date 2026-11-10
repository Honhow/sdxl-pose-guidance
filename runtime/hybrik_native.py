"""Actual existing-HybrIK inference and native geometry parity; no SDXL/NRDF execution."""
from pathlib import Path
import argparse,functools,inspect,os,socket,sys
import numpy as np
from common import PACKAGE,read_json,write_json,digest
from geometry import qmat,mquat,axis_angle,fk,project,PARENTS

def block_network():
    def denied(*a,**k):raise RuntimeError('Network disabled: existing local models only')
    socket.create_connection=denied;socket.socket.connect=denied;socket.socket.connect_ex=denied

def precision(torch):
    matmul=torch.backends.cuda.matmul;cudnn=torch.backends.cudnn
    conv=getattr(cudnn,'conv',None)
    if hasattr(matmul,'fp32_precision') and conv is not None and hasattr(conv,'fp32_precision'):
        matmul.fp32_precision='ieee';conv.fp32_precision='ieee';mode='new precision API; IEEE'
    else:
        matmul.allow_tf32=False;cudnn.allow_tf32=False;mode='legacy precision API; TF32 off'
    cudnn.benchmark=False
    return mode

def make_model(asset,torch):
    import torchvision.models as tv
    from hybrik.models import builder
    from hybrik.utils.config import update_config
    from hybrik.utils.presets import SimpleTransform3DSMPLCam
    from easydict import EasyDict as edict
    cfg=update_config(asset['config']);kind=cfg.MODEL.TYPE
    if kind not in ('HRNetSMPLCam','Simple3DPoseBaseSMPLCam'):
        raise RuntimeError('Unsupported camera-model architecture '+str(kind)+'; refusing to invent a camera adapter')
    suppressed=[];originals={}
    for name in ('resnet18','resnet34','resnet50','resnet101'):
        if not hasattr(tv,name):continue
        fn=getattr(tv,name);originals[name]=fn
        def wrapper(*args,_fn=fn,_name=name,**kwargs):
            # Complete checkpoint is loaded strictly below; temporary ImageNet initialization is unused.
            suppressed.append(_name);kwargs.pop('weights',None);kwargs.pop('pretrained',None)
            if 'weights' in inspect.signature(_fn).parameters:kwargs['weights']=None
            else:kwargs['pretrained']=False
            return _fn(*args,**kwargs)
        setattr(tv,name,wrapper)
    old_hr=getattr(cfg.MODEL,'HR_PRETRAINED',None)
    if old_hr is not None:cfg.MODEL.HR_PRETRAINED=''
    try:model=builder.build_sppe(cfg.MODEL)
    finally:
        for name,fn in originals.items():setattr(tv,name,fn)
    kwargs={'map_location':'cpu'}
    if 'weights_only' in inspect.signature(torch.load).parameters:kwargs['weights_only']=False
    checkpoint=torch.load(asset['checkpoint'],**kwargs)
    if isinstance(checkpoint,dict) and 'model' in checkpoint:state=checkpoint['model']
    elif isinstance(checkpoint,dict) and 'state_dict' in checkpoint:state=checkpoint['state_dict']
    else:state=checkpoint
    if not isinstance(state,dict) or not state:raise RuntimeError('Unsupported checkpoint container')
    if all(k.startswith('module.') for k in state):state={k[7:]:v for k,v in state.items()}
    result=model.load_state_dict(state,strict=True)
    model.eval()
    for p in model.parameters():p.requires_grad_(False)
    model=model.cuda().float()
    bbox_shape=list(getattr(cfg.MODEL,'BBOX_3D_SHAPE',(2000,2000,2000)))
    bbox_shape=[float(v)*.001 for v in bbox_shape]
    dummy=edict(joint_pairs_17=None,joint_pairs_24=None,joint_pairs_29=None,bbox_3d_shape=bbox_shape)
    transform=SimpleTransform3DSMPLCam(dummy,scale_factor=cfg.DATASET.SCALE_FACTOR,color_factor=cfg.DATASET.COLOR_FACTOR,
        occlusion=cfg.DATASET.OCCLUSION,input_size=cfg.MODEL.IMAGE_SIZE,output_size=cfg.MODEL.HEATMAP_SIZE,
        depth_dim=cfg.MODEL.EXTRA.DEPTH_DIM,bbox_3d_shape=bbox_shape,rot=cfg.DATASET.ROT_FACTOR,
        sigma=cfg.MODEL.EXTRA.SIGMA,train=False,add_dpg=False,loss_type=cfg.LOSS['TYPE'])
    return model,transform,dict(model_type=kind,strict_checkpoint_load=True,
        temporary_backbone_pretraining_suppressed=suppressed,temporary_hr_pretrained_path=old_hr,
        missing_keys=list(result.missing_keys),unexpected_keys=list(result.unexpected_keys),
        config_image_size=list(cfg.MODEL.IMAGE_SIZE))
