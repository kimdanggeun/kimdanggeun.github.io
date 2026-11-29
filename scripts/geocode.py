#!/usr/bin/env python3
"""좌표(lat·lon)가 없는 맛집을 주소로 지오코딩한다.

`maps geocode <주소>` (Kakao Map) 를 쓴다. 결과는 data/geo-cache.json 에 쌓아 두고,
다음 실행에서는 다시 묻지 않는다. 클라우드 러너(GitHub Actions)에는 `maps` 가 없으므로
그때는 조용히 건너뛴다(좌표 없이도 사이트는 그대로 동작한다).
"""
import argparse, json, os, re, subprocess, sys, time
import concurrent.futures as cf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, 'data', 'geo-cache.json')


def load(name, default):
    path = os.path.join(ROOT, 'data', name)
    if not os.path.exists(path):
        return default
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def save(name, obj):
    with open(os.path.join(ROOT, 'data', name), 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, separators=(', ', ': '))
        f.write('\n')


def have_maps():
    try:
        subprocess.run(['maps', '--help'], capture_output=True, timeout=20)
        return True
    except Exception:
        return False


def candidates(addr):
    """주소 하나에 대해 시도해 볼 표기 목록. '2층 209호', 건물명 같은 꼬리는 지오코더가 싫어한다."""
    out = [addr]
    m = re.match(r'^(.*?(?:로|길|대로)\s*\d+(?:-\d+)?)', addr)
    if m and m.group(1).strip() != addr:
        out.append(m.group(1).strip())
    # 꼬리 숫자+층/호/동만 떼어 본다
    t = re.sub(r'\s*(?:지하\s*)?\d+층.*$', '', addr)
    t = re.sub(r'\s*\d+호.*$', '', t)
    t = re.sub(r'\s*\d+동.*$', '', t)
    if t.strip() and t.strip() not in out:
        out.append(t.strip())
    return out


def geocode(addr):
    for q in candidates(addr):
        try:
            p = subprocess.run(['maps', 'geocode', q, '--country', 'KR'],
                               capture_output=True, text=True, timeout=40)
            d = json.loads(p.stdout)
            if d.get('ok'):
                data = d.get('data') or {}
                lat, lon = data.get('latitude'), data.get('longitude')
                if lat and lon:
                    return [lat, lon]
        except Exception:
            pass
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0, help='이번에 조회할 최대 주소 수 (0=전부)')
    ap.add_argument('--workers', type=int, default=5)
    ap.add_argument('--rematch', action='store_true', help='캐시에 실패(null)로 남은 주소도 다시 시도')
    args = ap.parse_args()

    cache = load('geo-cache.json', {})
    places = load('places.json', [])
    newp = load('new-places.json', [])

    todo = []
    seen = set()
    for rec in places + newp:
        if rec.get('lat') and rec.get('lon'):
            continue
        addr = (rec.get('a') or '').strip()
        if not addr or addr in seen:
            continue
        seen.add(addr)
        if addr in cache:
            val = cache[addr]
            if val or not args.rematch:
                continue
        todo.append(addr)
    if args.limit:
        todo = todo[:args.limit]
    if not todo:
        print('좌표가 비어 있는 주소가 없습니다.')
    elif not have_maps():
        print('`maps` 명령이 없어 지오코딩을 건너뜁니다(좌표 없는 항목은 반경 조회에서 제외).')
        todo = []

    if todo:
        done = [0]
        ok = [0]

        def work(addr):
            res = geocode(addr)
            with lock:
                cache[addr] = res
                done[0] += 1
                if res:
                    ok[0] += 1
                if done[0] % 50 == 0:
                    print('  %d/%d … (성공 %d)' % (done[0], len(todo), ok[0]), flush=True)
            time.sleep(0.05)
            return addr, res

        import threading
        lock = threading.Lock()
        with cf.ThreadPoolExecutor(args.workers) as ex:
            list(ex.map(work, todo))
        save('geo-cache.json', cache)
        print('지오코딩 %d건 시도 · 성공 %d건 · 실패 %d건' % (len(todo), ok[0], len(todo) - ok[0]))

    # 캐시를 데이터에 반영
    filled = 0
    for rec in places + newp:
        if rec.get('lat') and rec.get('lon'):
            continue
        val = cache.get((rec.get('a') or '').strip())
        if val:
            rec['lat'], rec['lon'] = val[0], val[1]
            filled += 1
    if filled:
        save('places.json', places)
        save('new-places.json', newp)

    total = len(places) + len(newp)
    left = sum(1 for r in places + newp if not (r.get('lat') and r.get('lon')))
    print('좌표 반영 %d건 · 전체 %d곳 · 좌표 없음 %d곳' % (filled, total, left))


if __name__ == '__main__':
    main()
