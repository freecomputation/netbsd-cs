# Network management on NetBSD-CS

The Wi-Fi manager is wpa_gui, a native graphical frontend for the base
wpa_supplicant service. It scans and selects wireless networks, shows connection
state, and can manage profiles using the existing daemon's control socket.
Address assignment and routes remain under the system's dhcpcd configuration.
Ethernet is handled by the existing system services; the status command
displays interfaces and routes but does not configure Ethernet.

Install as root: csupdate network install
Launch as ordinary user: csupdate launch network
Inspect: csupdate network status

If wpa_gui connects to the running supplicant and shows your interface,
you need no configuration change. On the T420 the detected interface was iwn0;
other computers can differ. If the control socket is inaccessible, review
the current /etc/rc.conf and the actual configuration used by wpa_supplicant.
Do not paste configuration files containing Wi-Fi credentials into support chats.

For a conventional NetBSD installation using /etc/wpa_supplicant.conf, the
following global settings are documented by NetBSD (outside network blocks):

    ctrl_interface=/var/run/wpa_supplicant
    ctrl_interface_group=wheel
    update_config=1

Use an existing dedicated trusted group instead of wheel if appropriate.
Access to this socket permits control of the wireless connection and potentially
access to credentials; never make it world-accessible. update_config=1 is
optional and allows the manager to save profile changes; omit it if profiles
should be read-only. Keep the configuration root-owned and private (mode 600).

Only if needed, back up the existing configuration privately, edit it with
a root editor, and restart the existing service from a local console.
Restarting can temporarily disconnect Wi-Fi. Do not change a working service
configuration blindly and do not start a second supplicant.

    /etc/rc.d/wpa_supplicant restart

Verify the connection and DHCP lease. Restore the backup if necessary.
For university WPA-Enterprise Wi-Fi use the university's documented EAP
settings and trusted CA, and verify the authentication server identity.
Never disable certificate validation to get connected.

References:
https://www.netbsd.org/docs/guide/en/chap-net-practice.html
https://man.netbsd.org/wpa_supplicant.conf.5
https://man.netbsd.org/wpa_cli.8

No installation or updater command changes live network settings automatically.
