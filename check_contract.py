#!/usr/bin/env python3
"""check_contract.py — بوابة عقد الفيدات (main 2026-12-30 17:30).

بيقرا feed_contract.json (المستخرج من كود التطبيق 1.0.296 نفسه) ويفحص كل فيد:
شكل الملف · أسماء الحقول · أنواعها · مفاتيح الفريمات · الخطوط.
أي حقل مطلوب ناقص أو اسمه مختلف = مخالفة → البوابة بترفض النشر.
بيكتب contract_report.json (منشور) بالنتيجة والسبب.

الاستخدام:
  python3 check_contract.py                 # يفحص المنشور لايف (raw + كاش بستر)
  python3 check_contract.py --local         # يفحص الملفات المحلية في ~/pa
  python3 check_contract.py --only a.json,b.json
  python3 check_contract.py <local files...>  # وضع بوابة النشر: يفحص الملفات دي بس (محلي)
"""
import datetime
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CAI = datetime.timezone(datetime.timedelta(hours=2))
RAW = 'https://raw.githubusercontent.com/usrishoaieb-eng/egx-reports/main/'
CONTRACT = os.path.join(HERE, 'feed_contract.json')
REPORT = os.environ.get('CONTRACT_REPORT') or os.path.join(HERE, 'contract_report.json')

TYPES = {
    'string': lambda v: isinstance(v, str),
    'number': lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    'integer': lambda v: isinstance(v, int) and not isinstance(v, bool),
    'array': lambda v: isinstance(v, list),
    'object': lambda v: isinstance(v, dict),
    'boolean': lambda v: isinstance(v, bool),
    'any': lambda v: True,
}


def ok_type(v, t):
    nullable = t.endswith('?')
    t = t.rstrip('?')
    if v is None:
        return nullable
    fn = TYPES.get(t)
    return fn(v) if fn else True


def _head_json(path):
    """قراءة من HEAD (contents API) — raw بيمشي بكاش CDN وبيقرا نسخة قديمة بعد الرفع (main 30/12 17:50)."""
    import base64
    tokp = '/home/sandbox/.vault/github-egx-reports-token-243561/password'
    try:
        tok = open(tokp).read().strip()
    except Exception:
        return None
    req = urllib.request.Request('https://api.github.com/repos/usrishoaieb-eng/egx-reports/contents/' + path,
                                 headers={'Authorization': 'Bearer ' + tok, 'Accept': 'application/vnd.github+json',
                                          'User-Agent': 'egx'})
    try:
        d = json.loads(urllib.request.urlopen(req, timeout=90).read().decode('utf-8'))
    except Exception:
        return None
    c = d.get('content')
    if not c:
        return None      # ملف كبير: contents API مبيرجعش المحتوى — نرجع لـraw
    return json.loads(base64.b64decode(c))


def remote(path):
    h = _head_json(path)
    if h is not None:
        return h
    url = RAW + path + '?cb=%d' % int(datetime.datetime.now().timestamp())
    with urllib.request.urlopen(url, timeout=90) as r:
        return json.loads(r.read().decode('utf-8'))


def local(path):
    fp = os.path.join(HERE, path)
    if not os.path.exists(fp):
        return None
    return json.load(open(fp, encoding='utf-8'))


def rows_of(doc, keys):
    if isinstance(doc, list):
        return doc, 'list'
    for k in keys or []:
        v = doc.get(k)
        if isinstance(v, list):
            return v, k
        # حاوية كائن (زي {symbols:{SYM:...}}) — القيم بتتعامل كصفوف، والقيم نفسها هي الصف
        if isinstance(v, dict):
            rows = []
            for kk, vv in v.items():
                if isinstance(vv, dict):
                    if 'sym' in vv or 'symbol' in vv:
                        rows.append(vv)
                    elif 'frames' in vv:
                        rows.append(dict(vv, symbol=kk))
                    else:
                        # {SYM: {D:{...}, W:{...}}} — الفريمات نفسها قيم
                        rows.append({'symbol': kk, 'frames': vv})
            if rows:
                return rows, k
    return None, None


WARNINGS = []


MULTI_ARRAY_KEYS = ('rows', 'patterns', 'picks', 'items', 'symbols', 'feeds')


