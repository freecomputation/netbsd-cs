/* Chalk desktop components, BSD-2-Clause. Native Xlib, no toolkit. */
#define _DEFAULT_SOURCE
#define _NETBSD_SOURCE
#include <X11/Xlib.h>
#include <X11/Xatom.h>
#include <X11/Xutil.h>
#include <X11/keysym.h>
#include <cairo-xlib.h>
#include <pango/pangocairo.h>
#include <locale.h>
#include <sys/select.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <sys/types.h>
#include <unistd.h>
#include <signal.h>
#include <time.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <ctype.h>

#ifndef CSUPDATE_PATH
#define CSUPDATE_PATH "/usr/local/bin/csupdate"
#endif

typedef struct {
    const char *label, *id, *category, *detail;
} App;

static const App apps[] = {
    {"Ledger", "terminal", "SYSTEM", "Open the terminal and shell"},
    {"Files", "files", "SYSTEM", "Browse your home directory"},
    {"Image Viewer", "images", "MEDIA", "Open and browse photos with Viewnior"},
    {"Emacs", "emacs", "PROGRAMMING", "Edit source code and notes"},
    {"Python", "python", "PROGRAMMING", "Open the Python 3.13 interpreter"},
    {"Common Lisp", "lisp", "PROGRAMMING", "Open the SBCL interpreter"},
    {"Scheme", "scheme", "PROGRAMMING", "Open the GNU Guile interpreter"},
    {"OCaml", "ocaml", "PROGRAMMING", "Open the OCaml interactive session"},
    {"Maxima", "maxima", "MATHEMATICS", "Explore symbolic algebra"},
    {"Octave", "octave", "MATHEMATICS", "Open the numerical computing console"},
    {"PARI/GP", "pari", "MATHEMATICS", "Explore computational number theory"},
    {"Reading Room", "reading-room", "RESEARCH", "Browse offline experiments and references"},
    {"Handbook", "handbook", "RESEARCH", "Read the notes on computation"},
    {"Laboratories", "labs", "RESEARCH", "Read the laboratory catalogue"},
    {"Run experiments", "experiment", "RESEARCH", "Check the scientific tools in Ledger"},
    {"Workspace", "workspace", "RESEARCH", "Open a shell in your computation directory"},
    {"Manual pages", "manual", "RESEARCH", "Read the UNIX manual"},
    {"Firefox", "firefox", "WEB", "Open the graphical web browser"},
    {"Dillo", "dillo", "WEB", "Open the Reading Room in Dillo"},
    {"Lynx", "lynx", "WEB", "Open the Reading Room in a text browser"},
    {"Wi-Fi manager", "network", "SYSTEM", "Manage wireless and WiFi connections"},
    {"System diagnostics", "doctor", "SYSTEM", "Check hardware, packages and installed tools"},
    {"Settings", "settings", "SYSTEM", "Open Chalk settings and recovery tools"},
    {NULL, NULL, NULL, NULL}
};
static const App settings[] = {
    {"Window style", "appearance", "DESKTOP", "Apply Chalk decorations"},
    {"Window controls", "controls-apply", "DESKTOP", "Apply Chalk move, resize and focus controls"},
    {"Outline controls", "controls-safe", "DESKTOP", "Use outline move and resize"},
    {"Network status", "network-status", "DIAGNOSTICS", "Inspect interfaces, routes and Wi-Fi"},
    {"Graphics diagnostics", "graphics", "DIAGNOSTICS", "Inspect X11 and display drivers"},
    {"System diagnostics", "doctor", "DIAGNOSTICS", "Check hardware, packages and installed tools"},
    {"Window preferences", "stock-settings", "ADVANCED", "Open Window Maker preferences"},
    {"Rescue terminal", "stock-terminal", "RECOVERY", "Open a stock XTerm session"},
    {NULL, NULL, NULL, NULL}
};
static Display *d;
static Window root, win;
static GC gc;
static Pixmap buffer;
static int buffer_width, buffer_height;
static cairo_surface_t *surface;
static cairo_t *drawing;
static PangoLayout *layout;
static PangoFontDescription *heading_font, *normal_font, *small_font;
static int screen, width, height, panel, settings_mode;
static const unsigned int bg = 0x202936, fg = 0xf2f5fa, accent = 0x395b80,
    muted = 0x343f50, highlight = 0xadd6ff, field = 0x161e29,
    outline = 0x607994, secondary = 0xb2c0d1;
