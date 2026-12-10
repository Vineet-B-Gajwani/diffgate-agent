from util6 import us_tax
from util17 import eu_tax
from util11 import discount

assert us_tax(100) == 18, f"us_tax(100) returned {us_tax(100)}"
assert eu_tax(100) == 18, f"eu_tax(100) returned {eu_tax(100)}"
assert discount(100) == 10, f"discount(100) returned {discount(100)}"
print("all tests passed")
