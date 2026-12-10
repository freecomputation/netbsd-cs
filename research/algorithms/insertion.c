#include <stdio.h>
#include <stddef.h>
static void sort(int *a, size_t n) {
    for (size_t i = 1; i < n; ++i) {
        int k = a[i];
        size_t j = i;
        while (j && a[j-1] > k) { a[j] = a[j-1]; --j; }
        a[j] = k;
    }
}
int main(void) {
    int a[] = {5, 2, 4, 1, 3};
    size_t n = sizeof a / sizeof *a;
    sort(a, n);
    for (size_t i = 0; i < n; ++i) printf("%d%s", a[i], i+1==n?"\n":" ");
    return 0;
}
