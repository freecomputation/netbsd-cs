-- Each call closes over a fresh variable. Two references can share a closure.
local function counter(n)
    return function(delta)
        n = n + delta
        return n
    end
end
local a, b = counter(10), counter(10)
local alias = a
assert(a(1) == 11)
assert(alias(4) == 15)
assert(b(1) == 11)
print(string.format('%d %d', a(-1), b(0)))
