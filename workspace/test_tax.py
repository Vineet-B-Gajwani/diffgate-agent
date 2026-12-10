from billing import calculate_tax

assert calculate_tax(100) == 18, f"calculate_tax(100) returned {calculate_tax(100)}"
print("all tests passed")
