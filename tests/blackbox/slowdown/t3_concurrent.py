from lib import *
compare("t3_concurrent", [
 ("zero x10", "/zero", 400, 10, None), ("3 calls x10", "/few", 300, 10, None), ("100 calls x10", "/many?n=100", 100, 10, None),
 ("1000 calls x10", "/many?n=1000", 20, 10, None), ("slow 50 ms x20", "/slow", 100, 20, None), ("slow 50 ms x100", "/slow", 300, 100, None), ("slow sync x20", "/slow_sync", 100, 20, None)],
 ["base", "on", "nosave"], [20608, 20609, 20610], 5)
