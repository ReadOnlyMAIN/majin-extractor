"""Generate native 4x predictions. Keep model outputs separate from release packs."""
from pathlib import Path
from PIL import Image
import torch
from spandrel import ModelLoader
import compare
from production import digest

ROOT = Path('output/normal-models')
ROWS = [dict(source=row['name'], source_sha256=row['sha256'],
             role=row['uses'][0]['role'] if row['uses'] else 'normal',
             uses=row['uses']) for row in compare.ROWS]
WEIGHTS = {name: sha for sha, name in (line.split() for line in
           Path(__file__).with_name('normal_models.sha256').read_text().splitlines())}


def run():
    compare.TILE = 256
    for tag, name in [('bc', '4x-Normal-RG0-BC1.pth'), ('rg', '4x-Normal-RG0.pth')]:
        path = ROOT / name
        assert digest(path) == WEIGHTS[name]
        model = ModelLoader().load_from_state_dict(torch.load(path, map_location='cpu', weights_only=True)).eval().cuda()
        assert model.scale == 4
        for i in [10,14,30,36] + [j for j in range(len(ROWS)) if j not in (10,14,30,36)]:
            row = ROWS[i]
            target = ROOT / f'{i}-{tag}.png'
            if row['role'] != 'normal' or target.exists():
                continue
            print(tag, i, flush=True)
            src = compare.ROOT / 'originals' / row['source']
            assert digest(src) == row['source_sha256']
            image = Image.open(src).convert('RGB')
            image = Image.merge('RGB', (*image.split()[:2], Image.new('L', image.size)))
            with torch.autocast('cuda', dtype=torch.float16):
                result = compare.upscale(model, image)
            print(result.getextrema(), flush=True)
            result.save(target.with_suffix('.tmp'), format='PNG', compress_level=1)
            target.with_suffix('.tmp').replace(target)


if __name__ == '__main__':
    run()
