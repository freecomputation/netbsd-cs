#!/usr/bin/env python3
from pathlib import Path
import sys
root = Path(sys.argv[1])
for rel, replacements in {
    "src/main.c": [('printf("Window Maker %s\\n", VERSION);', 'printf("Chalk 0.1 (Window Maker %s derivative)\\n", VERSION);')],
    "src/dialog.c": [('strbuf = "Window Maker";', 'strbuf = "Chalk";'), ('_("Restart Window Maker")', '_("Restart Chalk")')],
}.items():
    p = root / rel
    s = p.read_text()
    for old, new in replacements:
        if s.count(old) != 1:
            raise SystemExit(f"Unexpected upstream branding in {rel}: {old}")
        s = s.replace(old, new)
    p.write_text(s)
