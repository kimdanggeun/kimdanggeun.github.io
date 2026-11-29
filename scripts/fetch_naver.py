#!/usr/bin/env python3
"""네이버지도 공유 즐겨찾기 폴더 → data/places.json 동기화.

왜 필요한가: 사이트의 네이버지도 목록은 2026-11-26에 한 번 긁어 온 스냅샷이라,
그 뒤에 사용자가 지도에 저장한 곳(예: 삼환소한마리)이 사이트에 안 들어왔다.
이 스크립트가 공유 폴더를 다시 읽어 새로 저장된 곳을 채우고, 이미 있는 곳은
좌표·주소·분류를 최신으로 맞춘다.

- 폴더 목록: data/naver-folders.json  ([{code, shareId, label, tags}])
- 페이지당 20건까지만 주는 API라 20건씩 끝까지 넘긴다.
- 로그인 없이 열리는 '공유' 폴더만 읽는다(사용자가 공유 링크로 넘긴 그 폴더).
"""
import argparse, json, os, re, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import regions  # noqa: E402

UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/139.0 Safari/537.36')
API = ('https://pages.map.naver.com/save-pages/api/maps-bookmark/v3/shares/%s/bookmarks'
       '?placeInfo=true&start=%d&limit=20&sort=lastUseTime&mcids=ALL&createIdNo=true')

DONG_RE = re.compile(r'([가-힣0-9]+동(?:\d가)?)')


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


def norm_name(s):
    return re.sub(r'[\s()\[\]{}·.,\'"`~!?\-_/&+]', '', s or '').lower()


def fetch_folder(share_id, pause=0.25, max_pages=800, tries=3):
    out, start, total = [], 0, None
    while start < max_pages * 20:
        url = API % (share_id, start)
        req = urllib.request.Request(url, headers={
            'User-Agent': UA,
            'Referer': 'https://pages.map.naver.com/save-pages/pc/detail-list/' + share_id,
        })
        data = None
        for attempt in range(tries):
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    data = json.loads(r.read().decode('utf-8'))
                break
            except Exception as e:
                if attempt == tries - 1:
                    print('  ! %s page %d 실패: %s' % (share_id, start, e))
                time.sleep(2 + attempt * 3)
        if data is None:
            break
        folder = data.get('folder') or {}
        if total is None:
            total = folder.get('bookmarkCount')
        batch = data.get('bookmarkList') or []
        out.extend(batch)
        if not batch or len(batch) < 20 or (total and len(out) >= total):
            break
        start += 20
        time.sleep(pause)
    return out, total


def make_record(b, folder_meta, today):
    name = (b.get('name') or '').strip()
    addr = (b.get('address') or '').strip()
    if not name:
        return None
    rec = {
        'n': name,
        'c': b.get('mcidName') or '',
        'a': addr,
        'r': '',
        'd': (DONG_RE.search(addr).group(1) if DONG_RE.search(addr) else ''),
        's': str(b.get('sid') or ''),
        'm': '',
        'ls': [folder_meta['label']],
        't': list(folder_meta.get('tags') or []),
        'fine': False, 'oma': False, 'mi': '',
        'v': today,
        'src': 'naver-map',
    }
    if b.get('px') and b.get('py'):
        # 네이버 지도 API의 px = 경도(x, lon), py = 위도(y, lat)
        rec['lat'], rec['lon'] = b['py'], b['px']
    regions.apply(rec, 'r')
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0, help='새로 추가할 최대 개수 (0=무제한)')
    ap.add_argument('--pause', type=float, default=0.25, help='페이지 사이 대기(초)')
    ap.add_argument('--cache-dir', default='', help='이미 받아 둔 <code>.json 폴더 파일을 쓰면 네이버를 다시 두드리지 않는다')
    args = ap.parse_args()

    conf = load('naver-folders.json', {})
    if not conf:
        # 공유 폴더 id 는 저장소(공개)에 두지 않는다 — 작업 폴더 옆에 따로 둔다.
        alt = os.path.join(os.path.dirname(ROOT), 'kimdanggeun-naver', 'folders.json')
        if os.path.exists(alt):
            with open(alt, encoding='utf-8') as f:
                conf = json.load(f)
    folders = conf.get('folders', []) if isinstance(conf, dict) else conf
    if not folders:
        print('data/naver-folders.json 이 없습니다 — 동기화할 공유 폴더가 없습니다.')
        return

    places = load('places.json', [])
    by_sid = {}
    by_name = {}
    for rec in places:
        sid = str(rec.get('s') or '')
        if sid:
            by_sid[sid] = rec
        by_name.setdefault(norm_name(rec.get('n')), rec)

    today = time.strftime('%Y-%m-%d')
    added = updated = 0
    seen = 0
    new_records = []
    for meta in folders:
        share_id = meta.get('shareId')
        if not share_id:
            continue
        bookmarks, total = [], None
        if args.cache_dir:
            cached = os.path.join(args.cache_dir, (meta.get('code') or '') + '.json')
            if os.path.exists(cached):
                with open(cached, encoding='utf-8') as f:
                    cd = json.load(f)
                bookmarks = cd.get('bookmarks') or []
                total = (cd.get('folder') or {}).get('bookmarkCount')
        if not bookmarks:
            bookmarks, total = fetch_folder(share_id, args.pause)
        got = 0
        miss = 0
        for b in bookmarks:
            sid = str(b.get('sid') or '')
            nm = norm_name(b.get('name'))
            if not nm:
                continue
            seen += 1
            got += 1
            rec = by_sid.get(sid) or by_name.get(nm)
            if rec is not None:
                # 좌표가 비어 있으면 지도 좌표로 채우고, 분류·주소는 비었을 때만 보강한다.
                if b.get('px') and b.get('py') and not (rec.get('lat') and rec.get('lon')):
                    rec['lat'], rec['lon'] = b['py'], b['px']
                    updated += 1
                ls = rec.get('ls') if isinstance(rec.get('ls'), list) else []
                if meta['label'] not in ls:
                    ls = ls + [meta['label']]
                    rec['ls'] = ls
                if not rec.get('s') and sid:
                    rec['s'] = sid
                if not rec.get('a') and b.get('address'):
                    rec['a'] = b['address']
                    regions.apply(rec, 'r' if 'r' in rec else 'reg')
                continue
            if args.limit and added >= args.limit:
                miss += 1
                continue
            new = make_record(b, meta, today)
            if not new:
                continue
            new_records.append(new)
            by_sid[sid] = new
            by_name[nm] = new
            added += 1
        print('%s · %s | 폴더 %s곳 · 확인 %d곳 · 새로 %d곳' %
              (meta.get('label'), (meta.get('name') or share_id), total, got, added))

    if new_records:
        places.extend(new_records)
        save('places.json', places)
    print('네이버지도 동기화: 읽은 항목 %d · 새로 추가 %d · 좌표 보강 %d · 전체 %d곳' %
          (seen, added, updated, len(places)))


if __name__ == '__main__':
    main()
