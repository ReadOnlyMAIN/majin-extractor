"""Extend the offline comparison without changing the shipped WebP packs."""
import base64
import hashlib
import io
import json
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from normal_vectors import reconstruct
from normal_review import OUT, DATA, ORIGINALS, measure

ROOT = OUT.parent / 'normal-models'
ROWS = json.loads((OUT.parent / 'texture-packs/map513-x4.json').read_text())['textures']
COLORS = {u['ddm']: i for i,r in enumerate(ROWS) if r['role']=='color' for u in r['uses']}
WEBP = {hashlib.sha256(p.read_bytes()).hexdigest():p for p in
        OUT.parent.glob('texture-packs/cache/*-q85.webp')}


def read_asset(key):
    return Image.open(io.BytesIO(base64.b64decode((DATA / (key+'.js')).read_bytes().split(b'base64,')[1].split(b'"')[0])))


def encode(image, key):
    stream = io.BytesIO()
    image.save(stream, format='PNG', compress_level=1)
    with (DATA / (key+'.js')).open('wb') as f:
        f.write(f'receive("{key}","data:image/png;base64,'.encode())
        f.write(base64.b64encode(stream.getbuffer()))
        f.write(b'")')


def gradients(image, size):
    # Compare signed XY finite differences after area averaging to the source grid.
    for channel in ('R','G'):
        x = np.asarray(image.getchannel(channel).convert('F').resize(size, Image.Resampling.BOX))
        for axis in (0,1):
            yield np.diff(x, axis=axis)


def detail(image, reference):
    dot = aa = bb = 0.
    for a,b in zip(gradients(reference, reference.size), gradients(image, reference.size)):
        dot += (a*b).sum(dtype=np.float64)
        aa += (a*a).sum(dtype=np.float64)
        bb += (b*b).sum(dtype=np.float64)
    return dict(agreement=round(float(dot/max(np.sqrt(aa*bb), 1e-10)), 6),
                contrast=round(float(np.sqrt(bb/max(aa, 1e-10))), 6))


def prepare(i):
    row = json.loads((ROOT / 'base.json').read_text())
    row = next(r for r in row if r['index']==i)
    versions = row['versions']
    ref = Image.open(ORIGINALS / row['name']).convert('RGB')
    for v in versions.values():
        v.update(detail(read_asset(v['id']), ref))
    target = versions.get('godot',versions['source'])['rms']

    def add(key, img, gain=1.):
        name = f'{i}-{key}'
        encode(img,name)
        versions[key] = dict(id=name,width=img.width,height=img.height,
                             rms=measure(img,ref.size),gain=gain,**detail(img,ref))

    colors = [COLORS[u['ddm']] for u in ROWS[i]['uses']]
    row['colors'] = {}
    for c in colors:
        color = ROWS[c]
        encode(Image.open(WEBP[color['sha256']]).convert('RGB'), f'color-{c}')
        row['colors'][str(c)] = dict(id=f'color-{c}', name=color['source'], material=color['uses'][0]['material'])
    for tag in ('bc','rg'):
        raw = Image.open(ROOT / f'{i}-{tag}.png')
        assert raw.size == tuple(d*4 for d in ref.size)
        for s in (2,4):
            img = raw if s==4 else raw.resize(tuple(d*2 for d in ref.size),Image.Resampling.LANCZOS)
            add(f'{tag}{s}',reconstruct(img))
            if tag=='bc':
                gain = target / max(versions[f'bc{s}']['rms'], 1e-6)
                add(f'fixed{s}',reconstruct(img,gain),gain)
    for c in colors:
        guide = Image.open(ROOT / f'{c}-pbr.png')
        hybrid = reconstruct(Image.open(ROOT / f'{i}-bc.png'),versions['fixed4']['gain'],guide)
        add(f'hybrid{c}4',hybrid)
        add(f'hybrid{c}2',reconstruct(hybrid.resize(tuple(d*2 for d in ref.size),Image.Resampling.LANCZOS)))
    (ROOT / f'{i}.json').write_text(json.dumps(row))
    print('Ready',i,flush=True)


if __name__ == '__main__':
    base = ROOT / 'base.json'
    if not base.exists():
        shutil.copyfile(OUT / 'metrics.json', base)
    ids = [r['index'] for r in json.loads(base.read_text())]
    if sys.argv[1:] == ['publish']:
        rows = [json.loads((ROOT / f'{i}.json').read_text()) for i in ids]
        blob = json.dumps(rows,indent=2)
        (OUT / 'metrics.json').write_text(blob)
        (OUT / 'normals.js').write_text('const maps='+blob)
        shutil.copyfile(Path(__file__).with_name('normal_review.html'),OUT/'index.html')
    else:
        with ProcessPoolExecutor(3) as pool:
            list(pool.map(prepare, list(map(int,sys.argv[1:])) or ids))
