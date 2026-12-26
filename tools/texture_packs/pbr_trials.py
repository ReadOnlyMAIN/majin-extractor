"""Generate OpenGL detail guides per bound albedo using the PBRnxt normal head."""
import sys
import json
from pathlib import Path
import torch
from PIL import Image
from normal_trials import ROOT, WEIGHTS, compare, digest

ROWS = json.loads(Path('output/texture-packs/map513-x4.json').read_text())['textures']
sys.path.append(str(ROOT.resolve()))
from pbrnxt_net import PbrNxtNet


class NormalHead:
    scale = 4

    def __init__(self):
        path = ROOT / 'pbrnxt_402236.pth'
        assert digest(path) == WEIGHTS[path.name]
        self.net = PbrNxtNet(hr_crop=512)
        self.net.load_state_dict(torch.load(path, weights_only=True, map_location='cpu'))
        self.net.eval().cuda().to(memory_format=torch.channels_last)

    def __call__(self, x):
        # Match PbrNxtNet.forward, skipping the three independent unused output heads.
        x = torch.roll(x, (x.size(2)//2, x.size(3)//2), (2, 3))
        x = torch.nn.functional.pad(x, (16,)*4, 'circular')
        features = torch.cat((x, self.net.gen(x)), dim=1)
        n = self.net.ups[1](features)[:, :, 64:-64, 64:-64].float()
        n = torch.roll(n, (-n.size(2)//2, -n.size(3)//2), (2, 3))
        return .5 + .5*torch.nn.functional.normalize(n*2-1, dim=1)


if __name__ == '__main__':
    compare.TILE = 256
    model = NormalHead()
    cache = {digest(p):p for p in ROOT.parent.glob('texture-packs/cache/*-q85.webp')}
    bound = {u['ddm'] for row in ROWS if row['role']=='normal' for u in row['uses']}
    for i, row in enumerate(ROWS):
        target = ROOT / f'{i}-pbr.png'
        if row['role'] != 'color' or target.exists() or not any(u['ddm'] in bound for u in row['uses']):
            continue
        print('PBRnxt', i, flush=True)
        size = tuple(d//row['scale'] for d in (row['width'], row['height']))
        image = Image.open(cache[row['sha256']]).convert('RGB').resize(size, Image.Resampling.LANCZOS)
        with torch.autocast('cuda', dtype=torch.bfloat16):
            result = compare.upscale(model, image)
        print(result.getextrema(), flush=True)
        result.save(target.with_suffix('.tmp'), format='PNG', compress_level=1)
        target.with_suffix('.tmp').replace(target)
