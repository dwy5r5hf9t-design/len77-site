#!/usr/bin/env python3
import json, re, shutil, sys
from datetime import datetime, timedelta, timezone

PATH = '/home/a1329257/len77_data/status.json'
BAK  = PATH + '.bak'
LAT2CYR = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")
PLATE_OK = set("АВЕКМНОРСТУХ0123456789")

def fail(m):
    print('Ошибка: ' + m); sys.exit(1)

def norm_plate(s):
    return re.sub(r'[\s\-]', '', str(s)).upper().translate(LAT2CYR)

def norm_phone(s):
    d = re.sub(r'\D', '', str(s))
    if len(d) == 11 and d[0] in '78':
        d = d[1:]
    return d

def load():
    with open(PATH, encoding='utf-8') as f:
        return json.load(f)

def calc_i(a):
    return 'X' if len(a.get('plate', [])) > int(a.get('cars', 0)) else 'O'

def save(data):
    shutil.copy2(PATH, BAK)
    data['updated'] = datetime.now(timezone(timedelta(hours=3))).strftime('%d.%m.%Y, %H:%M МСК')
    keys = ['updated'] + [k for k in data if k not in ('updated', 'apartments')] + ['apartments']
    out = ['{']
    for idx, k in enumerate(keys):
        v = data[k]
        tail = ',' if idx < len(keys) - 1 else ''
        if k == 'apartments':
            out.append('  "apartments": [')
            for j, a in enumerate(v):
                t = ',' if j < len(v) - 1 else ''
                out.append('    ' + json.dumps(a, ensure_ascii=False) + t)
            out.append('  ]' + tail)
        elif isinstance(v, (dict, list)):
            block = json.dumps(v, ensure_ascii=False, indent=2).split('\n')
            out.append('  ' + json.dumps(k, ensure_ascii=False) + ': ' + block[0])
            for ln in block[1:]:
                out.append('  ' + ln)
            out[-1] += tail
        else:
            out.append('  ' + json.dumps(k, ensure_ascii=False) + ': ' + json.dumps(v, ensure_ascii=False) + tail)
    out.append('}')
    with open(PATH, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')

def do_add(args):
    if not args:
        fail('usage: add <кв> [target=0|1] [cars=N] [plate=НОМЕР] [phone=9XXXXXXXXX]')
    try:
        n = int(args[0])
    except ValueError:
        fail('номер квартиры должен быть числом')
    if n <= 0:
        fail('номер квартиры должен быть положительным')
    data = load()
    apts = data.setdefault('apartments', [])
    rec = next((a for a in apts if int(a['n']) == n), None)
    is_new = rec is None
    if is_new:
        rec = {'n': n, 'target': 0, 'cars': 0, 'i': 'O', 'plate': [], 'phones': []}
    rec.setdefault('plate', []); rec.setdefault('phones', [])
    before = json.loads(json.dumps(rec))
    ops = {'plate': {'set': [], 'add': [], 'del': []},
           'phones': {'set': [], 'add': [], 'del': []}}
    for arg in args[1:]:
        if '=' not in arg:
            fail('ожидается поле=значение, получено: ' + arg)
        k, v = arg.split('=', 1)
        k, v = k.strip().lower(), v.strip()
        if k in ('target', 'cars'):
            if not re.fullmatch(r'\d+', v):
                fail(k + ' должно быть целым неотрицательным числом')
            iv = int(v)
            if k == 'target' and iv not in (0, 1):
                fail('target может быть только 0 или 1')
            rec[k] = iv
            continue
        if k in ('plate', 'plates'):
            key = 'plate'
        elif k in ('phone', 'phones'):
            key = 'phones'
        else:
            fail('неизвестное поле: ' + k)
        mode = 'set'
        if v[:1] == '+':
            mode, v = 'add', v[1:]
        elif v[:1] == '-':
            mode, v = 'del', v[1:]
        if not v:
            fail('пустое значение у ' + k)
        if key == 'plate':
            val = norm_plate(v)
            bad = set(val) - PLATE_OK
            if bad:
                fail('недопустимые символы в номере ' + val + ': ' + ''.join(sorted(bad)))
        else:
            val = norm_phone(v)
            if not (len(val) == 10 and val[0] == '9'):
                fail('телефон должен быть 10 цифр и начинаться с 9: ' + v)
            val = int(val)
        ops[key][mode].append(val)
    for key in ('plate', 'phones'):
        o = ops[key]
        if o['set']:
            rec[key] = list(dict.fromkeys(o['set']))
        for v in o['add']:
            if v not in rec[key]:
                rec[key].append(v)
        for v in o['del']:
            rec[key] = [x for x in rec[key] if x != v]
    rec['i'] = calc_i(rec)
    if is_new:
        apts.append(rec)
        apts.sort(key=lambda a: int(a['n']))
    save(data)
    print(('Добавлена' if is_new else 'Обновлена') + ' кв. %d' % n)
    for k in ('target', 'cars', 'i', 'plate', 'phones'):
        b, a = before.get(k), rec.get(k)
        if is_new:
            print('  %s: %s' % (k, json.dumps(a, ensure_ascii=False)))
        elif b != a:
            print('  %s: %s -> %s' % (k, json.dumps(b, ensure_ascii=False), json.dumps(a, ensure_ascii=False)))
    print('Дата: ' + data['updated'])
    print('Бэкап: ' + BAK)

def do_del(args):
    if not args:
        fail('usage: del <кв>')
    try:
        n = int(args[0])
    except ValueError:
        fail('номер квартиры должен быть числом')
    data = load()
    apts = data.get('apartments', [])
    rec = next((a for a in apts if int(a['n']) == n), None)
    if rec is None:
        fail('квартира %d не найдена' % n)
    data['apartments'] = [a for a in apts if int(a['n']) != n]
    save(data)
    print('Удалена кв. %d' % n)
    print('  ' + json.dumps(rec, ensure_ascii=False))
    print('Дата: ' + data['updated'])
    print('Бэкап: ' + BAK)

if __name__ == '__main__':
    if len(sys.argv) < 2:
        fail('usage: add|del ...')
    cmd = sys.argv[1]
    if cmd == 'add':
        do_add(sys.argv[2:])
    elif cmd == 'del':
        do_del(sys.argv[2:])
    else:
        fail('неизвестная команда: ' + cmd)
