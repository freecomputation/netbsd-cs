#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
struct job { int first, last, sum; };
static void *work(void *arg) {
    struct job *j = arg;
    for (int i = j->first; i <= j->last; ++i) j->sum += i;
    return NULL;
}
int main(void) {
    struct job a = {1,50,0}, b = {51,100,0};
    pthread_t t;
    if (pthread_create(&t, NULL, work, &a)) return EXIT_FAILURE;
    work(&b);
    if (pthread_join(t, NULL)) return EXIT_FAILURE;
    printf("%d\n", a.sum + b.sum);
    return EXIT_SUCCESS;
}
