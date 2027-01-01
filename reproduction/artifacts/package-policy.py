#!/usr/pkg/bin/python3.13
"""Report NetBSD PaX settings and special file permissions in the saved pkgsrc archives."""
from collections import Counter
from pathlib import Path, PurePosixPath
import argparse
import csv
import hashlib
import io
import os
import re
import runpy
import struct
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parent
INVENTORY = 'ab0d1f8064a8160d312d3853a5919eacddc9c97048b3b2d4efb167ad0d76d1b5'
PREFIX_LIMIT = 65536
HEADER = struct.Struct('<16sHHIQQQIHHHHHH')
PROGRAM = struct.Struct('<IIQQQQQQ')
# NetBSD 11.1, sys/exec_elf.h. Record both explicit enables and disables.
FLAGS = ((1,'+mprotect'), (2,'-mprotect'), (4,'+segvguard'), (8,'-segvguard'),
         (16,'+aslr'), (32,'-aslr'))
COUNTS = ('regular','hard_link','symbolic_link','directory','set_uid','set_gid','group_write',
          'other_write','native_elf','pax_note','no_mprotect','no_aslr','no_segvguard','unread_note')


def require(ok, error):
    if not ok:
        raise ValueError(error)


def pax_segments(data, size, stream=None):
    """Read nonzero NetBSD PaX flags, including late PT_NOTE segments in shared objects."""
    if len(data)<HEADER.size or data[:7]!=b'\x7fELF\x02\x01\x01':
        return None
    fields=HEADER.unpack_from(data)
    if fields[1] not in (2,3) or fields[2]!=62:
        return None
    offset, stride, count=fields[5],fields[9],fields[10]
    if not count or stride!=PROGRAM.size or offset<HEADER.size or offset+count*stride>len(data):
        return 'unread'
    ranges=[]
    for index in range(count):
        header=PROGRAM.unpack_from(data,offset+index*stride)
        if header[0]==4 and header[5]:
            ranges.append((header[2],header[5]))
    result=[]
    last=0
    for start,length in sorted(ranges):
        end=start+length
        if start<last or end>size or length>PREFIX_LIMIT:
            return 'unread'
        last=end
        note=data[start:end]
        if end>len(data):
            if stream is None:
                return 'unread'
            stream.seek(max(start,len(data)))
            note+=stream.read(length-len(note))
        if len(note)!=length:
            return 'unread'
        pos,end=0,length
        while pos+12<=end:
            name_len,desc_len,kind=struct.unpack_from('<III',note,pos)
            name_start=pos+12
            desc_start=name_start+((name_len+3)&~3)
            pos=desc_start+((desc_len+3)&~3)
            if pos>end:
                return 'unread'
            if kind==3 and name_len==4 and note[name_start:name_start+4]==b'PaX\0':
                if desc_len!=4:
                    return 'unread'
                flags=struct.unpack_from('<I',note,desc_start)[0]
                if flags&~63:
                    return 'unread'
                result.extend(label for bit,label in FLAGS if flags&bit)
        if any(note[pos:end]):
            return 'unread'
    return tuple(result)


def inspect_entry(archive,member,counts):
    if member.issym():
        counts['symbolic_link']+=1
        return []
    if member.islnk():
        counts['hard_link']+=1
        return []
    require(member.isfile() or member.isdir(),'Unexpected package member type')
    flags=[]
    counts['regular' if member.isfile() else 'directory']+=1
    for mask,label in ((0o4000,'set_uid'),(0o2000,'set_gid'),(0o020,'group_write'),(0o002,'other_write')):
        if member.mode&mask:
            counts[label]+=1
            flags.append(label)
    if member.isfile() and member.size>=HEADER.size:
        with archive.extractfile(member) as f:
            data=f.read(HEADER.size)
            if data[:7]==b'\x7fELF\x02\x01\x01':
                data+=f.read(PREFIX_LIMIT-len(data))
                notes=pax_segments(data,member.size,f)
                if notes is not None:
                    counts['native_elf']+=1
                    if notes=='unread':
                        counts['unread_note']+=1
                        flags.append('unread_note')
                    elif notes:
                        counts['pax_note']+=1
                        for setting in set(notes):
                            if setting.startswith('-'):
                                counts['no_'+setting[1:]]+=1
                        flags.extend(notes)
    return flags


