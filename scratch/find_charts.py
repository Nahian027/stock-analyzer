with open("app.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

for i, line in enumerate(lines):
    for term in ["build_pattern_chart", "Last 60 Days", "max_lookback", "60 Days", "build_advanced_chart"]:
        if term in line:
            print(f"{i+1}: {term} -> {line.strip()[:100]}")
