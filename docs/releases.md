# Release review

The native candidate is for local evaluation. Source review branches are separate from a release. The previous Actions builder and experimental publishing workflow target an earlier image format. Their outputs are unsuitable as evidence for this candidate.

## Evidence to collect

- Record the distribution commit and every component revision, the exact builder tool versions, the release key fingerprints, the signed hash list and the signed advisory date. Check trust independently of the downloaded files.
- Retain a verified [offline seed](integrated.md), component outputs and source inputs. Build twice from independent directories, including one restored Git bundle. Compare the raw images, compressed images and component digests. Investigate any difference before making a reproducibility claim.
- Run the host checks, [fresh installations](install.md), ordinary account labs, optional profile tests, refusal paths, upgrade and recovery tests. Record physical EliteDesk and X200 results separately. Report untested hardware explicitly.
- Check current NetBSD security notices and signed package advisories. The frozen snapshot flags 31 distinct optional package versions. Review corrected replacements, removal or a separately scoped distribution before release. Rebuild from a newly reviewed lock after changing inputs.
- Review `packages.tsv`, NetBSD legal notices, each book's terms, firmware licenses and all applicable corresponding-source obligations. The Beej PDFs are unmodified and carry noncommercial and no-derivatives terms. The Window Maker changes use GPL-2.0-or-later. Linux Communicator and historical material have separate license terms. A cached binary and a link to an upstream repository may be insufficient for redistribution. Review the Rust crate notices, source availability and optional CLI limitations.
- Exclude credentials, signing keys, host settings, machine identifiers, test disks, personal directories and private logs. Preserve only separately reviewed public verification material. Keep the administrator's signing key off the builder.

## Decision

Prepare a private review record with SHA-256 and SHA-512 for the raw and compressed images, archive sizes, verification procedure, known limitations, software manifest, reproducible source and test evidence. Resolve the open items, then obtain the maintainer's explicit release decision. Signing, tagging, upload, website changes and announcements are separate actions. No build command performs them.
