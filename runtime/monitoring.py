"""Read-only raw Spatial diagnostics, excluded from optimization."""
def spatial_monitor(readout,target,pixelmask):
    import torch
    import torch.nn.functional as F
    with torch.no_grad():
        error=(readout.float()-target).square().mean((0,1))
        masked=F.interpolate(pixelmask.float(),size=target.shape[-2:],mode='nearest')[0,0].bool()
        foreground=(target[0]+.5).amax(0)>10/255
        support=masked&foreground
        return dict(original_2d_raw_mse=float(error.mean()),mask_raw_mse=float(error[masked].mean()),
            mask_foreground_raw_mse=float(error[support].mean()) if bool(support.any()) else None,
            mask_foreground_pixels=int(support.sum()),display_clip_fraction=float(((readout<-.5)|(readout>.5)).float().mean()))
