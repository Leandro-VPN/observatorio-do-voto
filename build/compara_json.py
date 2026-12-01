"""Lista as folhas diferentes entre dois JSON. Uso: python build/compara_json.py antes.json depois.json [ignorar,...]"""
import json
import sys


def folhas(o, p=''):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from folhas(v, f'{p}/{k}')
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from folhas(v, f'{p}[{i}]')
    else:
        yield p, o


a = dict(folhas(json.load(open(sys.argv[1], encoding='utf-8'))))
b = dict(folhas(json.load(open(sys.argv[2], encoding='utf-8'))))
ign = sys.argv[3].split(',') if len(sys.argv) > 3 else []
n = 0
for k in sorted(set(a) | set(b)):
    if any(i in k for i in ign):
        continue
    x, y = a.get(k, '<ausente>'), b.get(k, '<ausente>')
    if x != y:
        if isinstance(x, float) and isinstance(y, float) and abs(x - y) <= 1e-9 * max(1, abs(x)):
            continue
        n += 1
        if n <= 80:
            print(f'{k}: {str(x)[:110]} -> {str(y)[:110]}')
print('folhas diferentes:', n, 'de', len(set(a) | set(b)))
