; A nonnegative counter remains nonnegative after increment.
(set-logic QF_LIA)
(declare-const n Int)
(assert (>= n 0))
(assert (< (+ n 1) 0))
(check-sat)
