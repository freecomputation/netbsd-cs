# UNIX at the Terminal, field edition 2

An independent, offline course in systems programming in C on NetBSD 11.1 amd64.
The PDF and plain text contain the same lessons and complete listings. Start with the
plain text if all you have is a terminal. No fee, root access, optional pkgsrc
packages or Internet service is required to study the course.

## From a mounted USB drive

Use an ordinary login. Choose a fresh location if ~/unix2 already exists. With
unix2.tgz on the stick and the stick mounted read-only at /mnt, run

    cd ~
    test ! -e unix2 && tar xzf /mnt/unix2.tgz
    cd ~/unix2
    sh read.sh list
    sh read.sh 1

Use Space to advance, b to go back, / to search, n to repeat a search and q to quit.
Run sh read.sh without a number for the entire book. Another xterm can run

    cd ~/unix2/src
    make check

Run make clean to remove the binaries only. The lab harness creates its own
scratch directory. Use SKIP_LOOP=1 make check if loopback has been disabled.
The examples assume a private classroom workspace and standard descriptors.
Only run trusted inputs. Lab 27 replaces report.txt inside its working directory.
This course leaves your prior labs, TWM and system settings alone.
Use the included PDF on any computer with a reader. No PDF viewer is required.

## Rebuilding the publication

In the source branch's book directory use Python 3, ReportLab and the DejaVu
TrueType fonts in the Debian fonts-dejavu-core layout. Run python3 build.py
to produce unix2/UNIX.txt, unix2/UNIX.pdf and unix2/src, then copy read.sh and
README.md into unix2. For just the code use python3 build.py --source (writes unix/src) with
no additional Python dependencies. Listings are the single source for both
the printed code and source files. Read the release instructions before use.
