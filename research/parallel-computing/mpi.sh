#!/bin/sh
# Compare a strided reduction with threads.c in an isolated Open MPI process.
set -eu
export PATH=/bin:/usr/bin:/usr/pkg/bin LC_ALL=C
[ "$(id -u)" != 0 ] && [ "$#" = 0 ] || exit 2
umask 077
work=$(mktemp -d /tmp/cs-mpi.XXXXXXXX)
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM
export HOME=$work TMPDIR=$work
cd "$work"
cat >reduce.c <<'C'
#include <mpi.h>
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    int rank, count, part = 0, total = 0;
    if (MPI_Init(&argc, &argv) != MPI_SUCCESS) return EXIT_FAILURE;
    if (MPI_Comm_rank(MPI_COMM_WORLD, &rank) != MPI_SUCCESS ||
        MPI_Comm_size(MPI_COMM_WORLD, &count) != MPI_SUCCESS) return EXIT_FAILURE;
    for (int i = rank + 1; i <= 100; i += count) part += i;
    if (MPI_Reduce(&part, &total, 1, MPI_INT, MPI_SUM, 0, MPI_COMM_WORLD) != MPI_SUCCESS)
        return EXIT_FAILURE;
    if (rank == 0) printf("%d\n", total);
    return MPI_Finalize() == MPI_SUCCESS ? EXIT_SUCCESS : EXIT_FAILURE;
}
C
# The pkgsrc wrapper supplies -L for linking. Also record the runtime path.
mpicc -std=c99 -Wall -Wextra -Werror -Wl,-R/usr/pkg/lib -o reduce reduce.c 2>build.log || { cat build.log >&2; exit 1; }
# Run one process without a daemon, transport over TCP or a network adapter.
value=$(OMPI_MCA_ess_singleton_isolated=1 OMPI_MCA_btl=self,vader ./reduce)
[ "$value" = 5050 ] || { echo 'Expected the sum 5050.' >&2; exit 1; }
printf 'Open MPI reduction with one rank  %s\n' "$value"