def check_multi_arrays(doc):
    """أي أكتر من مفتاح مصفوفة لازم يتطابق بالحرف (main 30/12 17:46)."""
    out = []
    if not isinstance(doc, dict):
        return out
    present = [(k, doc[k]) for k in MULTI_ARRAY_KEYS if isinstance(doc.get(k), list)]
    if len(present) < 2:
        return out
    k0, v0 = present[0]
    for k, v in present[1:]:
        if v != v0:
            out.append({'rule': 'multi_array.mismatch', 'field': '%s/%s' % (k0, k),
                        'detail_ar': 'مفتاحين مصفوفة مختلفين: %s (%d صف) و%s (%d صف) — لازم يتطابقوا أو الزيادة تتشال'
                                     % (k0, len(v0), k, len(v))})
    return out


def check_feed(spec, doc):
    v = []
    path = spec['path']
    if not isinstance(doc, dict) and not isinstance(doc, list):
        return [{'rule': 'shape', 'detail_ar': 'الملف مش كائن JSON'}]
    v.extend(check_multi_arrays(doc))
    top = spec.get('top') or {}
    for k, t in (top.get('required') or {}).items():
        if isinstance(doc, list) or k not in doc:
            v.append({'rule': 'top.missing', 'field': k, 'detail_ar': 'مفتاح علوي مطلوب ناقص: %s' % k})
        elif not ok_type(doc.get(k), t):
            v.append({'rule': 'top.type', 'field': k, 'detail_ar': 'نوع %s غلط (المطلوب %s)' % (k, t)})
    for group in (top.get('any') or []):
        if not any((not isinstance(doc, list)) and doc.get(g) is not None for g in group):
            v.append({'rule': 'top.any', 'field': '/'.join(group), 'detail_ar': 'مفيش أي مفتاح من: %s' % ' | '.join(group)})

    # خريطة (frames/symbols)
    mp = spec.get('map')
    if mp:
        field = mp['field']
        obj = doc.get(field) if isinstance(doc, dict) else None
        if not isinstance(obj, dict):
            v.append({'rule': 'map.missing', 'field': field, 'detail_ar': '%s لازم يكون كائن' % field})
        elif mp.get('key'):
            if not isinstance(obj.get(mp['key']), dict):
                v.append({'rule': 'map.key', 'field': '%s.%s' % (field, mp['key']), 'detail_ar': 'مفتاح %s.%s لازم يكون كائن' % (field, mp['key'])})
        elif mp.get('row_required'):
            k0 = next(iter(obj)) if obj else None
            if k0:
                row = obj[k0] or {}
                for rk, rt in mp['row_required'].items():
                    if rk not in row:
                        v.append({'rule': 'map.row.missing', 'field': '%s.%s.%s' % (field, k0, rk), 'detail_ar': 'صف %s ناقصه %s' % (field, rk)})
                    elif not ok_type(row.get(rk), rt):
                        v.append({'rule': 'map.row.type', 'field': rk, 'detail_ar': 'نوع %s غلط' % rk})

    mn = spec.get('map_nested')
    if mn and mp:
        obj = doc.get(mp['field']) if isinstance(doc, dict) else None
        if isinstance(obj, dict) and obj:
            k0 = next(iter(obj))
            sub = (obj[k0] or {}).get(mn['field']) if isinstance(obj[k0], dict) else None
            if not isinstance(sub, dict):
                v.append({'rule': 'map_nested.missing', 'field': '%s.%s' % (k0, mn['field']), 'detail_ar': 'صف %s ناقصه %s' % (k0, mn['field'])})
            else:
                for k, t in (mn.get('required') or {}).items():
                    if k not in sub:
                        v.append({'rule': 'map_nested.key', 'field': '%s.%s' % (mn['field'], k), 'detail_ar': '%s ناقصه %s' % (mn['field'], k)})
                    elif not ok_type(sub.get(k), t):
                        v.append({'rule': 'map_nested.type', 'field': k, 'detail_ar': 'نوع %s غلط' % k})

    for pair in (spec.get('invariants') or []):
        a, b = pair[0], pair[1]
        if isinstance(doc, dict) and a in doc and b in doc and doc[a] != doc[b]:
            v.append({'rule': 'invariant.mismatch', 'field': '%s/%s' % (a, b),
                      'detail_ar': 'عدّادين لازم يتساووا: %s = %s · %s = %s' % (a, doc[a], b, doc[b])})

    rows, rk = rows_of(doc, (spec.get('rows') or {}).get('key'))
    if rows is None:
        if spec.get('rows'):
            v.append({'rule': 'rows.missing', 'detail_ar': 'مفيش مصفوفة صفوف (المتوقع: %s)' % ' | '.join((spec.get('rows') or {}).get('key') or [])})
        return v
    if not rows:
        if spec.get('empty_ok') is False and not (doc.get('empty_reason_ar') or doc.get('note_ar')):
            v.append({'rule': 'rows.empty', 'detail_ar': 'الفيد فاضي من غير empty_reason_ar/note_ar'})
        return v

    rs = spec.get('rows') or {}
    for k, t in (rs.get('required') or {}).items():
        missing = sum(1 for r in rows if isinstance(r, dict) and k not in r)
        if missing:
            v.append({'rule': 'row.missing', 'field': k, 'rows_n': missing, 'detail_ar': '%d صف ناقصه الحقل المطلوب «%s»' % (missing, k)})
            continue
        bad = sum(1 for r in rows if isinstance(r, dict) and not ok_type(r.get(k), t))
        if bad:
            v.append({'rule': 'row.type', 'field': k, 'rows_n': bad, 'detail_ar': '%d صف نوع «%s» غلط (المطلوب %s)' % (bad, k, t)})
    for cond in (spec.get('row_conditional') or []):
        k = cond.get('if_null')
        need = cond.get('then_present') or []
        if not k:
            continue
        bad = sum(1 for r in rows if isinstance(r, dict) and r.get(k) is None
                  and not any(r.get(n) for n in need))
        if bad:
            v.append({'rule': 'row.conditional', 'field': '%s→%s' % (k, '/'.join(need)), 'rows_n': bad,
                      'detail_ar': '%d صف فيه %s = null من غير سبب (%s)' % (bad, k, ' · '.join(need))})
    # main 2026-12-31 17:10: إعفاء ضيق معلن في العقد نفسه — كل الشروط لازم تتحقق مع بعض،
    # وأي صف مايستوفيهاش يفضل تحت البوابة زي ما هي.
    _exempts = rs.get('exempt') or []
    def _exempt(r, group):
        for ex in _exempts:
            if list(ex.get('for_group') or []) != list(group):
                continue
            when = ex.get('when') or {}
            if all((r.get(k) == v) if not (v is None) else (r.get(k) is None) for k, v in when.items()):
                return True
        return False
    for group in (rs.get('any') or []):
        missing = sum(1 for r in rows if isinstance(r, dict)
                      and not any(r.get(g) is not None for g in group) and not _exempt(r, group))
        if missing:
            v.append({'rule': 'row.any', 'field': '/'.join(group), 'rows_n': missing,
                      'detail_ar': '%d صف مفيهوش أي حقل من: %s' % (missing, ' | '.join(group))})

    # كائن جوه الصف (levels / frames)
    ro = spec.get('row_object')
    if ro:
        field = ro['field']
        n_obj = sum(1 for r in rows if isinstance(r, dict) and isinstance(r.get(field), dict))
        sample = next((r.get(field) for r in rows if isinstance(r, dict) and isinstance(r.get(field), dict)), None)
        if sample is None:
            v.append({'rule': 'row_object.none', 'field': field, 'detail_ar': 'مفيش أي صف فيه %s ككائن' % field})
        else:
            for k, t in (ro.get('required') or {}).items():
                if k not in sample:
                    v.append({'rule': 'row_object.missing', 'field': '%s.%s' % (field, k), 'detail_ar': '%s ناقصه %s' % (field, k)})
                elif not ok_type(sample.get(k), t):
                    v.append({'rule': 'row_object.type', 'field': '%s.%s' % (field, k), 'detail_ar': 'نوع %s.%s غلط' % (field, k)})

    fo = spec.get('frame_object')
    if fo:
        field = fo['field']
        fr = None
        for r in rows:
            if isinstance(r, dict) and isinstance(r.get(field), dict):
                fr = r[field]
                break
        if fr is None:
            v.append({'rule': 'frame_object.none', 'detail_ar': 'مفيش frames كائن في أي صف'})
        else:
            key = next((k for k in fo.get('frame_keys') or [] if isinstance(fr.get(k), dict)), None)
            if not key:
                v.append({'rule': 'frame_object.key', 'detail_ar': 'مفيش فريم من: %s' % ' | '.join(fo.get('frame_keys') or [])})
            else:
                for k, t in (fo.get('required') or {}).items():
                    if k not in fr[key]:
                        v.append({'rule': 'frame_object.missing', 'field': '%s.%s.%s' % (field, key, k), 'detail_ar': 'الفريم %s ناقصه %s' % (key, k)})
                    elif not ok_type(fr[key].get(k), t):
                        v.append({'rule': 'frame_object.type', 'field': k, 'detail_ar': 'نوع %s غلط' % k})

    # فحص خطوط الترند (trendlines.json)
    fc = spec.get('frame')
    if fc:
        lines_n = 0
        for r in rows:
            frames = (r or {}).get('frames') if isinstance(r, dict) else None
            if not isinstance(frames, dict):
                continue
            for fname, fo2 in frames.items():
                if not isinstance(fo2, dict):
                    continue
                for key in fc.get('required_keys') or []:
                    if key not in fo2:
                        v.append({'rule': 'frame.missing_key', 'field': '%s.%s' % (fname, key),
                                  'detail_ar': 'الفريم %s مفيهوش المفتاح «%s» (لازم يكون موجود ولو null)' % (fname, key)})
                # الشكل الجديد (31/12): fo2['trendlines'] مصفوفة خطوط كل واحد فيه anchors[]
                if isinstance(fo2.get('trendlines'), list):
                    for ln in fo2['trendlines']:
                        if not isinstance(ln, dict):
                            continue
                        anchors = ln.get('anchors') or []
                        p1, p2 = ln.get('p1') or {}, ln.get('p2') or {}
                        s1, s2 = ln.get('start') or {}, ln.get('end') or {}
                        ok_anchors = (isinstance(anchors, list) and len(anchors) >= 2 and all(isinstance(a, dict) and a.get('date') and a.get('price') is not None for a in anchors[:2]))
                        ok_p = all(isinstance(o, dict) and o.get('d') and o.get('p') is not None for o in (p1, p2))
                        ok_se = all(isinstance(o, dict) and o.get('date') and o.get('price') is not None for o in (s1, s2))
                        if ok_anchors or ok_p or ok_se:
                            lines_n += 1
                        else:
                            v.append({'rule': 'line.anchors', 'field': 'trendlines.anchors',
                                      'detail_ar': 'خط في trendlines[] من غير anchors صالحة (٢ على الأقل: date + price)'})
                    continue
                for key in ('trend_up', 'trend_down'):
                    ln = fo2.get(key)
                    if not isinstance(ln, dict):
                        continue
                    lines_n += 1
                    for lf in fc.get('line_required') or []:
                        if lf not in ln:
                            v.append({'rule': 'line.missing', 'field': '%s.%s' % (key, lf), 'detail_ar': 'الخط %s ناقصه «%s»' % (key, lf)})
                        else:
                            t = (fc.get('line_types') or {}).get(lf)
                            if t and not ok_type(ln.get(lf), t):
                                v.append({'rule': 'line.type', 'field': lf, 'detail_ar': 'نوع %s في الخط غلط' % lf})
                    for nested, sub in (fc.get('line_nested') or {}).items():
                        o = ln.get(nested)
                        if not isinstance(o, dict):
                            v.append({'rule': 'line.nested', 'field': '%s.%s' % (key, nested), 'detail_ar': '%s لازم يكون كائن {d,p}' % nested})
                        else:
                            for sk in sub:
                                if sk not in o:
                                    v.append({'rule': 'line.nested_key', 'field': '%s.%s.%s' % (key, nested, sk), 'detail_ar': '%s ناقصه %s' % (nested, sk)})
        if lines_n == 0:
            v.append({'rule': 'line.none', 'detail_ar': 'مفيش خط واحد في الملف كله (لا trend_up/trend_down ولا trendlines[])'})
    for grp in (spec.get('soft') or []):
        if rows:
            missing = sum(1 for r in rows if isinstance(r, dict) and not any(r.get(k) is not None for k in grp.get('keys') or []))
            if missing:
                WARNINGS.append({'path': spec['path'], 'field': grp.get('field'), 'rows_n': missing, 'detail_ar': grp.get('detail_ar')})
    return v


