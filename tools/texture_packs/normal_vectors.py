"""Shared XY correction and optional detail reconstruction for tangent normals."""
import numpy as np
from PIL import Image, ImageFilter


def reconstruct(image, gain=1., guide=None):
    out = Image.new('RGB', image.size)
    if guide:
        assert guide.size == image.size
        low = guide.filter(ImageFilter.GaussianBlur(2))
    for y in range(0,image.height,128):
        box = (0,y,image.width,min(y+128,image.height))
        xy = (np.asarray(image.crop(box), dtype=np.float32)[:,:,:2]-127.5)*gain
        if guide:
            high = np.asarray(guide.crop(box), dtype=np.float32)-np.asarray(low.crop(box))
            xy += .35*high[:,:,:2]
        xy /= 127.5
        xy /= np.maximum(1.,np.sqrt((xy*xy).sum(axis=2,keepdims=True)))
        z = np.sqrt(np.maximum(0.,1.-(xy*xy).sum(axis=2,keepdims=True)))
        rgb = np.rint(127.5*(1+np.concatenate((xy,z),axis=2))).astype('uint8')
        out.paste(Image.fromarray(rgb),(0,y))
    return out
