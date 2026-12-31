from pathlib import Path
import re, sys, textwrap
root=Path('unix')
src=root/'src'
src.mkdir(parents=True, exist_ok=True)
code=dict(re.findall(r'^## ([\w.]+)\n\n\x60{3}\w*\n(.*?)^\x60{3}', Path('listings.md').read_text(),re.M|re.S))
assert len(code)==29
for name,body in code.items(): (src/name).write_text(body)
if '--source' in sys.argv: sys.exit()
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
for key,font in [('R','Serif'),('B','Sans-Bold'),('M','SansMono')]:
    pm.registerFont(TTFont(key,'/usr/share/fonts/truetype/dejavu/DejaVu'+font+'.ttf'))
ink='#162c3d'; sea='#006862'; red='#99381b'; white='#ffffff'; light='#eef4f2'
book='UNIX at the Terminal'
c=Canvas(str(root/'UNIX.pdf'),pagesize=(612,792))
c.setTitle(book);c.setAuthor('NetBSD-CS')
def rect(x,y,w,h,col):
    c.setFillColor(HexColor(col)); c.rect(x,y,w,h,fill=1,stroke=0)
def put(x,y,s,f='R',size=11,col=ink):
    assert x+pm.stringWidth(s,f,size)<604,(x,s)
    c.setFillColor(HexColor(col)); c.setFont(f,size); c.drawString(x,y,s)
def wrap(s,f='R',sz=11,w=503):
    line=''
    for word in s.split():
        if pm.stringWidth((line+' '+word).strip(),f,sz)>w:
            yield line
            line=''
        line=(line+' '+word).strip()
    yield line
def title(s,y):
    size=min(25,25*500/pm.stringWidth(s,'B',25))
    put(52,y,s,'B',size)
def page(label,heading):
    global y
    n=c.getPageNumber()
    c.bookmarkPage(str(n)); c.addOutlineEntry(heading,str(n))
    put(52,748,label.upper(),'B',9,sea)
    rect(52,733,508,1,sea)
    put(52,30,'NETBSD-CS    /    UNIX AT THE TERMINAL','M',9,sea)
    put(529,30,'%03d'%n,'B',10,red)
    title(heading,693);y=661
def para(s,sz=11):
    global y
    for line in wrap(s,sz=sz):
        put(52,y,line,'R',sz);y-=sz*1.42
    y-=10
def sub(s):
    global y
    put(52,y,s.upper(),'B',9.5,red);y-=19
def block(s,sz=10):
    global y
    lines=s.expandtabs(4).splitlines()
    dy=sz*1.35
    rect(52,y-len(lines)*dy+1,508,len(lines)*dy+12,light)
    for line in lines:
        put(62,y,line,'M',sz);y-=dy
    y-=19
def finish():
    assert y>=34,(c.getPageNumber(),y)
    c.showPage()
rect(0,0,612,792,ink)
put(53,724,'NETBSD-CS     /     FIELD EDITION  01','M',12,white)
rect(52,682,502,3,'#f0aa6f')
put(48,556,'UNIX','B',92,white)
put(52,490,'at the Terminal','R',51,white)
put(55,427,'Systems programming in C on NetBSD 11.1','R',20,'#96e6cd')
for i,s in enumerate(["$ printf 'X\\nY\\n' | ./count",'4 bytes, 2 newlines','$ echo $?','0']):
    put(56,315-i*28,s,'M',14,'#f0aa6f' if i%2==0 else white)
put(55,74,'27 EXPERIMENTS     /     3 PRACTICAL EXAMS     /     1 CAPSTONE','M',11,white)
c.showPage()
seen_notes=dict(line.split("|",1) for line in Path("reading.txt").read_text().splitlines())
chapters=[]
for part in Path('chapters.txt').read_text().strip().split('\n# '):
    h,*b=part.lstrip('# ').splitlines()
    key,heading,man=h.split('|')
    prose,cmd,seen,q,a='\n'.join(b).split('\n@')
    chapters.append((key,heading,man,prose,cmd,seen,q,a))
extras=[]
for part in Path('notes.txt').read_text().strip().split('\n# '):
    h,*s=part.lstrip('# ').splitlines()
    extras.append((h,s))
out=[book,'Systems programming in C on NetBSD 11.1','NetBSD-CS   /   Field edition 01','','CONTENTS']
def emit(s): out.extend(textwrap.wrap(s,74,break_on_hyphens=False)+[''])
page('Field edition 01   /   NetBSD 11.1 amd64','Contents')
for i,(_,h,*_) in enumerate(chapters,1):
    put(53,y,'%02d'%i,'M',10,red);put(86,y,h,'R',10.7)
    put(524,y,str(2+len(extras[:2])+2*i-1),'M',10,sea)
    c.linkRect('',str(3+2*i),(50,y-4,550,y+10),relative=0,thickness=0)
    out.append('%02d  %s'%(i,h))
    y-=17
y-=6
for s in ('03   First session and C survival guide','59   Practical exams and worked solutions','65   Lab answers, troubleshooting and index'):
    put(53,y,s,'B',10,sea);y-=18
finish()
def note(h,body):
    page('Desk reference   /   NetBSD 11.1',h)
    out.extend(['',h.upper(),''])
    for s in body:
        if s.startswith('>'):
            s=s[1:].replace('|~|','\n')
            block(s,9.7);out.extend([s,''])
        elif s.startswith('+'):
            sub(s[1:]);out.append(s[1:].upper())
        elif s: para(s,10.7);emit(s)
    finish()
for item in extras[:2]:note(*item)
for i,(key,h,man,prose,cmd,seen,q,a) in enumerate(chapters,1):
    page('Experiment %02d   /   %s.c'%(i,key),h)
    out.extend(['','='*72,'%02d  %s'%(i,h),'='*72,''])
    for s in prose.splitlines():
        if s:para(s,10.9);emit(s)
    sub('At the terminal');block(cmd,9.8)
    out.extend(['AT THE TERMINAL',cmd,''])
    para(seen,10.7);emit(seen)
    sub('Try it');para(q,10.6);emit('Try it. '+q)
    put(52,51,'MANUAL    '+man,'M',9,sea)
    out.extend(['Manual   '+man,'',key+'.c',code[key+'.c']])
    finish()
    page('Source %02d   /   Build with make %s'%(i,key),key+'.c')
    block(code[key+'.c'],min(10.1,426/max(1,len(code[key+'.c'].splitlines()))))
    sub('Read the listing')
    para('Find the line where '+seen_notes[key],10.5)
    emit('Read the listing. Find the line where '+seen_notes[key])
    finish()
for item in extras[2:8]:note(*item)
for j in range(0,27,5):
    page('Self-assessment   /   Compare after trying','Lab answers %02d through %02d'%(j+1,min(j+5,27)))
    out.extend(['','LAB ANSWERS %02d THROUGH %02d'%(j+1,min(j+5,27)),''])
    for i,(key,h,man,prose,cmd,seen,q,a) in enumerate(chapters[j:j+5],j+1):
        sub('%02d   %s'%(i,h));para(a,10.6);emit('%02d   %s'%(i,a))
    finish()
for item in extras[8:]:note(*item)
c.save()
(root/'UNIX.txt').write_text('\n'.join(out)+'\n')
print('pages',c.getPageNumber()-1,'words',len(' '.join(out).split()))
