from extract import *
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from xml.sax.saxutils import escape
import glob,shutil
for a,b in [('R','Serif-Regular'),('I','Serif-Italic'),('B','Serif-Bold'),('M','Mono-Regular')]:
 fm.registerFont(TTFont(a,sorted(glob.glob('/usr/share/fonts/**/Liberation'+b+'.ttf',recursive=True))[0]))
fm.registerFontFamily('R',normal='R',bold='B',italic='I',boldItalic='I')
raw=Path('manuscript').read_text()
pages=[];chap=[];num=-1
for line in raw.splitlines():
 if line.startswith('#'):
  num+=1;ch=line[1:];chap.append((num,ch,len(pages)+1));sec=0
 elif line.startswith(':'):
  pages.append([num,ch,sec,line[1:],[]]);sec+=1
 elif line:pages[-1][-1].append(line)
p=Path('workbench')
c=canvas.Canvas(str(p/'C-at-Work.pdf'),pagesize=(504,684))
c.setTitle('C at Work on NetBSD');c.setAuthor('NetBSD-CS')
def put(x,y,s,font='R',size=12,mode=''):
 c.setFont(font,size)
 (c.drawRightString if mode=='r' else c.drawCentredString if mode=='c' else c.drawString)(x,y,s)
def center(y,s,f,z):put(252,y,s,f,z,'c')
center(517,'C at Work','B',42);center(473,'on NetBSD','R',32)
center(412,'Ten small programs, from a file copier','I',16);center(390,'to a kernel module','I',16)
center(113,'NETBSD-CS','R',12);center(91,'First edition     ·     NetBSD 11.1, amd64','R',11)
c.showPage()
pref=Path('preface').read_text()
def para(t,w=374,size=12,lead=15.5,ind=0):
 s=escape(t)
 s=re.sub('"([^"]+)"',lambda m:'<font name="M" size="%.2f">'%(size*.855)+m[1]+'</font>',s)
 return Paragraph(s,ParagraphStyle('p',fontName='R',fontSize=size,leading=lead,alignment=4,firstLineIndent=ind))
put(70,589,'Preface','B',22)
y=554
for t in pref.splitlines():
 a=para(t);y-=a.wrap(374,680)[1];a.drawOn(c,70,y);y-=8
assert y>45,y
c.showPage()
put(70,594,'Contents','B',22)
y=545
for n,h,i in chap:
 put(88,y,str(n),'R',14,'r');put(106,y,h,'R',14);put(431,y,str(i),'R',14,'r')
 c.linkRect('',str(i),(68,y-4,440,y+15),relative=0,thickness=0)
 y-=33
put(106,y,'Index','R',14);put(431,y,'56','R',14,'r')
c.linkRect('','index',(68,y-4,440,y+15),relative=0,thickness=0)
put(70,78,'The chapter titles above are links in the electronic edition.','I',11)
c.showPage()
put(64,563,'A note on the listings','B',16)
y=528
for t in ['A program extending over several pages is printed in order. Join the pieces in a single file. Blank lines have no meaning to the compiler. The archive contains the same pieces assembled for you.','Indented lines beginning with a command name are for the shell. No prompt is printed. A trailing backslash continues a shell command onto the next line. Type the backslash immediately before Return.','Read the examples at a normal user prompt. The last chapter belongs in a disposable virtual machine. Keep your working system and your notes outside it.','To read in MuPDF, press Space to advance, b to go back, and / to search. In a terminal use "less C-at-Work.txt". The page numbers printed in the text match the numbered pages of this book.']:
 a=para(t);y-=a.wrap(374,680)[1];a.drawOn(c,64,y);y-=10
c.showPage()
txt=['C AT WORK ON NETBSD\n\n'+pref,'\n'.join('%2d  %-44s %2d'%t for t in chap)]
used=[]
for i,(n,h,k,title,lines) in enumerate(pages,1):
 x=71 if i%2 else 59
 c.bookmarkPage(str(i))
 if not k:c.addOutlineEntry(str(n)+'   '+h,str(i),level=0)
 else:c.addOutlineEntry(title,str(i),level=1)
 def page(z,draw=False):
  y=617
  if not k:
   if draw:
    put(x,610,'Chapter '+str(n),'I',14)
    put(x,574,h,'B',24)
   y=546
  elif draw:
   put(x,641,h if i%2 else 'C at Work on NetBSD','I',11)
   put(x+374,641,str(i),'B',11,'r')
  if not k and draw:center(33,str(i),'R',11)
  if draw:put(x,y-15,('%d.%d    '%(n,k+1))+title,'B',15)
  y-=27
  last=False;wascode=False
  for l in lines:
   if l[0] in '@>':
    code=pieces[l[1:]] if l[0]=='@' else l[2:]
    if not wascode or l.startswith(('> cc ', '> make S=')):y-=5
    for row in code.split('\n'):
     size=min(10.4*z,358/max(1,fm.stringWidth(row,'M',1)))
     y-=12.55*z
     if draw:put(x+12,y+2,row,'M',size)
    wascode=l[0]!='@' or (l.startswith('@dot.c1'));last=False
    if not wascode:y-=7
   else:
    if wascode:y-=8
    wascode=False
    a=para(l,374,12*z,15.8*z,15 if last else 0)
    y-=a.wrap(374,680)[1]
    if draw:a.drawOn(c,x,y)
    last=True
  return y
 z=1
 while page(z)<50:z-=.01
 y=page(z,True)
 if z<.926 or y>219:print(i,title,round(z,2),round(y))
 c.showPage()
 import textwrap
 out=['\n%d   %s     (p. %d)\n%d.%d  %s\n'%(n,h,i,n,k+1,title)]
 for l in lines:
  if l.startswith('@'):used.append(l[1:]);out.append('\n'+pieces[l[1:]]+'\n')
  elif l.startswith('>'):out.append('  '+l[2:])
  else:out.append('\n'+textwrap.fill(l,71))
 txt.append('\n'.join(out))
assert list(pieces)==used
assert len(pages)==55
c.bookmarkPage('index')
c.addOutlineEntry('Index','index',level=0)
put(59,641,'C at Work on NetBSD','I',11)
put(433,641,'56','B',11,'r')
put(59,591,'Index','B',22)
idx=Path('index').read_text().splitlines()
txt.append('Index     (p. 56)\n\n'+'\n'.join(idx))
for j,line in enumerate(idx):
 x=59+194*(j//31);y=558-15.9*(j%31)
 assert fm.stringWidth(line,'R',11.4)<186
 put(x,y,line,'R',11.4)
 c.linkRect('',re.search(r'   (\d+)',line)[1],(x,y-2,x+180,y+11),relative=0,thickness=0)
c.showPage()
c.addPageLabel(0,style='ROMAN_LOWER',start=1)
c.addPageLabel(4,style='ARABIC',start=1)
extra=p/'short'
extra.mkdir(exist_ok=True)
for page,name in [(1,'wait'),(9,'names'),(13,'who'),(16,'trial'),(27,'replace'),(33,'pipe')]:
 rows=pages[page-1][-1]
 a=next(j for j,l in enumerate(rows) if l.startswith('> #include'))
 b=rows.index('> }',a)
 (extra/(name+'.c')).write_text('\n'.join(l[2:] for l in rows[a:b+1])+'\n')
c.save()
print(len(pages)+1,'numbered pages',len(raw.split()),'words',set(pieces)-set(used))
(p/'C-at-Work.txt').write_text('\n\n'.join(txt)+'\n')
for f in ('build.sh','test.sh'):shutil.copy(f,p)
