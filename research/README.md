# Computation laboratory

Begin with a prediction. Draw a graph, trace a stack or write down the exact bytes you expect. Then run the experiment from an ordinary account and compare your answer with the result. The [Reading Room](library.html), [handbook](handbook.md), [experiment guide](experiments.md) and [first-session guide](../docs/start.txt) work offline.

```sh
csupdate lab --list
csupdate lab paths machine frames
csupdate lab
```

The native image supplies 20 experiments immediately. The workstation profile adds two. `csupdate lab` selects the installed profile. `csupdate lab --all` requires every tool and book for those 22 experiments. Named labs can be combined in any order. A failed check or missing prerequisite leaves a nonzero status and the summary lists each category. Every run uses private scratch space.

## Algorithms and machines

| ID | Question | Expected result |
|---|---|---|
| `insertion` | [How does the sorted prefix grow?](algorithms/insertion.c) | `1 2 3 4 5` |
| `paths` | [How many shortest paths reach vertex 5?](algorithms/paths.c) | `distance 3, paths 3` |
| `priority` | [Which tied job runs first?](algorithms/priority.c) | `BDCAE` |
| `machine` | [How does a stack encode an expression?](architecture/machine.c) | `42` |
| `paging` | [Can an extra FIFO frame cause more faults?](operating-systems/paging.awk) | `9 10` |
| `threads` | [What must finish before a reduction?](parallel-computing/threads.c) | `5050` |

## Languages, data and proofs

| ID | Question | Expected result |
|---|---|---|
| `closure` | [Which Lua closures share a counter?](languages/scope.lua) | `14 11` |
| `evaluator` | [How does Scheme restore the outer binding?](languages/evaluator.scm) | `42` |
| `automaton` | [Which six-bit strings end in 01?](languages/automaton.lisp) | `16` |
| `invariant` | [Can incrementing a nonnegative counter make it negative?](formal-methods/invariant.smt2) | `unsat` |
| `sql` | [Does a group preserve its total?](languages/query.sql) | `6` |
| `reach` | [Which vertices remain after rollback?](languages/reach.sql) | `A B C D` |

## Systems and recovery

| ID | Question | Expected result |
|---|---|---|
| `frames` | [Can a byte stream carry empty and binary messages?](operating-systems/frames.c) | `binary empty truncated end oversized` |
| `apue` | [Which copy errors survive an all-zero input?](operating-systems/check-copy.sh) | Six UNIX exercises and patterned comparisons pass |
| `unix` | [What connects a process, a pipe and a socket?](../docs/books.txt) | UNIX at the Terminal exercises pass |
| `cwork` | [Which actions change a document?](../docs/books.txt) | C at Work programs build and pass their tests |
| `client` | [What if a stream ends mid-request?](../docs/projects.txt) | One attempt, separate diagnostics, correct status |
| `checkpoint` | [Can execution resume at a saved instruction?](../docs/projects.txt) | Interrupted and uninterrupted state files match |

The last four labs use the native offline catalog. A Git-only installation can run the other exercises with the relevant tools.

## Mathematics

| ID | Question | Expected result |
|---|---|---|
| `precision` | [Can addition discard a unit?](mathematics/precision.c) | `plain 0, compensated 1` |
| `squares` | [Does a sum of squares match the polynomial?](mathematics/squares.mac) | `0` |
| `bisection` | [How quickly does an interval shrink?](mathematics/numerics.py) | Approximation to the square root of 2 within 1e-12, workstation |
| `pari` | Does the GP interpreter evaluate `2+2`? | `4`, workstation |

## Compare languages and parallel programs

Predict the sum of the first hundred positive integers by pairing each number with the one at the opposite end. Check your prediction with `csupdate lab threads`. Two optional exercises let you test the same prediction with other tools. Review the profiles and their advisory reports before adding software.

```sh
csupdate lab --extra
csupdate offline show languages
csupdate lab --extra languages ruby tcl ocaml prolog
csupdate lab --extra languages
csupdate offline show workstation
csupdate lab --extra mpi
```

The [language exercise](languages/compare.sh) uses the languages profile. With no names it runs Ruby, Tcl, OCaml with Zarith, Standard ML, GNU Prolog, Hare, Idris, Java, Haskell and Go. Each should produce `5050`. Compare a loop, a recursive definition and a library reduction. Which programs allocate an intermediate collection? Which ones might exhaust the stack for a much larger input?

The [Open MPI exercise](parallel-computing/mpi.sh) uses the workstation profile and runs a single local rank. Trace the loop on paper for three ranks. Each rank starts at its index plus one and steps by three. Check that every term occurs once, then compare the combined sum with the one-rank output and the threaded C program.

## Extend a lab

Copy the source to your own workspace. The installed files are shared and the automated checks refer to the originals.

```sh
src=$(csupdate resources)
cd ~/computation/algorithms
cp -i "$src/algorithms/priority.c" .
cc -std=c99 -Wall -Wextra priority.c -o priority
./priority
```

Use `csupdate books` to locate the text editions. `csupdate projects` describes the local integration kits. Look for tools by subject with `csupdate offline guide 'linear algebra'` or browse the [software guide](../docs/software.md). Check advisories with `csupdate offline show NAME` before enabling optional profiles.
