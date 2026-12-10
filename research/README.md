# Computation laboratory

Read handbook.md for a compact offline course and library.html for primary sources.
Run csupdate lab to execute the bundled C, pthread, Python, SMT and SQL experiments.
The suite uses temporary storage; it never changes the original examples.

Use csupdate resources to locate this versioned directory. Copy examples into
your personal ~/computation subject directory before editing.

| Subject | Exercise | Expected |
|---|---|---|
| Algorithms | algorithms/insertion.c; count comparisons, prove prefix invariant | 1 2 3 4 5 |
| Parallel computing | parallel-computing/threads.c; vary split, measure overhead | 5050 |
| Mathematics | mathematics/numerics.py; vary tolerance and bracket | sqrt(2) |
| Formal methods | formal-methods/invariant.smt2; negate the postcondition | unsat |
| Languages / data | languages/query.sql; add groups and NULL experiments | 6 |
| Architecture | compare cc -O0 -S and cc -O2 -S on insertion.c | explain differences |
| Operating systems | read man 2 fork, man 2 wait; write parent/child test | joined child |
| Networking | inspect ifconfig, netstat -rn, local resolver; no external scans | explain routes |
| Cryptography | use openssl dgst -sha256 on two local files differing by one byte | different digests |
| Papers | write a reproducible report with hypothesis, method, results and limitations | documented experiment |
