# Computation laboratory

Open the [Reading Room](library.html) or read the [offline handbook](handbook.md).

```sh
csupdate lab --list
csupdate lab threads bisection
csupdate lab
```

Run the full suite or give one or more experiment IDs. Each experiment reports
its result and the suite continues if an experiment fails or a tool is missing.
The exit status is 0 if all selected experiments pass, 1 if any fail or are
missing a tool, and 2 for an invalid selection. Build and run files live in a
temporary directory for the duration of the check.

Use `csupdate resources` to locate this versioned directory. Copy examples into
your personal `~/computation` subject directory before editing.

| Lab ID | Exercise | Expected |
|---|---|---|
| `insertion` | [Insertion sort](algorithms/insertion.c). Count comparisons or prove the prefix invariant. | `1 2 3 4 5` |
| `threads` | [Threaded reduction](parallel-computing/threads.c). Vary the split and measure overhead. | `5050` |
| `bisection` | [Numerical bisection](mathematics/numerics.py). Vary the iterations and initial bracket. | Square root of 2 |
| `invariant` | [SMT invariant](formal-methods/invariant.smt2). Change the transition and check the solver's result. | `unsat` |
| `sql` | [SQL aggregate](languages/query.sql). Add groups and try `NULL` values. | `6` |
| `pari` | Evaluate `2+2` in PARI/GP. Try `factor(360)` in an interactive session. | `4` |

## Further exercises

| Subject | Exercise | Expected |
|---|---|---|
| Architecture | compare cc -O0 -S and cc -O2 -S on insertion.c | explain differences |
| Operating systems | read man 2 fork, man 2 wait; write parent/child test | joined child |
| Networking | inspect ifconfig, netstat -rn, local resolver; no external scans | explain routes |
| Cryptography | use openssl dgst -sha256 on two local files differing by one byte | different digests |
| Papers | write a reproducible report with hypothesis, method, results and limitations | documented experiment |
