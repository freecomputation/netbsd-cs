#!/usr/bin/env python3
import hashlib
from pathlib import Path
import runpy
import tempfile
from PIL import Image, ImageOps

source = Path('docs/assets/wallpaper.png')
digest = hashlib.sha256(source.read_bytes()).digest()
render = runpy.run_path('config/render-wallpaper.py')['render']
with tempfile.TemporaryDirectory() as work, Image.open(source) as original:
    for size in [(1280, 800), (1366, 768), (1600, 900), (1920, 1080), original.size]:
        target = Path(work) / 'render.ppm'
        render(source, target, size)
        with Image.open(target) as actual:
            assert actual.size == size and actual.mode == 'RGB'
            expected = ImageOps.fit(original.convert('RGB'), size, Image.Resampling.LANCZOS)
            assert actual.tobytes() == expected.tobytes()
            if size == original.size:
                assert actual.tobytes() == original.convert('RGB').tobytes()
    try:
        render(source, Path(work) / 'invalid.ppm', (0, 800))
    except ValueError:
        pass
    else:
        raise AssertionError('Invalid dimensions accepted')
assert hashlib.sha256(source.read_bytes()).digest() == digest
print('Wallpaper pixel and source integrity checks passed.')
