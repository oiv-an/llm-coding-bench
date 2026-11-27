import sys
sys.path.insert(0, '.')
from logstats import parse_line

with open('data/access.log', 'r') as f:
    for i, line in enumerate(f):
        if i >= 10:
            break
        result = parse_line(line)
        print(f"{i}: {result}")
        if result is None:
            print(f"   line: {line.strip()}")