# Rehearse Linux Communicator on an isolated link

Use a trusted NetBSD 11.1 amd64 test host, Python 3.13, curl, ssh-keygen and a maintained QEMU with TCG and Unix stream networking. First follow the [offline installation test](qa/README.md) through `cold`. Keep that guest powered off. The following commands use its `work` directory and the `cache` from the [reproduction guide](README.md). Run as an ordinary user from the repository root. Keep both directories private and outside Git.

```sh
set -eu
umask 077
client=$cache/projects/lc.tar
python3.13 -IBS -u reproduction/peer.py "$client" "$work/peer" --download
cksum -a SHA256 "$work/peer/cache/inputs.txt"
python3.13 -IBS -u reproduction/peer-test.py "$client" "$work/peer/cache" "$work/tools" "$work/vm-1"
```

The initial fetch checks the Alpine 3.25.1 x86-64 root and 44 APKs against a SHA-256 manifest digest of `c951f09bba791cf61e190cd476c76db503ab32fcd0c71eca7f91422656fee0c6`. Preserve `peer/cache` for offline trials. Older packages can disappear from mirrors. You can replace `--download` with `--saved /absolute/path/to/peer/cache` and use a new output directory. For a private QEMU prefix, append `--qemu-root /absolute/path/to/prefix` to the test command. Review the [emulator caveats](qa/README.md) first.

`peer.py` makes a private key pair for each role. **Both `guest.cpio` and `client.tar` contain private keys.** Never share them. The test command generates a fresh pair of identities in temporary storage for each trial. It attaches the stopped NetBSD drive and key archive in QEMU snapshot mode. All guest writes go to disposable overlays. The only link uses a Unix socket inside a private directory. Neither VM needs Internet access, host port forwarding or a tap interface. Never run `peer-init.sh` on a host.

Linux installs the signed packages in RAM without an online index. It compiles the helper under an ordinary account, runs nine tests, checks refusal under UID 0 and starts a key-only SSH service with a forced command. NetBSD compares the test client with the installed copy, runs the ordinary account checks and exercises a real binary stream. The test shuts down Linux during a larger copy and requires a partial file, diagnostic and SSH status 255. It then starts the same disposable peer with its pinned host key and makes a new request. See [interrupted streams](https://github.com/freecomputation/lc/blob/287b3ad70053a9c85b3441089fe2bf3b35ee26ee/tests/transport.md) for the manual procedure. The guest and packages are test fixtures and are absent from the installer.

## Historical emulator only

For the archived emulator, verify the [minimal runtime](qa/README.md) and review its advisory matches before use in this isolated test. Direct Linux boot needs one additional firmware file. Leave the verified 39-file runtime intact. Use a private copy with this single addition from the verified package archive.

```sh
file=$cache/pkg/qemu-11.1.4nb2.tgz
test "$(cksum -q -a SHA256 "$file")" = cdff8759294ada180e188c61257a081a1375959853ba43053b0ce311e3140fc4
prefix=$work/lab-runtime
test ! -e "$prefix" && test ! -L "$prefix" || exit 1
cp -Rp "$work/runtime" "$prefix"
rom=$prefix/share/qemu/linuxboot_dma.bin
tar -xOf "$file" share/qemu/linuxboot_dma.bin >"$rom"
test "$(cksum -q -a SHA256 "$rom")" = 9c49e255340c78fc12e54ed043462bca02fb7fca29b7cfab62ff88a5344b6950
chmod 400 "$rom"
python3.13 -IBS -u reproduction/peer-test.py "$client" "$work/peer/cache" "$work/tools" "$work/vm-1" --qemu-root "$prefix"
```
