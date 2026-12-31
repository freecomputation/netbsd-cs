/* A stable, bounded priority queue. Earlier arrivals win ties. */
#include <assert.h>
#include <stdio.h>

enum { capacity = 5 };
struct job { int priority; unsigned arrival; char name; };
struct queue { struct job heap[capacity]; unsigned size, next; };

static int
before(struct job lhs, struct job rhs)
{
    if (lhs.priority != rhs.priority)
        return lhs.priority < rhs.priority;
    return lhs.arrival < rhs.arrival;
}

static int
push(struct queue *q, int priority, char name)
{
    if (q->size == capacity)
        return 0;
    struct job item = { priority, q->next++, name };
    unsigned i = q->size++;
    while (i && before(item, q->heap[(i - 1) / 2])) {
        q->heap[i] = q->heap[(i - 1) / 2];
        i = (i - 1) / 2;
    }
    q->heap[i] = item;
    return 1;
}

static int
pop(struct queue *q, char *name)
{
    if (q->size == 0)
        return 0;
    *name = q->heap[0].name;
    struct job tail = q->heap[--q->size];
    unsigned i = 0;
    while (2 * i + 1 < q->size) {
        unsigned child = 2 * i + 1;
        if (child + 1 < q->size && before(q->heap[child + 1], q->heap[child]))
            child++;
        if (!before(q->heap[child], tail))
            break;
        q->heap[i] = q->heap[child];
        i = child;
    }
    q->heap[i] = tail;
    return 1;
}

int
main(void)
{
    struct queue q = {0};
    const int priorities[] = { 3, 1, 2, 1, 3 };
    char name;
    for (unsigned i = 0; i < capacity; i++) {
        if (!push(&q, priorities[i], (char)('A' + i)))
            return 1;
        for (unsigned j = 1; j < q.size; j++)
            assert(!before(q.heap[j], q.heap[(j - 1) / 2]));
    }
    if (push(&q, 0, 'F'))
        return 1;
    while (pop(&q, &name))
        putchar(name);
    putchar('\n');
    return q.size != 0;
}
