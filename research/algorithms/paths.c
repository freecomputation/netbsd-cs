/* Count shortest paths without enumerating every path. Vertex 6 is isolated. */
#include <assert.h>
#include <stdio.h>

enum { N = 7 };
static const int edge[N][N] = {
    [0] = {[1] = 1, [2] = 1},
    [1] = {[3] = 1, [4] = 1},
    [2] = {[3] = 1},
    [3] = {[0] = 1, [5] = 1},
    [4] = {[5] = 1}
};

int main(void)
{
    int distance[N], ways[N] = {1}, queue[N] = {0};
    int head = 0, tail = 1;
    for (int v = 0; v < N; v++) distance[v] = -1;
    distance[0] = 0;
    while (head < tail) {
        const int u = queue[head++];
        for (int v = 0; v < N; v++) {
            if (!edge[u][v]) continue;
            if (distance[v] < 0) {
                distance[v] = distance[u] + 1;
                assert(tail < N);
                queue[tail++] = v;
            }
            if (distance[v] == distance[u] + 1) ways[v] += ways[u];
        }
    }
    assert(distance[6] == -1 && ways[6] == 0);
    printf("distance %d, paths %d\n", distance[5], ways[5]);
    return 0;
}
