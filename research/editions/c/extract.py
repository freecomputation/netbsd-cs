from pathlib import Path
import re
p=Path('workbench')
p.mkdir(exist_ok=True)
pieces={}
for f in Path('source').read_text().split('@')[1:]:
 name,body=f.split('\n',1)
 file=p/name
 file.parent.mkdir(exist_ok=True)
 items=body.rstrip().split('\n%\n')
 for i,item in enumerate(items,1): pieces[name+str(i)]=item
 file.write_text('\n\n'.join(items)+'\n')
