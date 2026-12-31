# FIFO page replacement. A hit leaves the insertion order unchanged.
function misses(frames,  slot, present, hand, n, i, page) {
    hand = n = 0
    for (i = 1; i <= count; i++) {
        page = trace[i]
        if (page in present) continue
        if (hand in slot) delete present[slot[hand]]
        slot[hand] = page
        present[page] = 1
        hand = (hand + 1) % frames
        n++
    }
    return n
}
BEGIN {
    count = split("1 2 3 4 1 2 5 1 2 3 4 5", trace)
    print misses(3), misses(4)
}