static Atom wmdelete, wmprotocols, active_atom, utf8_atom;
static char query[80];
static const App *rows[sizeof apps / sizeof apps[0] + sizeof settings / sizeof settings[0]];
static int nrows, selected, first_row, visible_rows;
static Window tasks[32];
static int ntasks, task_start[32], task_end[32];
static int ignore_x(Display *display, XErrorEvent *err) { (void)display; (void)err; return 0; }
static Atom atom(const char *s) { return XInternAtom(d,s,False); }
static void release_buffer(void) {
    if (!buffer)
        return;
    g_object_unref(layout);
    cairo_destroy(drawing);
    cairo_surface_destroy(surface);
    XFreePixmap(d, buffer);
}

static void begin_frame(void) {
    if (buffer && buffer_width == width && buffer_height == height)
        return;
    release_buffer();
    buffer = XCreatePixmap(d, win, (unsigned)width, (unsigned)height,
        (unsigned)DefaultDepth(d, screen));
    surface = cairo_xlib_surface_create(d, buffer, DefaultVisual(d, screen), width, height);
    drawing = cairo_create(surface);
    layout = pango_cairo_create_layout(drawing);
    pango_layout_set_single_paragraph_mode(layout, TRUE);
    pango_layout_set_ellipsize(layout, PANGO_ELLIPSIZE_END);
    buffer_width = width;
    buffer_height = height;
}

static void finish_frame(void) {
    cairo_surface_flush(surface);
    XCopyArea(d, buffer, win, gc, 0, 0, (unsigned)width, (unsigned)height, 0, 0);
    XFlush(d);
}

static void set_color(unsigned int color) {
    cairo_set_source_rgb(drawing, ((color >> 16) & 255) / 255.0,
        ((color >> 8) & 255) / 255.0, (color & 255) / 255.0);
}

static void rect(int x, int y, int w, int h, unsigned int color) {
    if (w <= 0 || h <= 0)
        return;
    set_color(color);
    cairo_rectangle(drawing, x, y, w, h);
    cairo_fill(drawing);
}

static int text_width(PangoFontDescription *font, const char *value) {
    int pixels;
    pango_layout_set_font_description(layout, font);
    pango_layout_set_width(layout, -1);
    pango_layout_set_text(layout, value, -1);
    pango_layout_get_pixel_size(layout, &pixels, NULL);
    return pixels;
}

static void text(PangoFontDescription *font, int x, int y, const char *value,
    int available, unsigned int color) {
    if (available <= 0)
        return;
    pango_layout_set_font_description(layout, font);
    pango_layout_set_width(layout, available * PANGO_SCALE);
    pango_layout_set_text(layout, value, -1);
    set_color(color);
    cairo_save(drawing);
    cairo_rectangle(drawing, x, 0, available, height);
    cairo_clip(drawing);
    cairo_move_to(drawing, x, y - pango_layout_get_baseline(layout) / (double)PANGO_SCALE);
    pango_cairo_show_layout(drawing, layout);
    cairo_restore(drawing);
}

