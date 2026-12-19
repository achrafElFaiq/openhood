from lib import *
big = json.dumps({"text": "a" * 1_000_000}).encode()
compare("t1_sequential", [
 ("zero (async)", "/zero", 150, 1, None), ("zero (sync def)", "/zero_sync", 150, 1, None), ("3 calls", "/few", 150, 1, None),
 ("100 calls", "/many?n=100", 40, 1, None), ("1000 calls", "/many?n=1000", 12, 1, None), ("10000 calls", "/many?n=10000", 3, 1, None),
 ("slow 50 ms", "/slow", 8, 1, None), ("1 MB body", "/blob", 10, 1, big)],
 ["base", "on", "nosave", "off"], [20600, 20601, 20602, 20603], 5)
