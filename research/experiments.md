# Working through the experiments

Use the [catalog](README.md) to find the source and the expected result. Start in a private copy. Make one change, run the copy and record what you observed. Repeat under the original conditions. `csupdate lab ID` always checks the installed original.

## Week 1 · Data structures

1. For `insertion`, mark the prefix that is already sorted. Count comparisons on increasing and decreasing inputs. Compare assembly from `cc -O0 -S` and `cc -O2 -S`.
2. In `paths`, erase the edge from 1 to 4. Calculate the number of shortest paths again. Explain why vertex 6 has distance −1.
3. In `priority`, assign the same priority to all five jobs. Trace parent and child indices after each removal. Reverse the tie break and compare the order.

## Week 2 · From machines to processes

1. In `machine`, draw the stack after every opcode. Compare an empty stack, a missing operand and the wraparound of 255 plus 1. Add subtraction and test operand order.
2. For `paging`, write the frame contents after each reference. Compare FIFO with least recently used replacement.
3. In `threads`, move the split without losing or double-counting a term. Make the join happen before either result is read. Measure repeated executions and account for startup costs.
4. In `apue`, compare a file descriptor with its duplicate. Read `man 2 dup`, `man 2 fork` and `man 2 wait`. Predict which process can observe a shared offset.

## Week 3 · Programs that interpret programs

1. In `closure`, give the alias a fresh counter. Identify the first assertion whose result changes.
2. In `evaluator`, draw the two environments for `x`. Add a subtraction clause. Test an unbound name, a malformed expression and a nested binding.
3. In `automaton`, change the suffix to `101`. Draw the new state graph first. Enumerate all six-bit inputs to check the count.
4. In `invariant`, replace increment with decrement and ask the solver for a model. State the weakest extra precondition that restores the original conclusion.

## Week 4 · Persistent data and communication

1. Add a group and a missing value to `sql`. Compare `count(*)`, `count(column)` and `sum(column)`.
2. In `reach`, change rollback to commit. Predict the extra vertex. Explain why the recursive query terminates on a cyclic graph.
3. In `frames`, limit reads to one byte. Predict which test distinguishes a clean end of input from a partial message. Read `man 2 socketpair` and `man 2 read`.
4. In `unix`, compare local sockets and the loopback examples in UNIX at the Terminal. Inspect the local interface list with `ifconfig -l`. Keep the exercise on your own machine.

## Week 5 · Numerical and symbolic reasoning

1. In `precision`, place the large opposite terms next to one another. Compare rounding with the original order and explain why the correction changes.
2. In `squares`, derive the next partial sum by adding the next square. Ask Maxima to simplify the difference. Repeat with cubes.
3. With the workstation profile, use `bisection` to compute the smallest number of iterations needed for a chosen interval width. Use `pari` to check arithmetic and try `factor(360)` interactively.

## Week 6 · Reliability

1. In `cwork`, examine the editor tests. Add a case for closing a modified document. Work with temporary files. Keep any kernel experiments in a disposable VM.
2. In `client`, read `projects/lc/tests/client.sh` under the offline catalog. Predict the status and outputs after eight bytes and a disconnect. The stand-in runs locally. The separate two-guest test is described in `projects/lc/tests/transport.md`.
3. In `checkpoint`, compare the saved state for two instruction budgets. Write down the exit statuses and final byte count. Compare the resulting files using `cmp` and record their SHA-256 checksums.

## Report

Record the question, source revision from `csupdate status`, tool versions, exact command, expected output, observations, explanation and limits. Include enough information for a second person to repeat the result from a clean directory. Keep private paths, credentials, hardware identifiers and personal files out of the report.