static void run(const char *id) {
    pid_t p=fork();
    if(p==0) { close(ConnectionNumber(d)); execl(CSUPDATE_PATH,"csupdate","launch",id,(char *)0); _exit(127); }
}
static unsigned char *property(Window w,Atom a,Atom type,unsigned long *n,int *fmt) {
    Atom actual; unsigned long rest; unsigned char *data=NULL;
    if(XGetWindowProperty(d,w,a,0,4096,False,type,&actual,fmt,n,&rest,&data)!=Success || actual==None || (type!=AnyPropertyType && actual!=type)) {
        if(data)XFree(data);
        return NULL;
    }
    return data;
}
static char *title(Window w) {
    unsigned long length = 0;
    int format = 0;
    unsigned char *bytes = property(w, atom("_NET_WM_NAME"), utf8_atom, &length, &format);
    char *result = NULL;
    if (bytes) {
        if (format == 8 && length)
            result = g_utf8_make_valid((char *)bytes, (gssize)strnlen((char *)bytes, length));
        XFree(bytes);
    }
    if (result && *result)
        return result;
    g_free(result);
    result = NULL;

    XTextProperty legacy;
    if (XGetWMName(d, w, &legacy) && legacy.value) {
        char **names = NULL;
        int count = 0;
        if (Xutf8TextPropertyToTextList(d, &legacy, &names, &count) >= 0 && count && *names[0])
            result = g_utf8_make_valid(names[0], -1);
        if (names)
            XFreeStringList(names);
        XFree(legacy.value);
    }
    return result ? result : g_strdup("Window");
}
static void activate(Window w, Time time) {
    XEvent e; memset(&e,0,sizeof e);
    e.xclient.type=ClientMessage;e.xclient.window=w;e.xclient.message_type=active_atom;e.xclient.format=32;
    e.xclient.data.l[0]=2;e.xclient.data.l[1]=(long)time;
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
    begin_frame();
    unsigned long n=0; int fmt=0;
    unsigned char *p=property(root,atom("_NET_CLIENT_LIST"),XA_WINDOW,&n,&fmt);
    unsigned long an=0; int af=0; unsigned char *a=property(root,active_atom,XA_WINDOW,&an,&af);
    Window active=(a&&af==32&&an)?((Window*)a)[0]:None;
    rect(0,0,width,height,bg);
    rect(0,0,100,height,accent);
    text(normal_font, 12, 22, "CHALK", 86, fg);
    text(normal_font, 112, 22, "Ledger", 62, fg);
    text(normal_font, 183, 22, "Settings", 71, fg);
    time_t now=time(NULL);struct tm *t=localtime(&now);char clock[32]="--:--";
    if(t)strftime(clock,sizeof clock,"%H:%M",t);
    double load=0; (void)getloadavg(&load,1);
    char status[64];snprintf(status,sizeof status,"%s  load %.2f  %s",link_up()?"LINK":"OFF",load,clock);
    int status_width = text_width(small_font, status);
    int x=264, end=width-status_width-24;ntasks=0;
    if(p&&fmt==32) {
        Window *list=(Window *)p;
        for(unsigned long i=0;i<n&&ntasks<32&&x+72<end;i++) {
            if(list[i]==win||!task_visible(list[i]))continue;
            char *name = title(list[i]);
            int w = 130;
            if (x + w > end)
                w = end - x;
            tasks[ntasks]=list[i];task_start[ntasks]=x;task_end[ntasks]=x+w;ntasks++;
            rect(x,3,w-3,height-6,list[i]==active?accent:muted);
            text(normal_font, x + 6, 22, name, w - 14, fg);
            g_free(name);
            x += w;
        }
    }
    if(p)XFree(p);
    if(a)XFree(a);
    if (width - status_width - 12 >= 255)
        text(small_font, width - status_width - 12, 22, status, status_width, fg);
    finish_frame();
}
enum {
    MENU_WIDTH = 620,
    MENU_HEIGHT = 560,
    MENU_MARGIN = 20,
    RESULTS_TOP = 130,
    RESULT_HEIGHT = 46,
    FOOTER_HEIGHT = 42
};

static const App *catalog(void) { return settings_mode ? settings : apps; }

static int contains_word(const char *text, const char *word, size_t len) {
    for (; *text; text++)
        if (strncasecmp(text, word, len) == 0)
            return 1;
    return 0;
}

static int matches(const App *app) {
    const char *word = query;
    while (*word) {
        word += strspn(word, " ");
        size_t len = strcspn(word, " ");
        if (!len)
            break;
        if (!contains_word(app->label, word, len) &&
            !contains_word(app->id, word, len) &&
            !contains_word(app->category, word, len) &&
            !contains_word(app->detail, word, len))
            return 0;
        word += len;
    }
    return 1;
}

/* Key presses can arrive together, so update the results before handling the next event. */
static void filter_menu(void) {
    const App *list = catalog();

    nrows = 0;
    for (const App *app = list; app->id; app++)
        if (matches(app))
            rows[nrows++] = app;
    selected = first_row = 0;
}

static void reveal_selection(int index) {
    visible_rows = (height - RESULTS_TOP - FOOTER_HEIGHT) / RESULT_HEIGHT;
    if (visible_rows < 1)
        visible_rows = 1;
    selected = index;
    if (selected >= nrows)
        selected = nrows - 1;
    if (selected < 0)
        selected = 0;

    int last_page = nrows > visible_rows ? nrows - visible_rows : 0;
    if (first_row > last_page)
        first_row = last_page;
    if (selected < first_row)
        first_row = selected;
    if (selected >= first_row + visible_rows)
        first_row = selected - visible_rows + 1;
}

