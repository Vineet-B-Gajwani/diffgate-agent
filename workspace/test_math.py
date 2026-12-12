from math_utils import add

assert add(2, 3) == 5, f"add(2, 3) returned {add(2, 3)}"
assert add(0, 0) == 0, f"add(0, 0) returned {add(0, 0)}"
assert add(-1, 1) == 0, f"add(-1, 1) returned {add(-1, 1)}"
print("all tests passed")