#!/usr/bin/env python3.13
"""Map the saved advisory matches to reverse dependencies in the local pkg database."""
from collections import Counter
import os
from pathlib import Path
import re
import subprocess
import sys


def info(*args):
    return subprocess.check_output(['pkg_info', *args], text=True,
                                   env=dict(PATH='/bin:/sbin:/usr/bin:/usr/sbin:/usr/pkg/sbin:/usr/pkg/bin',
                                            LC_ALL='C'))


def main():
    if os.geteuid() == 0 or os.uname().sysname != 'NetBSD':
        raise SystemExit('Use an ordinary NetBSD account.')
    if len(sys.argv) != 2:
        raise SystemExit('Usage: impact.py PRIVATE_ADVISORY_MATCHES')
    advisory = Path(sys.argv[1]).read_text().splitlines()
    matches = Counter()
    for line in advisory:
        m = re.match(r'^Package ([A-Za-z0-9][A-Za-z0-9._+-]+) ', line)
        if not m:
            raise SystemExit('Review the saved package report.')
        matches[m[1]] += 1
    installed = set(info('-e', '*').splitlines())
    explicit = {line.split()[0] for line in info('-u').splitlines() if line}
    reverse = {}
    for block in info('-R', '*').split('Information for ')[1:]:
        package, _, body = block.partition(':\n')
        body = body.replace('*** PACKAGE MAY NOT BE DELETED ***\n', '')
        reverse[package] = set(body.partition('Required by:\n')[2].split())
    if (installed != reverse.keys() or not explicit <= installed or not matches.keys() <= installed or
            any(not deps <= installed for deps in reverse.values())):
        raise SystemExit('Review changed package state and refresh the signed audit.')
    print('installed_version', 'advisory_lines', 'explicit_install', 'direct_count',
          'all_dependents_count', 'direct_dependents', sep='\t')
    for package, count in sorted(matches.items()):
        pending = [package]
        reached = set()
        while pending:
            item = pending.pop()
            if item not in reached:
                reached.add(item)
                pending.extend(reverse[item])
        print(package, count, 'yes' if package in explicit else 'no', len(reverse[package]),
              len(reached)-1, ','.join(sorted(reverse[package])), sep='\t')


if __name__ == '__main__':
    main()