static void draw_menu(void) {
    begin_frame();
    rect(0, 0, width, height, bg);
    rect(0, 0, width, 4, highlight);
    int content_width = width - MENU_MARGIN * 2;

    text(small_font, MENU_MARGIN, 27, "CHALK", content_width, highlight);
    text(heading_font, MENU_MARGIN, 54,
        settings_mode ? "Settings" : "Application Launcher", content_width, fg);

    rect(MENU_MARGIN, 69, content_width, 35, outline);
    rect(MENU_MARGIN + 1, 70, content_width - 2, 33, field);
    char buf[128];
    if (*query)
        snprintf(buf, sizeof buf, "> %s_", query);
    else
        snprintf(buf, sizeof buf, "> Search %s", settings_mode ? "settings" : "apps and tools");
    const char *input = buf;
    if (*query) {
        int available = content_width - 24;
        while (*input && text_width(normal_font, input) > available)
            input++;
    }
    text(normal_font, MENU_MARGIN + 12, 92, input,
        content_width - 24, *query ? fg : secondary);

    if (nrows) {
        int last_row = first_row + visible_rows < nrows ? first_row + visible_rows : nrows;
        snprintf(buf, sizeof buf, "RESULTS  %d-%d of %d", first_row + 1, last_row, nrows);
        text(small_font, MENU_MARGIN, 122, buf, content_width, secondary);
        int row_width = content_width - (nrows > visible_rows ? 10 : 0);
        for (int index = first_row; index < last_row; index++) {
            const App *app = rows[index];
            int y = RESULTS_TOP + (index - first_row) * RESULT_HEIGHT;
            if (index == selected) {
                rect(MENU_MARGIN, y, row_width, RESULT_HEIGHT - 2, muted);
                rect(MENU_MARGIN, y, 3, RESULT_HEIGHT - 2, highlight);
            }
            int category_width = text_width(small_font, app->category);
            int label_width = row_width - 24;
            if (width >= 460) {
                text(small_font, MENU_MARGIN + row_width - category_width - 12, y + 18,
                    app->category, category_width, highlight);
                label_width -= category_width + 14;
            }
            text(normal_font, MENU_MARGIN + 12, y + 18, app->label, label_width, fg);
            text(small_font, MENU_MARGIN + 12, y + 35, app->detail,
                row_width - 24, secondary);
        }
        if (nrows > visible_rows) {
            int track = visible_rows * RESULT_HEIGHT - 2;
            int x = width - MENU_MARGIN - 3;
            rect(x, RESULTS_TOP, 3, track, muted);
            rect(x, RESULTS_TOP + track * first_row / nrows, 3,
                track * visible_rows / nrows, outline);
        }
    } else {
        text(normal_font, MENU_MARGIN, 155, "No matches", content_width, fg);
        text(small_font, MENU_MARGIN, 179, "Try a shorter search or clear it with Ctrl+U.",
            content_width, secondary);
    }

    rect(MENU_MARGIN, height - FOOTER_HEIGHT + 4, content_width, 1, muted);
    text(small_font, MENU_MARGIN, height - 15,
        width >= 460 ? "Up/Down  Move     Enter  Open     Ctrl+U  Clear     Esc  Close" :
        "Enter  Open     Esc  Close", content_width, secondary);
    finish_frame();
}

static int menu_key(XKeyEvent *event) {
    KeySym key;
    char buffer[16];
    int len = XLookupString(event, buffer, sizeof buffer, &key, NULL);
    size_t used = strlen(query);

    switch (key) {
    case XK_Escape:
        return 0;
    case XK_Return:
    case XK_KP_Enter:
        if (nrows) {
            run(rows[selected]->id);
            return 0;
        }
        break;
    case XK_Home: reveal_selection(0); break;
    case XK_End: reveal_selection(nrows - 1); break;
    case XK_Prior: reveal_selection(selected - visible_rows); break;
    case XK_Next: reveal_selection(selected + visible_rows); break;
    case XK_Up: reveal_selection(selected - 1); break;
    case XK_Down: reveal_selection(selected + 1); break;
    case XK_BackSpace:
        if (used) {
            query[used - 1] = '\0';
            filter_menu();
        }
        break;
    default:
        if ((event->state & ControlMask) && (key == XK_u || key == XK_U)) {
            query[0] = '\0';
            filter_menu();
        } else if (len == 1 && isprint((unsigned char)buffer[0]) && used + 1 < sizeof query) {
            query[used] = buffer[0];
            query[used + 1] = '\0';
            filter_menu();
        }
        break;
    }
    return 1;
}

