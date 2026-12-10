# Image publication

GitHub Actions artifacts expire. Permanent downloadable images belong in
[GitHub Releases](https://github.com/freecomputation/netbsd-cs/releases).

## Experimental prereleases (maintainers)

1. Open [Candidate image builds](https://github.com/freecomputation/netbsd-cs/actions/workflows/candidate.yml).
2. Select a successful main-branch run with a nonexpired
   netbsd-cs-UNTESTED-candidate artifact. Copy the numeric run ID from its URL.
3. Open [Publish experimental image](https://github.com/freecomputation/netbsd-cs/actions/workflows/publish-image.yml).
   Choose Run workflow on main, enter the run ID and type PUBLISH-UNTESTED.
4. Check the completed job and the new prerelease's image, SHA512 and
   packages.lock assets. The tag references the actual image source commit,
   not whichever revision happens to be latest.
5. Link the permanent release page in the README once publication is confirmed.

The workflow checks provenance, exact checksum manifest, gzip integrity and
the GitHub per-asset size limit. It does not certify boot or installation.
It refuses overwriting an existing release. If an upload is interrupted,
inspect the release manually before retrying. A prerelease is unsigned and
must not be called stable.

## Stable releases

No automatic stable publication. Require offline installation and boot tests,
scientific toolchain checks, physical target validation, independently verified
upstream sources, package and license inventory, and signed release checksums.
Record the exact source revision, test results and known limitations. Follow
[the integrated image release gates](integrated.md). Never promote a candidate
solely because it compiled successfully.
