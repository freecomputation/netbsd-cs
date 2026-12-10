# Notes on the Study of Computation — NetBSD-CS, volume I
Original project text, distributed under the repository license.

## 1. Algorithms and invariants
An algorithm is a finite procedure over an explicitly specified representation.
Correctness requires a precondition, postcondition and termination argument.
Insertion sort maintains a sorted prefix: at step i, all prior elements are
sorted and their multiset is unchanged. Shifting larger elements and inserting
the key extends that prefix by one. The maximum number of comparisons grows
quadratically, while an already sorted input needs only linear work.
Exercise: implement merge sort, derive T(n)=2T(n/2)+Theta(n), and compare
comparison counts rather than wall time alone.

## 2. Machine and operating system
The ISA defines instructions and observable machine state, not microarchitecture.
A process owns an address space and resources; a thread is a schedulable execution
context sharing its process resources. A system call crosses a protection boundary.
Use man 2 fork, man 2 execve, man 2 mmap and man 2 wait. Compile a small C loop
at -O0 and -O2 and inspect assembly. Explain why an optimization preserves
observable behavior and why undefined behavior defeats that reasoning.

## 3. Languages and abstraction
A grammar describes valid syntax; operational semantics describes evaluation.
Lexical scope resolves names through program structure. A closure couples code
with its lexical environment. Implement an evaluator for integer literals,
addition and variables in Scheme or OCaml. Add an error for an unbound name.
Contrast static checking with runtime checking and document counterexamples.

## 4. Numerical and discrete mathematics
Bisection preserves a sign-changing interval for a continuous function.
Each iteration halves its width; after k steps width is initial_width / 2^k.
Floating point rounds many real values and can lose significance when subtracting
nearby values. Compare bisection with Newton iteration for square roots.
For discrete mathematics, prove the sum of integers from 1 through n by induction,
then compare the expression with the threaded laboratory.

## 5. Formal methods
A safety invariant is a property preserved by every legal transition.
To verify a transition, search for a state satisfying the invariant and violating
it after transition. If that formula is unsatisfiable, the modeled transition
preserves the property. A solver result is only as sound as the model.
Run the SMT example; change increment to decrement and inspect satisfiability.
Distinguish partial correctness from termination.

## 6. Parallel computation
Work W is total operations and span S is the longest dependence chain.
With P processors, execution time is bounded below by max(W/P,S).
A two-thread sum has independent partial results and a final join; startup and
synchronization may dominate for small inputs. Compare 1, 2 and 4 workers on
large arrays, holding the amount of work fixed. Record hardware and compiler.

## 7. Networks and cryptography
IP routes packets; TCP provides an ordered byte stream rather than message
boundaries. TLS authenticates and protects a connection when correctly validated.
A cryptographic digest is not encryption; it provides a fixed-length fingerprint.
Use the local manual pages for sockets, routes and OpenSSL. Do not scan other
systems without authorization. Never use predictable values for secret keys.

## 8. Research practice
A reproducible result identifies inputs, code revision, toolchain and machine.
Keep raw measurements and distinguish observed results from explanations.
Vary one independent variable at a time. Record failed hypotheses.
Use the offline NetBSD manual pages as a primary system reference and the library
index for further reading. The bundled handbook is introductory, not a substitute
for a full textbook or a claim of comprehensive coverage.
