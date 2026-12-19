from lib import *
compare("t2_code", [
 ("loop 1000 passes", "/loop?n=1000", 20, 1, None), ("loop 100000 passes", "/loop?n=100000", 4, 1, None),
 ("loop 1000000 passes", "/loop?n=1000000", 2, 1, None), ("library CPU work", "/lib?n=2000", 6, 1, None), ("1000 rows in memory", "/rows?n=1000", 10, 1, None), ("20000 rows in memory", "/rows?n=20000", 3, 1, None)],
 ["base", "on", "nosave", "off"], [20604, 20605, 20606, 20607], 5)
