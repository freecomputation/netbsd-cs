/* Compare left-to-right addition with Neumaier's compensated summation. */
#include <float.h>
#include <math.h>
#include <stdio.h>

int
main(void)
{
    /* In binary64 the next number above 2^53 is 2^53 + 2. */
    if (FLT_RADIX != 2 || DBL_MANT_DIG != 53)
        return 1;
    const double terms[] = { 0x1p53, 1.0, -0x1p53 };
    double sum = 0.0, correction = 0.0;
    for (size_t i = 0; i < sizeof terms / sizeof *terms; i++) {
        double x = terms[i];
        double next = sum + x;
        if (fabs(sum) >= fabs(x))
            correction += (sum - next) + x;
        else
            correction += (x - next) + sum;
        sum = next;
    }
    printf("plain %.0f, compensated %.0f\n", sum, sum + correction);
    return 0;
}
