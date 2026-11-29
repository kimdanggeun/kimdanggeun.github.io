#!/usr/bin/env python3
"""index.html 의 인라인 JS 를 QuickJS + 가짜 DOM 으로 실행해 동작을 확인한다.

확인하는 것:
 ① 스크립트가 오류 없이 로드·렌더되는가
 ② 분류 칩 첫 번째가 ♾️ 뷔페·리필 인가
 ③ 기본 정렬이 랜덤인가(두 번 실행하면 첫 카드 순서가 다른가) · 이름순 정렬 동작
 ④ 내 주변 반경(위치 허용·거부) 동작과 카드 거리 표시
 ⑤ 다시 섞기 버튼이 순서를 바꾸는가
"""
import json, re, sys

try:
    import quickjs
except ImportError:
    print('quickjs 없음 → 건너뜀')
    sys.exit(0)

ROOT = __file__.rsplit('/scripts/', 1)[0]
html = open(ROOT + '/index.html', encoding='utf-8').read()
src = max(re.findall(r'<script(?![^>]*application/ld\+json)[^>]*>(.*?)</script>', html, re.S), key=len)

STUB = r'''
var __store = {};
var localStorage = {
  getItem: function (k) { return __store[k] === undefined ? null : __store[k]; },
  setItem: function (k, v) { __store[k] = String(v); }
};
function CL(el) { this.el = el; }
CL.prototype.add = function () {}; CL.prototype.remove = function () {};
CL.prototype.contains = function () { return false; };
CL.prototype.toggle = function () {};
function El(tag) {
  this.tagName = (tag || 'div').toUpperCase();
  this.children = []; this.className = ''; this._text = ''; this._html = '';
  this.style = {}; this.dataset = {}; this.attrs = {}; this.classList = new CL(this);
  this.parentNode = null; this.hidden = false; this.value = ''; this.disabled = false;
  this.scrollIntoView = function () {}; this.focus = function () {}; this.blur = function () {};
  this.click = function () { if (this.onclick) this.onclick({ target: this }); };
}
El.prototype.appendChild = function (c) { this.children.push(c); c.parentNode = this; return c; };
El.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); if (k === 'hidden') this.hidden = true; };
El.prototype.getAttribute = function (k) { return this.attrs[k]; };
El.prototype.querySelectorAll = function (sel) {
  var cls = sel.replace('.', '').split(' ')[0];
  var out = [];
  (function walk(n) {
    (n.children || []).forEach(function (c) {
      if ((c.className || '').split(/\s+/).indexOf(cls) > -1) out.push(c);
      walk(c);
    });
  })(this);
  return out;
};
El.prototype.querySelector = function (sel) { return this.querySelectorAll(sel)[0] || null; };
Object.defineProperty(El.prototype, 'textContent', {
  get: function () { return this._text; },
  set: function (v) { this._text = String(v); this.children = []; }
});
Object.defineProperty(El.prototype, 'innerHTML', {
  get: function () { return this._html; },
  set: function (v) { this._html = String(v); this.children = []; }
});
var NODES = {};
function mk(id) { var e = new El('div'); e.id = id; NODES[id] = e; return e; }
['subTotal', 'q', 'qclear', 'hitbar', 'hitText', 'resetAll', 'sTotal', 'sNew', 'sRegions', 'sVisited',
 'areaChips', 'catChips', 'radiusChips', 'fDistrict', 'sort', 'grid', 'count', 'hint', 'more',
 'digWrap', 'digStat', 'digApi', 'digMore', 'digReset', 'digSrc', 'digGrid', 'empty', 'emptyHint',
 'resetAll2', 'overlay', 'pName', 'pMeta', 'pBody', 'pClose', 'pNaver', 'pGoogle', 'pReroll',
 'digBtn', 'rtBtn', 'randBtn', 'shuffleBtn', 'onlyVisited', 'exportBtn', 'geoNote'].forEach(mk);
[5, 10, 20].forEach(function (r) {
  var b = new El('button'); b.className = 'chip near'; b.dataset.r = String(r);
  b.textContent = '📍 내 주변 ' + r + 'km'; NODES['radiusChips'].appendChild(b);
});
var MAIN = new El('main');
var document = {
  getElementById: function (id) { return NODES[id] || null; },
  createElement: function (t) { return new El(t); },
  createDocumentFragment: function () { return new El('fragment'); },
  querySelector: function (s) { return s === 'main' ? MAIN : null; },
  querySelectorAll: function () { return []; },
  addEventListener: function () {}
};
var window = { scrollTo: function () {}, addEventListener: function () {} };
var navigator = { geolocation: null };
var location = { search: '', pathname: '/' };
var history = { replaceState: function () {} };
var URL = { createObjectURL: function () { return 'blob:x'; }, revokeObjectURL: function () {} };
function Blob() {}
function URLSearchParams() { this.get = function () { return null; }; this.set = function () {}; this.toString = function () { return ''; }; }
function fetch() { return new Promise(function () {}); }
document.addEventListener = function () {};
'''


