/* Chalk desktop components, BSD-2-Clause. Native Xlib, no toolkit. */
#define _DEFAULT_SOURCE
#define _NETBSD_SOURCE
#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <X11/Xutil.h>
#include <X11/keysym.h>
#include <sys/select.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <signal.h>
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>

typedef struct { const char *label, *id; } App;
static const App apps[] = {
    {"Ledger", "terminal"}, {"Files", "files"}, {"Firefox", "firefox"},
    {"Emacs", "emacs"}, {"Python", "python"}, {"Common Lisp", "lisp"},
    {"Scheme", "scheme"}, {"OCaml", "ocaml"}, {"Maxima", "maxima"},
    {"Octave", "octave"}, {"PARI/GP", "pari"}, {"Handbook", "handbook"},
    {"Laboratories", "labs"}, {"Workspace", "workspace"},
    {"Wi-Fi manager", "network"}, {"System diagnostics", "doctor"},
    {"Settings", "settings"}, {"Dillo", "dillo"}, {"Lynx", "lynx"}
};
static const App settings[] = {
    {"Apply Chalk decorations", "appearance"}, {"Apply window controls", "controls-apply"},
    {"Safe outline controls", "controls-safe"}, {"Network status", "network-status"},
    {"Graphics diagnostics", "graphics"}, {"System diagnostics", "doctor"},
    {"Advanced window preferences", "stock-settings"}, {"Rescue terminal", "stock-terminal"}
};
static Display *d;
static Window root, win;
static GC gc;
static int screen, width, height, panel, settings_mode;
static unsigned long bg, fg, accent, muted;
static Atom wmdelete, active_atom;
static char query[80];
static int rows[64], nrows, selected, first_row, visible_rows;
static Window tasks[32];
static int ntasks, task_start[32], task_end[32];
static int ignore_x(Display *display, XErrorEvent *err) { (void)display; (void)err; return 0; }
static Atom atom(const char *s) { return XInternAtom(d,s,False); }
static unsigned long color(const char *name, unsigned long fallback) {
    XColor exact, used;
    return XAllocNamedColor(d,DefaultColormap(d,screen),name,&used,&exact) ? used.pixel : fallback;
}
static void rect(int x,int y,int w,int h,unsigned long p) {
    if(w<=0||h<=0)return;
    XSetForeground(d,gc,p); XFillRectangle(d,win,gc,x,y,(unsigned)w,(unsigned)h);
}
static void label(int x,int y,const char *s,unsigned long p) {
    XSetForeground(d,gc,p); XDrawString(d,win,gc,x,y,s,(int)strlen(s));
}
static void run(const char *id) {
    pid_t p=fork();
    if(p==0) { close(ConnectionNumber(d)); execl("/usr/local/bin/csupdate","csupdate","launch",id,(char *)0); _exit(127); }
}
static unsigned char *property(Window w,Atom a,Atom type,unsigned long *n,int *fmt) {
    Atom actual; unsigned long rest; unsigned char *data=NULL;
    if(XGetWindowProperty(d,w,a,0,4096,False,type,&actual,fmt,n,&rest,&data)!=Success || actual==None) {
        if(data)XFree(data);
        return NULL;
    }
    return data;
}
static void title(Window w,char *out,size_t cap) {
    unsigned long n; int fmt;
    unsigned char *p=property(w,atom("_NET_WM_NAME"),AnyPropertyType,&n,&fmt);
    if(p&&fmt==8) { size_t len=n<cap-1?n:cap-1; memcpy(out,p,len);out[len]=0; XFree(p);return; }
    if(p)XFree(p);
    char *name=NULL;
    if(XFetchName(d,w,&name)&&name) { snprintf(out,cap,"%s",name); XFree(name); }
    else snprintf(out,cap,"Window");
}
static void activate(Window w) {
    XEvent e; memset(&e,0,sizeof e);
    e.xclient.type=ClientMessage;e.xclient.window=w;e.xclient.message_type=active_atom;e.xclient.format=32;
    e.xclient.data.l[0]=2;e.xclient.data.l[1]=CurrentTime;
    XSendEvent(d,root,False,SubstructureRedirectMask|SubstructureNotifyMask,&e);
}
static int link_up(void) {
    struct ifaddrs *all=NULL;
    int up=0;
    if(getifaddrs(&all)!=0)return 0;
    for(struct ifaddrs *p=all;p;p=p->ifa_next) {
        unsigned int flags=p->ifa_flags;
        if(p->ifa_addr && !(flags&IFF_LOOPBACK) && (flags&IFF_UP) && (flags&IFF_RUNNING) &&
            (p->ifa_addr->sa_family==AF_INET || p->ifa_addr->sa_family==AF_INET6)) {up=1;break;}
    }
    freeifaddrs(all);
    return up;
}
static int task_visible(Window w) {
    unsigned long n=0; int fmt=0; int visible=1;
    unsigned char *p=property(w,atom("_NET_WM_STATE"),XA_ATOM,&n,&fmt);
    if(p&&fmt==32) {
        Atom skip=atom("_NET_WM_STATE_SKIP_TASKBAR");
        for(unsigned long i=0;i<n;i++)if(((Atom*)p)[i]==skip)visible=0;
    }
    if(p)XFree(p);
    p=property(w,atom("_NET_WM_WINDOW_TYPE"),XA_ATOM,&n,&fmt);
    if(p&&fmt==32) {
        Atom dock=atom("_NET_WM_WINDOW_TYPE_DOCK"), desktop=atom("_NET_WM_WINDOW_TYPE_DESKTOP");
        for(unsigned long i=0;i<n;i++)if(((Atom*)p)[i]==dock||((Atom*)p)[i]==desktop)visible=0;
    }
    if(p)XFree(p);
    return visible;
}
static void draw_panel(void) {
    unsigned long n=0; int fmt=0;
    unsigned char *p=property(root,atom("_NET_CLIENT_LIST"),XA_WINDOW,&n,&fmt);
    unsigned long an=0; int af=0; unsigned char *a=property(root,active_atom,XA_WINDOW,&an,&af);
    Window active=(a&&af==32&&an)?((Window*)a)[0]:None;
    rect(0,0,width,height,bg);
    rect(0,0,100,height,accent); label(12,22,"CHALK",fg);
    label(112,22,"Ledger",fg);label(183,22,"Settings",fg);
    int x=264, end=width-225;ntasks=0;
    if(p&&fmt==32) {
        Window *list=(Window *)p;
        for(unsigned long i=0;i<n&&ntasks<32&&x+72<end;i++) {
            if(list[i]==win||!task_visible(list[i]))continue;
            char name[64]; title(list[i],name,sizeof name);
            name[13]=0; if(!name[0])continue;
            int w=100;if(x+w>end)w=end-x;
            tasks[ntasks]=list[i];task_start[ntasks]=x;task_end[ntasks]=x+w;ntasks++;
            rect(x,3,w-3,height-6,list[i]==active?accent:muted);
            label(x+5,22,name,fg);x+=w;
        }
    }
    if(p)XFree(p);
    if(a)XFree(a);
    time_t now=time(NULL);struct tm *t=localtime(&now);char clock[32]="--:--";
    if(t)strftime(clock,sizeof clock,"%H:%M",t);
    double load=0; (void)getloadavg(&load,1);
    char status[64];snprintf(status,sizeof status,"%s  load %.2f  %s",link_up()?"LINK":"OFF",load,clock);
    label(width-215,22,status,fg);XFlush(d);
}
static int match(const char *s,const char *q) {
    size_t n=strlen(q);if(!n)return 1;
    for(;*s;s++)if(!strncasecmp(s,q,n))return 1;
    return 0;
}
static const App *catalog(void) {return settings_mode?settings:apps;}
static void draw_menu(void) {
    const App *list=catalog();
    size_t count=settings_mode?sizeof settings/sizeof settings[0]:sizeof apps/sizeof apps[0];
    rect(0,0,width,height,bg);rect(0,0,width,46,accent);
    label(16,28,settings_mode?"CHALK / SETTINGS":"CHALK / APPLICATIONS",fg);
    char buf[128];snprintf(buf,sizeof buf,"Search: %s_",query);label(16,67,buf,fg);
    nrows=0;for(size_t i=0;i<count;i++)if(match(list[i].label,query))rows[nrows++]=(int)i;
    if(selected>=nrows)selected=nrows? nrows-1:0;
    visible_rows=(height-108)/24;
    if(visible_rows<1)visible_rows=1;
    if(selected<first_row)first_row=selected;
    if(selected>=first_row+visible_rows)first_row=selected-visible_rows+1;
    if(first_row<0)first_row=0;
    for(int i=first_row;i<nrows&&i<first_row+visible_rows;i++){
        int y=80+(i-first_row)*24;
        if(i==selected)rect(7,y,width-14,23,muted);
        label(16,y+16,list[rows[i]].label,fg);
    }
    if(nrows)snprintf(buf,sizeof buf,"%d-%d / %d   Enter: open   Esc: close",first_row+1,
        first_row+visible_rows<nrows?first_row+visible_rows:nrows,nrows);
    else snprintf(buf,sizeof buf,"No matching applications");
    label(16,height-10,buf,fg);
    XFlush(d);
}
int main(int argc,char **argv) {
    if(argc==2&&!strcmp(argv[1],"--version")){puts("Chalk desktop components 0.1");return 0;}
    if(argc!=2 || (strcmp(argv[1],"panel")&&strcmp(argv[1],"launcher")&&strcmp(argv[1],"settings")))return 2;
    panel=!strcmp(argv[1],"panel");settings_mode=!strcmp(argv[1],"settings");
    signal(SIGCHLD,SIG_IGN);
    d=XOpenDisplay(NULL);if(!d){fputs("Chalk: cannot open display\n",stderr);return 1;}
    XSetErrorHandler(ignore_x);
    screen=DefaultScreen(d);root=RootWindow(d,screen);
    int sw=DisplayWidth(d,screen),sh=DisplayHeight(d,screen);
    width=panel?sw:420;height=panel?34:550;
    if(!panel){if(width>sw)width=sw;if(height>sh)height=sh;}
    bg=color("#202936",BlackPixel(d,screen));fg=color("#f2f5fa",WhitePixel(d,screen));
    accent=color("#395b80",bg);muted=color("#343f50",bg);
    win=XCreateSimpleWindow(d,root,panel?0:(sw-width)/2,panel?0:(sh-height)/2,(unsigned)width,(unsigned)height,0,bg,bg);
    XStoreName(d,win,panel?"Chalk Panel":settings_mode?"Chalk Settings":"Chalk Launcher");
    XClassHint hint;hint.res_name=(char*)"chalk";hint.res_class=(char*)"Chalk";XSetClassHint(d,win,&hint);
    wmdelete=atom("WM_DELETE_WINDOW"); XSetWMProtocols(d,win,&wmdelete,1);
    active_atom=atom("_NET_ACTIVE_WINDOW");
    if(panel) {
        Atom owner=atom("_CHALK_PANEL_S0");
        XGrabServer(d);
        if(XGetSelectionOwner(d,owner)!=None){XUngrabServer(d);XCloseDisplay(d);return 0;}
        XSetSelectionOwner(d,owner,win,CurrentTime);XUngrabServer(d);
        Atom dock=atom("_NET_WM_WINDOW_TYPE_DOCK"),states[3]={atom("_NET_WM_STATE_ABOVE"),atom("_NET_WM_STATE_STICKY"),atom("_NET_WM_STATE_SKIP_TASKBAR")};
        unsigned long strut[4]={0,0,34,0},partial[12]={0,0,34,0,0,0,0,0,0,(unsigned long)(sw-1),0,0};
        XChangeProperty(d,win,atom("_NET_WM_WINDOW_TYPE"),XA_ATOM,32,PropModeReplace,(unsigned char*)&dock,1);
        XChangeProperty(d,win,atom("_NET_WM_STATE"),XA_ATOM,32,PropModeReplace,(unsigned char*)states,3);
        XChangeProperty(d,win,atom("_NET_WM_STRUT"),XA_CARDINAL,32,PropModeReplace,(unsigned char*)strut,4);
        XChangeProperty(d,win,atom("_NET_WM_STRUT_PARTIAL"),XA_CARDINAL,32,PropModeReplace,(unsigned char*)partial,12);
        XSelectInput(d,root,PropertyChangeMask);
    }
    XSelectInput(d,win,ExposureMask|ButtonPressMask|KeyPressMask|StructureNotifyMask);
    gc=XCreateGC(d,win,0,NULL);XMapRaised(d,win);XFlush(d);
    int running=1;
    while(running){
        while(XPending(d)){
            XEvent e;XNextEvent(d,&e);
            if(e.type==ClientMessage&&(Atom)e.xclient.data.l[0]==wmdelete){running=0;break;}
            if(e.type==DestroyNotify&&e.xdestroywindow.window==win){running=0;break;}
            if(e.type==ButtonPress){
                int x=e.xbutton.x,y=e.xbutton.y;
                if(panel&&e.xbutton.button==Button1){if(x<100)run("launcher");else if(x<175)run("terminal");else if(x<255)run("settings");else for(int i=0;i<ntasks;i++)if(x>=task_start[i]&&x<task_end[i])activate(tasks[i]);}
                else if(!panel&&e.xbutton.button==Button4){if(selected>0)selected--;}
                else if(!panel&&e.xbutton.button==Button5){if(selected+1<nrows)selected++;}
                else if(!panel&&e.xbutton.button==Button1&&y>=80&&(y-80)/24<visible_rows&&
                    first_row+(y-80)/24<nrows){run(catalog()[rows[first_row+(y-80)/24]].id);running=0;}
            }
            if(!panel&&e.type==KeyPress){
                KeySym k;char b[16];int len=XLookupString(&e.xkey,b,sizeof b,&k,NULL);size_t q=strlen(query);
                if(k==XK_Escape)running=0;
                else if(k==XK_Return&&nrows){run(catalog()[rows[selected]].id);running=0;}
                else if(k==XK_Home)selected=0;
                else if(k==XK_End&&nrows)selected=nrows-1;
                else if(k==XK_Prior){selected-=visible_rows;if(selected<0)selected=0;}
                else if(k==XK_Next&&nrows){selected+=visible_rows;if(selected>=nrows)selected=nrows-1;}
                else if(k==XK_Up&&selected>0)selected--;
                else if(k==XK_Down&&selected+1<nrows)selected++;
                else if(k==XK_BackSpace&&q){query[q-1]=0;selected=0;}
                else if(len==1&&isprint((unsigned char)b[0])&&q+1<sizeof query){query[q]=b[0];query[q+1]=0;selected=0;}
            }
            if(e.type==ConfigureNotify&&e.xconfigure.window==win){width=e.xconfigure.width;height=e.xconfigure.height;}
        }
        if(!running)break;
        if(panel)draw_panel();else draw_menu();
        fd_set fds;FD_ZERO(&fds);FD_SET(ConnectionNumber(d),&fds);
        struct timeval tick={1,0};(void)select(ConnectionNumber(d)+1,&fds,NULL,NULL,panel?&tick:NULL);
    }
    XFreeGC(d,gc);XCloseDisplay(d);return 0;
}
