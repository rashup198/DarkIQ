import csv
from collections import Counter

with open("store_map.csv") as f:
    rows = list(csv.DictReader(f))

expected = {"Delhi": 445, "Gurugram": 182, "Noida": 88,
            "Ghaziabad": 82, "Faridabad": 59, "Bengaluru": 407}

found = Counter(r["city"] for r in rows)
total_found = 0
total_expected = 0
for city, target in expected.items():
    n = found[city]
    total_found += n
    total_expected += target
    pct = n / target * 100
    flag = "✅" if pct >= 80 else "⚠️" if pct >= 50 else "❌"
    print(f"  {flag} {city:<12} found={n:>4}  expected={target:>4}  ({pct:.0f}%)")

print(f"\nTotal: {total_found} / {total_expected} ({total_found/total_expected*100:.0f}%)")