static int menu_button(XButtonEvent *event) {
    if (event->button == Button4)
        reveal_selection(selected - 1);
    else if (event->button == Button5)
        reveal_selection(selected + 1);
    else if (event->button == Button1 && event->x >= MENU_MARGIN &&
        event->x < width - MENU_MARGIN - (nrows > visible_rows ? 10 : 0) &&
        event->y >= RESULTS_TOP) {
        int offset = event->y - RESULTS_TOP;
        int row = offset / RESULT_HEIGHT;
        if (offset % RESULT_HEIGHT < RESULT_HEIGHT - 2 &&
            row < visible_rows && first_row + row < nrows) {
            run(rows[first_row + row]->id);
            return 0;
        }
    }
    return 1;
}
int main(int argc,char **argv) {
    if(argc==2&&!strcmp(argv[1],"--version")){puts("Chalk desktop components 0.1");return 0;}
    if(argc!=2 || (strcmp(argv[1],"panel")&&strcmp(argv[1],"launcher")&&strcmp(argv[1],"settings")))return 2;
    panel=!strcmp(argv[1],"panel");settings_mode=!strcmp(argv[1],"settings");
    signal(SIGCHLD,SIG_IGN);
    setlocale(LC_CTYPE, "");
    d=XOpenDisplay(NULL);if(!d){fputs("Chalk: cannot open display\n",stderr);return 1;}
    XSetErrorHandler(ignore_x);
    screen=DefaultScreen(d);root=RootWindow(d,screen);
    int sw=DisplayWidth(d,screen),sh=DisplayHeight(d,screen);
    width=panel?sw:MENU_WIDTH;height=panel?34:MENU_HEIGHT;
    if(!panel){if(width>sw)width=sw;if(height>sh)height=sh;}
    win=XCreateSimpleWindow(d,root,panel?0:(sw-width)/2,panel?0:(sh-height)/2,
        (unsigned)width,(unsigned)height,0,BlackPixel(d,screen),BlackPixel(d,screen));
    heading_font = pango_font_description_from_string("sans bold 15");
    normal_font = pango_font_description_from_string("sans 10");
    small_font = pango_font_description_from_string("sans 9");
    XStoreName(d,win,panel?"Chalk Panel":settings_mode?"Chalk Settings":"Chalk Launcher");
    XClassHint hint;hint.res_name=(char*)"chalk";hint.res_class=(char*)"Chalk";XSetClassHint(d,win,&hint);
    wmprotocols=atom("WM_PROTOCOLS");
    wmdelete=atom("WM_DELETE_WINDOW"); XSetWMProtocols(d,win,&wmdelete,1);
    active_atom=atom("_NET_ACTIVE_WINDOW");
    utf8_atom=atom("UTF8_STRING");
    if(panel) {
        char selection_name[32];
        snprintf(selection_name, sizeof selection_name, "_CHALK_PANEL_S%d", screen);
        Atom owner=atom(selection_name);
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
    } else {
        XSizeHints size = {0};
        size.flags = PMinSize;
        size.min_width = sw < 320 ? sw : 320;
        size.min_height = sh < 230 ? sh : 230;
        XSetWMNormalHints(d, win, &size);
        filter_menu();
        reveal_selection(0);
    }
    XSelectInput(d,win,ExposureMask|ButtonPressMask|KeyPressMask|StructureNotifyMask);
    gc=XCreateGC(d,win,0,NULL);
    XSetGraphicsExposures(d, gc, False);
    XMapRaised(d,win);XFlush(d);
    int running=1;
    while(running){
        while(XPending(d)){
            XEvent e;XNextEvent(d,&e);
            if (e.type == ClientMessage && e.xclient.message_type == wmprotocols &&
                e.xclient.format == 32 && (Atom)e.xclient.data.l[0] == wmdelete)
                running = 0;
            if (e.type == DestroyNotify && e.xdestroywindow.window == win)
                running = 0;
            if (e.type == ButtonPress) {
                int x = e.xbutton.x;
                if (!panel)
                    running = menu_button(&e.xbutton);
                else if (e.xbutton.button == Button1) {
                    if (x < 100)
                        run("launcher");
                    else if (x < 175)
                        run("terminal");
                    else if (x < 255)
                        run("settings");
                    else
                        for (int i = 0; i < ntasks; i++)
                            if (x >= task_start[i] && x < task_end[i])
                                activate(tasks[i], e.xbutton.time);
                }
            }
            if (!panel && e.type == KeyPress)
                running = menu_key(&e.xkey);
            if (e.type == ConfigureNotify && e.xconfigure.window == win) {
                width = e.xconfigure.width;
                height = e.xconfigure.height;
                if (!panel)
                    reveal_selection(selected);
            }
            if (!running)
                break;
        }
        if(!running)break;
        if(panel)draw_panel();else draw_menu();
        /* Layout and drawing may pull events into Xlib's queue. */
        if (XPending(d))
            continue;
        fd_set fds;FD_ZERO(&fds);FD_SET(ConnectionNumber(d),&fds);
        struct timeval tick={1,0};(void)select(ConnectionNumber(d)+1,&fds,NULL,NULL,panel?&tick:NULL);
    }
    release_buffer();
    pango_font_description_free(heading_font);
    pango_font_description_free(normal_font);
    pango_font_description_free(small_font);
    XFreeGC(d,gc);XCloseDisplay(d);return 0;
}
