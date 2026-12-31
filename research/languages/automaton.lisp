;; State is the longest suffix that is also a prefix of the target 01.
(defun accepts (word)
  (let ((state :start))
    (loop for c across word do
      (setf state
            (case c
              (#\0 :zero)
              (#\1 (if (eq state :zero) :accepted :start))
              (t (return-from accepts nil)))))
    (eq state :accepted)))
(assert (not (accepts "")))
(assert (not (accepts "010")))
(assert (not (accepts "x01")))
(assert (accepts "10101"))
(format t "~D~%" (loop for n below 64 count (accepts (format nil "~6,'0B" n))))
