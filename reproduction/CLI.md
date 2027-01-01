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

The terminal tests use `tmux`. On NetBSD its Unix socket name must fit in 103 bytes. The test script uses a private directory under the build parent or the recovery checkout parent. Keep at least one parent outside `/tmp`, owned by the build user, with mode 0700 and a canonical path no longer than 59 bytes. The component builder checks the path before compilation. To repeat the test on an existing build, run `sh reproduction/cli-test.sh "$private/first"` from the recovery checkout.

```sh
sh reproduction/cli-test.sh --preflight "$private"
inputs="$private/inputs"
test "$(cksum -q -a SHA256 "$inputs/SHA256")" = 41b0f9ce2d0f600e62a59c9315d5b61d6aaa256703763266cd84ce122fca3660
(cd "$inputs" && cksum -a SHA256 -c SHA256)
for name in first other-directory; do
    JOBS=2 sh "$inputs/rebuild.sh" "$private/$name"
    sh reproduction/cli-test.sh "$private/$name"
done
for file in work/target/release/codex out/codex-media.tar.gz; do
    cmp "$private/first/$file" "$private/other-directory/$file"
    cksum -a SHA256 "$private/first/$file"
done
```

The tests repackage the program, verify notices and checksums, inspect linked libraries and run local smoke, terminal, round-trip and unit tests. The reference build used two jobs. Reduce the job count if needed. Both outputs must match the table and the [distribution lock](../build/native/components.txt).

| Output | Bytes | SHA-256 |
|---|---:|---|
| `work/target/release/codex` | 372,543,280 | `fde2510d812b93ec7f5bdb8d7b5d5f88442fe75031dc721d9bf767926e1c549f` |
| `out/codex-media.tar.gz` | 140,651,543 | `6f98a438a64ee7fdc26e2225b2b29e63061bdc34d929bd4b14c3c5227b0d79f5` |

Pass `--cli-kit "$inputs"` to [compile.py](compile.py) for a fresh build of all four local inputs. For a separate worker and kernel trial, `--cli-archive "$private/first/out/codex-media.tar.gz"` reuses only the verified CLI archive.

## Why the revision matters

The [older build](https://github.com/freecomputation/netbsd-cs/blob/194517ef3d26b6371e2e700669ad734f3b5c7a64/build/native/revisions.txt) passed its runtime tests but produced different bytes in separate build directories. The [revised port](https://github.com/freecomputation/codex-netbsd/commit/ff34cb7b7acbc24ef22e5633742c42a370565140) verifies and stages four patched dependencies inside the Cargo workspace. Keep the verified input tar separate from generated build trees. Treat any output mismatch as a failed comparison and retain both outputs privately for investigation.
