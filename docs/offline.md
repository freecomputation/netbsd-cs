# Offline collection

Start with `csupdate read` on the installed system. Use `csupdate read software` for the [profile guide](software.md), `csupdate books` for the [library](books.txt) and `csupdate projects` for the [project kits](projects.txt). Local commands do not require an online account.

The native installer populates `/usr/local/share/netbsd-cs/offline` before account setup. Keep the collection under administrator control. Use a private copy of any files you want to edit.

| Location | Purpose |
|---|---|
| `REVISION`, `dist` | NetBSD-CS revision and source snapshot |
| `SHA256`, `packages.sha256`, `packages.tsv` | File checksums, package lock, sizes, pkgsrc paths and licenses |
| `All`, `profiles` | Package archives, ordered dependency lists, checksums and saved audit reports |
| `audit` | Release hashes, public verification keys, package summary and frozen advisory database |
| `books` | Text editions, programs, original guides, PDFs and credits |
| `projects` | Pinned Free Computation projects, Window Maker source and optional components |
| `sources` | Matching NetBSD source sets and legal notices |

`csupdate offline verify` uses the installation's catalog digest and checks every recorded package. `csupdate offline show NAME` lists the selection and warnings. `csupdate offline install NAME` requires root. On a mismatch, check the installation medium and the exact repository revision before changing anything. Keep the catalog immutable. Online audits and package updates are separate operations.

The older `build/offline-bundle.sh` experiment provisioned a disposable VM and exported a different bundle. The [native build](integrated.md) assembles the current image without modifying the development host's package database.
