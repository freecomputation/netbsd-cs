# Network management on NetBSD-CS

A fresh native installation starts offline with the placeholder name `netbsd-cs.invalid` and automatic DHCP disabled. Use a local console. Before enabling a network, choose a unique host name in `/etc/rc.conf`, update the corresponding local aliases in `/etc/hosts` and confirm that the clock is accurate. Check [NetBSD security notices](https://www.netbsd.org/support/security/) and review the available updates. Keep a separate recovery path before experimenting with a Wi-Fi driver.

Use `ifconfig -l` to identify interfaces. `csupdate network status` displays interface and route information and asks the local supplicant for its status. Keep this output private because it can contain network identifiers. Follow the [NetBSD networking guide](https://www.netbsd.org/docs/guide/en/chap-net-practice.html) for your actual Ethernet or Wi-Fi interface, address assignment, DHCP and DNS. No wireless profile is bundled.

## Optional Wi-Fi manager

`wpa_gui` uses the control socket of the base `wpa_supplicant` service. It does not assign addresses. Check `csupdate offline show desktop` and the advisory report first. On an already connected machine the administrator can also review the online package with `csupdate network install`. Launch `csupdate launch network` as the ordinary user once a working connection and control policy exist.

If the manager already shows the intended interface, leave the service configuration alone. Otherwise inspect the actual configuration in use. For a conventional `/etc/wpa_supplicant.conf` the global socket setting outside any network blocks is

```text
ctrl_interface=/var/run/wpa_supplicant
```

Restrict control to trusted administrators. If configuration requires a group, use an existing dedicated trusted group with `ctrl_interface_group` and review membership. Access permits changes to the wireless connection and may expose credentials. Keep the socket private. Omit `update_config=1` unless the manager should save profiles. Protect the root-owned configuration with mode 0600. For enterprise networks use the institution's documented EAP parameters, trusted CA and server identity checks.

Back up the existing settings privately. Service changes can disconnect a working session. Apply changes only from a local console with a recovery plan. Avoid starting a second supplicant. Verify the connection, address, DNS and routes. Run `csupdate audit` as root once connected and repeat `csupdate security` after changes.

See [wpa_supplicant.conf(5)](https://man.netbsd.org/wpa_supplicant.conf.5) and [wpa_cli(8)](https://man.netbsd.org/wpa_cli.8). Review [the project guide](projects.txt) before any optional MT7921U kernel or firmware test.
