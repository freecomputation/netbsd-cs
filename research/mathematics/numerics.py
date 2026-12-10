"""Bisection with a maintained sign-changing bracket."""
import math
a, b = 1.0, 2.0
for _ in range(45):
    m = (a + b) / 2
    if m * m < 2:
        a = m
    else:
        b = m
assert abs((a + b) / 2 - math.sqrt(2)) < 1e-12
print("PASS numerical bisection")
