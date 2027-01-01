# Recover the optional NetBSD CLI

Use an ordinary NetBSD 11.1 amd64 account on a private build machine. The [port](https://github.com/freecomputation/codex-netbsd/tree/integration/portable-media) builds OpenAI Codex 0.180.0 at `cc8ab2ea5654c15673ca3095fee461c88429a0c3`. Read the port's tool list and notices. The reference compiler is Rust 1.99.1 with LLVM 22.1.8, Cargo 1.99.1, Python 3.13.18 and protoc 37.0. Allow several hours, ample memory and at least 30 GiB free per build. Keep test accounts and compiler output local. The port lacks a native command sandbox.

## Prepare and preserve sources

Start in the full NetBSD-CS reproduction checkout. Use short paths without spaces. Only cloning and preparing the sources need a network connection. Use a new private home for the download. The optional CLI needs no user credentials for these tests.

```sh
set -eu
umask 077
private=$(mktemp -d "$(dirname "$PWD")/port.XXXXXXXX")
port="$private/port"
rev=ff34cb7b7acbc24ef22e5633742c42a370565140
git clone --single-branch -b integration/portable-media https://github.com/freecomputation/codex-netbsd.git "$port"
git -C "$port" checkout -q --detach "$rev"
git -C "$port" fsck --strict
sh "$port/tools/check-host.sh"
mkdir -m 700 "$private/home"
env -i HOME="$private/home" PATH=/usr/pkg/bin:/usr/bin:/bin:/usr/sbin:/sbin \
    TZ=UTC LC_ALL=C GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 \
    GIT_TERMINAL_PROMPT=0 GIT_ALLOW_PROTOCOL=https CARGO_HTTP_MULTIPLEXING=false \
    CARGO_NET_RETRY=3 python3.13 -IBSu "$port/tools/prepare.py" "$port/work"
python3.13 -IBS -u reproduction/cli.py "$port" "$private/inputs"
```

Preserve the whole `inputs` directory separately. It holds a normalized Git bundle, `REVISION`, `rebuild.sh`, `work.tar` and `SHA256`. The source tar contains 76,558 regular files and one internal link. It is 1,587,793,920 bytes with SHA-256 `9898bc6d370354bd8efed302df2661e2d593d8692218918e2e3e328255ce42b0`. The script refuses different content. For offline recovery with a full port checkout, skip the download and add `--saved /absolute/path/to/work.tar` to the `cli.py` command. A complete saved `inputs` directory can go directly to the next step.

## Build and compare offline

```sh
inputs="$private/inputs"
test "$(cksum -q -a SHA256 "$inputs/SHA256")" = 41b0f9ce2d0f600e62a59c9315d5b61d6aaa256703763266cd84ce122fca3660
for name in first other-directory; do
    JOBS=1 sh "$inputs/rebuild.sh" "$private/$name"
    sh reproduction/cli-test.sh "$private/$name"
done
for file in work/target/release/codex out/codex-media.tar.gz; do
    cmp "$private/first/$file" "$private/other-directory/$file"
    cksum -a SHA256 "$private/first/$file"
done
```

The tests repackage the program, verify notices and checksums, inspect its linked libraries and run local smoke, terminal, round-trip and unit tests. Review both hashes against the intended distribution revision before integrating a new archive.

## Why the two revisions matter

The [original image](../build/native/revisions.txt) uses `9ed49b73e79179cbdc873d0fe10d5c4402563ca0`. Select that revision before preserving inputs to investigate the older build. Its normalized `SHA256` digest is `3d1f996337cdac1b9efd9bf2f2a99325e6268dae46a3854184003b1a056631bd`. It uses the same source tar. An independent build produced different executable and archive bytes despite passing the runtime tests. Preserve the original [pinned archive](../build/native/components.txt) for exact image recovery.

The [revised port](https://github.com/freecomputation/codex-netbsd/commit/ff34cb7b7acbc24ef22e5633742c42a370565140) verifies and stages four patched dependencies under the Cargo workspace. That keeps their identities independent of the absolute build directory. Treat any mismatch in the two builds as a failed reproducibility check and retain both outputs privately for investigation.
