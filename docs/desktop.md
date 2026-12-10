# NetBSD-CS desktop conventions — Chalk

Window Maker stays the window manager. No Xfce session, GNOME, KDE or browser
shell is required. Standalone Xfce Terminal is a terminal application only.
The desktop should be usable by mouse or keyboard without compulsory gestures.

## Activate the preview

As root: csupdate desktop install
As user in Window Maker: csupdate desktop apply
As user: csupdate controls apply
Restart Window Maker using the menu, then choose Desktop > Start taskbar.
The panel is opt-in and not automatically started at login in this revision.
Use Files to open the standalone PCManFM file manager. It does not manage the
desktop background. The panel lists windows, a clock and tray; support for
Window Maker's EWMH features must be verified on the target machine.

## Default wallpaper

The bundled NetBSD-CS artwork is installed at
`/usr/local/share/netbsd-cs/wallpaper.png`. New Window Maker profiles
started with the supplied .xinitrc receive it automatically. Applying
the Chalk style prepares an RGB PPM at the current X11 screen dimensions
using Lanczos resampling. The source PNG is never changed. The image
fills the screen without stretching; a small centered crop is used
when aspect ratios differ. Window Maker displays the resulting pixmap
without its own scaling or PNG decoding. No display gamma or brightness
settings are changed. The generated image is cached under
~/.netbsd-cs-wallpaper; reapply after changing screen resolution.
No network connection is needed once the required pkgsrc Pillow package
is installed. Existing users can run:

    csupdate desktop apply

The original menu and style remain recoverable with
`csupdate desktop restore`.

## Controls

- Click a window to focus. Drag its title bar to move.
- Drag bottom resize bar or use Alt+F8 for keyboard move/resize.
- Alt+F10 maximizes/restores; Alt+F4 closes.
- Ctrl+Alt+T opens terminal and Ctrl+Alt+E opens files through the CS menu.
- Larger title bars and a longer double-click interval aid TrackPoint use.
- Right-click desktop for applications and system menu.
- Use the taskbar to switch/minimize open windows when available.
- Shortcut collisions and keyboard layout differences should be reported.

## Graphics

Run csupdate graphics for driver, Xorg warnings, display modes and input
devices. The report is read-only. If live resize/move produces corruption,
try csupdate controls safe and restart Window Maker. It switches to outline
move/resize, not a kernel fix. Report whether the corruption occurs in
Firefox only, during resize, or across the entire desktop. Do not change
drivers, acceleration or display mode until the active driver is identified.

## Recovery and scope

csupdate controls restore restores the first saved WindowMaker preferences.
csupdate desktop restore restores the original menu and style. Restart
Window Maker afterward. Stop the optional tint2 panel by closing it or
logging out. Personal files, network services, Xorg and the kernel are
unchanged. The controls and taskbar remain development previews until tested
on actual hardware; touchpad tap-and-drag behavior depends on the X input
driver and is not changed by these settings.

Release checks: login/logout, Alt+F8, Alt+F10, Alt+F4, terminal and file
shortcuts, task switching, browser login, Wi-Fi reconnect, lid resume,
display hotplug, and graphics stability. Record pass/fail on X200 and T420
separately. Do not claim full OS readiness until these pass.
