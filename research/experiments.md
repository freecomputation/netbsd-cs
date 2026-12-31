# Work through the experiments

Run `csupdate lab --list` to see the experiments. Work as an ordinary user. Make a private copy of the relevant directory from `csupdate resources` before editing. Each run uses scratch space and checks an observable result.

| Command after `csupdate lab` | Prediction to make before running | Change to try |
| --- | --- | --- |
| `paths` | How many shortest paths reach vertex 5? | Remove the edge from 1 to 4. Explain why the distance stays the same. |
| `machine` | Which instruction changes the stack height by zero or one? | Trace the program counter and stack pointer. Add subtraction and tests for operand order. |
| `paging` | Can a larger FIFO cache cause more misses? | Write down the contents of each frame after each reference. Then try LRU. |
| `closure` | Which two Lua functions share state? | Replace `alias` with a third call to `counter` and predict the first failing assertion. |
| `automaton` | How many six-bit strings end in `01`? | Replace the suffix with `101` and draw the state graph first. |
| `reach` | Does a rolled-back edge affect graph traversal? | Replace `ROLLBACK` with `COMMIT` and explain how the cycle terminates. |
| `apue` | Which process owns the file offset after duplication? | Read the generated guide and repeat the copy test at multiples of the buffer size. |
| `unix` | How can a receiver process a short read? | Compare the stream, framing, local socket and loopback exercises in UNIX at the Terminal. |
| `cwork` | What does the editor retain across commands? | Extend the test for unsaved edits. Keep kernel exercises in a separate disposable VM. |
| `checkpoint` | Does suspending execution change the final state? | Change the first instruction budget and compare the final state with uninterrupted execution. |
| `client` | Will an interrupted stream retry automatically? | Read the stub in `projects/lc/tests/client.sh`. This experiment has no remote guest. |

The original six experiments remain in [the research index](README.md). Use `csupdate books` for the offline editions. The NetBSD source archives in the offline collection match the release sets. Extract only the subtrees you need into a new working directory.