def run(geo=None, reload_random=False):
    ctx = quickjs.Context()
    ctx.eval(STUB)
    if geo:
        ctx.eval(geo)
    # 두 번째 실행에서 '새로고침'처럼 다른 난수를 쓰게 한다
    if reload_random:
        ctx.eval('Math.random = (function(){var s=123456789;return function(){s=(s*1103515245+12345)%2147483648;return s/2147483648;};})();')
    ctx.eval(src)
    return ctx


def card_names(ctx, n=3):
    return ctx.eval("(function(){var g=document.getElementById('grid').children[0];"
                    "if(!g)return '(목록 없음)';"
                    "return g.children.slice(0,%d).map(function(c){var l=c.children[0].children[0];"
                    "return l.children[0].innerHTML||l.children[0].textContent;}).join(' | ');})()" % n)


def count(ctx):
    return ctx.eval("document.getElementById('count').textContent")


print('== ① 로드'.ljust(40), end=' ')
try:
    c1 = run()
    print('OK · 전체', c1.eval("document.getElementById('sTotal').textContent"), '· 목록', count(c1))
except Exception as e:
    print('실패:', e)
    sys.exit(1)

print('== ② 분류 칩 순서'.ljust(40), end=' ')
first = c1.eval("document.getElementById('catChips').children[0].textContent")
allcats = c1.eval("document.getElementById('catChips').children.map(function(b){return b.textContent;}).join(',')")
print(first, '|', allcats)
assert first.strip().endswith('뷔페·리필'), '첫 칩이 뷔페·리필이 아님'

print('== ③ 기본 정렬 랜덤'.ljust(40), end=' ')
a = card_names(c1, 4)
c2 = run(reload_random=True)
b = card_names(c2, 4)
print('\n   A:', a, '\n   B:', b)
print('   →', '다른 순서 OK' if a != b else '같은 순서(문제)')

print('== ③-2 이름순'.ljust(40), end=' ')
c1.eval("document.getElementById('sort').value='name';document.getElementById('sort').onchange({target:{value:'name'}})")
print(card_names(c1, 3))
c1.eval("document.getElementById('sort').onchange({target:{value:'random'}})")

print('== ④ 반경 거부'.ljust(40), end=' ')
c3 = run("navigator.geolocation={getCurrentPosition:function(ok,fail){fail({code:1});}};")
c3.eval("document.getElementById('radiusChips').children[1].onclick()")
print(c3.eval("document.getElementById('geoNote').textContent"), '| 건수', count(c3))

print('== ④-2 반경 10km 허용'.ljust(40), end=' ')
GEO = ("navigator.geolocation={getCurrentPosition:function(ok,fail){ok({coords:{latitude:37.5665,longitude:126.9780}});}};")
c4 = run(GEO)
c4.eval("document.getElementById('radiusChips').children[1].onclick()")
print(c4.eval("document.getElementById('geoNote').textContent"), '| 건수', count(c4))
print('   상위 카드:', card_names(c4, 3))
dist = c4.eval("(function(){var g=document.getElementById('grid').children[0];for(var i=0;i<g.children.length;i++){var cc=g.children[i];for(var j=0;j<cc.children.length;j++){if(cc.children[j].className==='dist')return cc.children[j].textContent;}}return '(없음)';})()")
print('   카드 거리 표시:', dist)

print('== ④-3 가까운 순'.ljust(40), end=' ')
c4.eval("document.getElementById('sort').onchange({target:{value:'near'}})")
print(card_names(c4, 3))

print('== ⑤ 다시 섞기'.ljust(40), end=' ')
before = card_names(c4, 4)
c4.eval("document.getElementById('shuffleBtn').onclick()")
after = card_names(c4, 4)
print('바뀜 OK' if before != after else '그대로(문제)', '|', after)

print('== ⑥ 검색 + 반경 동시'.ljust(40), end=' ')
c4.eval("document.getElementById('q').oninput({target:{value:'공덕'}})")
print(count(c4), '|', card_names(c4, 2))
