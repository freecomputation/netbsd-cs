#!/usr/bin/env python3
"""Prepare a full-size RGB PPM for Chalk; leave the source PNG untouched."""
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from PIL import Image, ImageOps


def render(source, target, size):
    if min(size) < 1 or max(size) > 8192 or size[0] * size[1] > 33554432:
        raise ValueError('Unsupported screen dimensions')
    with Image.open(source) as image:
        if image.format != 'PNG':
            raise ValueError('Expected the original PNG')
        result = ImageOps.fit(image.convert('RGB'), size, Image.Resampling.LANCZOS)
    target = Path(target)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
        name = tmp.name
        try:
            result.save(tmp, format='PPM')
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(name, target)
        finally:
            if os.path.exists(name):
                os.unlink(name)


def screen_size():
    info = subprocess.check_output(['/usr/X11R7/bin/xdpyinfo'], text=True)
    match = re.search(r'dimensions:\s+(\d+)x(\d+)\s+pixels', info)
    if not match:
        raise ValueError('Could not determine screen dimensions')
    return tuple(map(int, match.groups()))


def texture(source):
    width, height = screen_size()
    path = Path.home() / '.netbsd-cs-wallpaper' / f'{width}x{height}.ppm'
    render(source, path, (width, height))
    quoted = str(path).replace('\\', '\\\\').replace('"', '\\"')
    return f'(cpixmap, "{quoted}", "#28343b")'


def main():
    mode, source, *args = sys.argv[1:]
    if mode == 'render' and len(args) == 3:
        render(source, args[0], tuple(map(int, args[1:])))
    elif mode == 'style' and len(args) == 1:
        style = Path(args[0]).read_text()
        if style.count('  WorkspaceBack = ') != 1:
            raise ValueError('Expected exactly one background setting')
        print(re.sub(r'^  WorkspaceBack = .*;$', lambda _: '  WorkspaceBack = ' + texture(source) + ';', style, flags=re.M), end='')
    elif mode == 'seed' and not args:
        subprocess.run(['/usr/pkg/bin/wdwrite', 'WindowMaker', 'WorkspaceBack', texture(source)], check=True)
    else:
        raise ValueError('Invalid wallpaper arguments')


if __name__ == '__main__':
    main()
