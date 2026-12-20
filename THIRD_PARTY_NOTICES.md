# Third-party software

Flurakio KI-Beratung ships with these parts of other projects:

| Software | Version | License | Source |
|---|---|---|---|
| Python (CPython, standalone build) | 3.13.18 (build 20261215) | Python Software Foundation License 2 | https://www.python.org, build: https://github.com/astral-sh/python-build-standalone |
| Bitstream Vera fonts (embedded in PDFs) | 1.10 | Bitstream Vera license (free redistribution) | license text: `belege/schriften/bitstream-vera-license.txt` |

The Python license text, including the notices for software that CPython contains, is part of the app at
`Contents/Resources/python/<arch>/lib/python3.13/LICENSE.txt`. The standalone build links some libraries
statically (for example OpenSSL, SQLite, libffi, zlib, xz, bzip2, mpdecimal); their licenses are permissive
(Apache 2.0, public domain, MIT/BSD-style). Details per library: https://gregoryszorc.com/docs/python-build-standalone/main/
— not yet checked library by library for this release.

Removed from the bundled Python because the app does not use them: test suite, IDLE, Tkinter / Tcl/Tk, ensurepip.

Flurakio KI-Beratung itself is MIT licensed (see `LICENSE`).