def main(argv):
    only = None
    mode = 'remote'
    if '--local' in argv:
        mode = 'local'
        argv = [a for a in argv if a != '--local']
    if '--only' in argv:
        i = argv.index('--only')
        only = set(x.strip() for x in argv[i + 1].split(','))
        argv = argv[:i] + argv[i + 2:]
    gate_files = []
    gate_map = {}
    if '--gate' in argv:
        i = argv.index('--gate')
        for src, dst in json.load(open(argv[i + 1])):
            gate_map[str(dst)] = str(src)
            gate_files.append(str(dst))
        argv = argv[:i] + argv[i + 2:]
    contract = json.load(open(CONTRACT, encoding='utf-8'))
    feeds = contract['feeds']
    if only:
        feeds = [f for f in feeds if f['path'] in only]

    out, violations_n, checked = [], 0, 0
    for spec in feeds:
        p = spec['path']
        if gate_files:
            if p not in gate_map:
                continue      # الملف مش من الفيدات اللي في العقد
            try:
                doc = json.load(open(gate_map[p], encoding='utf-8'))
            except Exception as e:
                out.append({'path': p, 'state': 'violation', 'violations_n': 1,
                            'violations': [{'rule': 'read', 'detail_ar': 'الملف المحلي مش مقروء: %s' % str(e)[:60]}]})
                violations_n += 1
                continue
        elif mode == 'local':
            doc = local(p)
        else:
            try:
                doc = remote(p)
            except Exception as e:
                out.append({'path': p, 'state': 'unreachable', 'violations_n': 1,
                            'violations': [{'rule': 'fetch', 'detail_ar': 'الملف مش قابل للقراءة: %s' % str(e)[:80]}]})
                violations_n += 1
                continue
        if doc is None:
            out.append({'path': p, 'state': 'missing', 'violations_n': 1,
                        'violations': [{'rule': 'file', 'detail_ar': 'الملف مش موجود'}]})
            violations_n += 1
            continue
        checked += 1
        vs = check_feed(spec, doc)
        violations_n += len(vs)
        warn_n = sum(1 for w in WARNINGS if w['path'] == p)
        out.append({'path': p, 'state': 'ok' if not vs else 'violation', 'violations_n': len(vs), 'violations': vs,
                    'warnings_n': warn_n, 'warnings': [w for w in WARNINGS if w['path'] == p]})

    report = {
        'v': 1, 'kind': 'contract-report', 'app_version': contract.get('app_version'),
        'generated_at': datetime.datetime.now(CAI).isoformat(timespec='seconds'),
        'generator': 'check_contract.py',
        'contract': 'feed_contract.json (%s)' % contract.get('generated_at'),
        'mode': 'publish-gate' if gate_files else mode,
        'feeds_n': len(out), 'checked_n': checked, 'violations_n': violations_n,
        'ok_n': sum(1 for f in out if f['state'] == 'ok'),
        'warnings_n': len(WARNINGS), 'warnings': WARNINGS,
        'verdict': 'PASS' if violations_n == 0 else 'FAIL',
        'rule_ar': 'مخالفة واحدة = النشر مرفوض. الحقول المطلوبة من كود التطبيق 1.0.296 مش من التخمين.',
        'feeds': out,
    }
    open(REPORT, 'w', encoding='utf-8').write(json.dumps(report, ensure_ascii=False, indent=1))
    print('CONTRACT %s · feeds %d · checked %d · ok %d · violations %d · warnings %d'
          % (report['verdict'], len(out), checked, report['ok_n'], violations_n, len(WARNINGS)))
    for w in WARNINGS:
        print('  ! %-30s %s: %s' % (w['path'], w.get('field'), w.get('detail_ar')))
    for f in out:
        if f['state'] != 'ok':
            print('  ✗ %-32s %d مخالفة' % (f['path'], f['violations_n']))
            for x in f['violations'][:4]:
                print('      -', x.get('detail_ar'))
    return 0 if violations_n == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
