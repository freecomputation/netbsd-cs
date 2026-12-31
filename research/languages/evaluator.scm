;; Interpret a tiny expression language. Environment order implements shadowing.
(use-modules (ice-9 match))

(define (evaluate expr env)
  (match expr
    ((? number? n) n)
    ((? symbol? s)
     (let ((entry (assq s env)))
       (if entry (cdr entry) (error "unbound variable" s))))
    (('+ a b) (+ (evaluate a env) (evaluate b env)))
    (('* a b) (* (evaluate a env) (evaluate b env)))
    (('bind (? symbol? name) value body)
     (evaluate body (acons name (evaluate value env) env)))
    (_ (error "invalid expression" expr))))

;; The inner binding sees the old x on its right-hand side. It then goes away.
(display (evaluate '(bind x 6 (+ (bind x (+ x 3) (* x 4)) x)) '()))
(newline)