def inspect_package(filename, digests):
    require(filename.is_file() and not filename.is_symlink(),'Expected a regular package archive')
    name=filename.stem
    counts=Counter()
    details=[]
    with filename.open('rb') as src:
        hashes=(hashlib.sha256(),hashlib.sha512())
        while data:=src.read(1024**2):
            for h in hashes:
                h.update(data)
        require(tuple(h.hexdigest() for h in hashes)==digests,'Archive changed '+name)
        src.seek(0)
        # Parse only. No extraction to disk, package registration or execution of hooks.
        with tarfile.open(fileobj=src,mode='r:*',stream=True) as archive:
            for item in archive:
                if item.name.startswith('+'):
                    continue
                path=PurePosixPath(item.name)
                require(path.parts and not path.is_absolute() and '..' not in path.parts and
                        str(path)==item.name and not re.search(r'[\x00-\x1f\x7f]',item.name),
                        'Unexpected path in '+name)
                flags=inspect_entry(archive,item,counts)
                if flags:
                    details.append((item.name,format(item.mode&0o7777,'04o'),','.join(flags)))
    return counts,sorted(details)


def reports(rate):
    quarterly=runpy.run_path(str(ROOT/'quarterly.py'))
    items=quarterly['selection']()
    del items['pkg_summary.bz2']
    raw=quarterly['pinned'](ROOT/'catalog/inventory.tsv',INVENTORY)
    profiles={row['name']:row['profiles'] for row in csv.DictReader(io.StringIO(raw.decode('utf-8')),delimiter='\t')}
    require(set(profiles)=={name[:-4] for name in items},'Unexpected profile list')
    totals=Counter()
    summary=['\t'.join(('package','profiles',*COUNTS))+'\n']
    details=['package\tprofiles\tpath\tmode\tsettings\n']
    beginning=time.monotonic()
    used=0
    for i,(file,pins) in enumerate(items.items(),1):
        path=ROOT/'seed/cache/pkg'/file
        package=file[:-4]
        counts,entries=inspect_package(path,pins)
        totals.update(counts)
        fields=[package,profiles[package]]
        summary.append('\t'.join(fields+[str(counts[col]) for col in COUNTS])+'\n')
        details.extend('\t'.join((*fields,*row))+'\n' for row in entries)
        if i%50==0:
            print('Packages inspected',i,flush=True)
        if rate:
            used+=path.stat().st_size
            delay=beginning+used/(rate*2**20)-time.monotonic()
            if delay>0:
                time.sleep(delay)
    for col in COUNTS:
        print(col,totals[col])
    return {'package-policy.tsv':''.join(summary),'program-settings.tsv':''.join(details)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rate',type=int,default=0,help='soft limit on compressed archive MiB/s')
    parser.add_argument('--write',type=Path,help='create a new directory for the two reports instead of comparing them')
    args=parser.parse_args()
    require(os.geteuid()!=0 and args.rate>=0,'Use an ordinary account and a nonnegative rate')
    os.umask(0o077)
    if args.write:
        require(not os.path.lexists(args.write),'Choose a fresh directory')
    results=reports(args.rate)
    if args.write:
        args.write.mkdir(mode=0o700)
    for name,text in results.items():
        data=text.encode('utf-8')
        if args.write:
            with (args.write/name).open('xb') as f:
                f.write(data)
        else:
            path=ROOT/'validation'/name
            require(path.is_file() and not path.is_symlink() and path.read_bytes()==data,'Different report '+name)
    print('Package permission and PaX records '+('saved.' if args.write else 'matched.'))


if __name__=='__main__':
    try:
        main()
    except (ValueError,OSError,KeyError,tarfile.TarError,struct.error) as exc:
        sys.exit('Package policy review incomplete. '+str(exc))
