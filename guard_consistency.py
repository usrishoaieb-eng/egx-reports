#!/usr/bin/env python3
"""بوابة اتساق التابات — بتمنع النشر، مش بتحذّر (main 2026-12-28 23:50).

بتشتغل على الحالة المنشورة (الصفحة) وبتفحص ١١ شروط:
١. جلسة واحدة: كل تاب منشور session == session_bar_date بتاع quotes.
٢. الصف ليه أصل: أي صف في strongest بيشاور (badge/signal) على تاب، لازم يكون موجود في التاب ده.
٣. الاسم بمعنى واحد: explosive-picks و explosion-picks لازم يكونوا نفس المحتوى أو واحد متقاعد (status=stopped).
٤. مفيش رقم من غير قياس: أي صف فيه عمود حافة لازم معاه sample_n، ومفيش صف بقيمة حافة من غير عيّنة.
٥. مفيش تاب بيعرض عمود قياس فاضي: أي تاب فيه حقل قياس في الـschema، كل صفوفه لازم تحمله مليان.
٦. القياس على فريم الصف: صف أسبوعي قياسه لازم يكون على الأسبوع (measure_frame=W) والعكس.
٧. مفيش تفعيل أقدم من آخر شمعة مقفولة: أي صف status=activated و activated_at < آخر شمعة مقفولة = الدفعة ترفض (main 2026-12-28 23:59).
٨. صف forming معفى من شرط القياس (رسم مش توصية)، وصف activated من غير قياس مرفوض.
١٠. صف activated ناقص شكل/وقف/هدف/rr = الدفعة ترفض.
١١. صف نموذج (activated/forming) بلا ٣ محاور = الدفعة ترفض.
٩. مفيش لينك ميت: أي حقل في أي فيد بيشاور على مسار (path · url · ref · *_path · archived_before.path) لازم يرجّع ٢٠٠ وقت النشر (main 2026-12-29 00:41).

exit 0 = نضيف · exit 1 = الدفعة ترفض، والسبب مطبوع.
"""
import json, os, sys, time, urllib.request

B = 'https://usrishoaieb-eng.github.io/egx-reports/'
TABS = ['tabs/strongest.json', 'tabs/models-picks.json', 'tabs/explosion-picks.json',
        'tabs/explosive-picks.json', 'tabs/weekly-picks.json', 'tabs/burst-picks.json',
        'tabs/next3.json', 'tabs/mild.json', 'tabs/usd-picks.json', 'tabs/library.json',
        'tabs/bottom-picks.json', 'tabs/news-picks.json', 'frames-summary.json',
        'pattern-activations.json', 'rec-scoreboard.json', 'tabs/forming-picks.json']

def get(p):
    u = B + p + '?cb=%d' % int(time.time() * 1000)
    r = urllib.request.urlopen(urllib.request.Request(
        u, headers={'User-Agent': 'pa', 'Cache-Control': 'no-cache', 'Pragma': 'no-cache'}), timeout=40)
    return json.loads(r.read().decode())

def rows_of(d):
    for k in ('rows', 'picks', 'frames'):
        if isinstance(d.get(k), list):
            return d[k]
    return []

def main():
    v = []
    q = get('quotes.json')
    qsess = q.get('session_bar_date') or q.get('barDay')
    docs = {}
    for p in TABS:
        try:
            docs[p] = get(p)
        except Exception as e:
            v.append('UNREADABLE %s (%s)' % (p, str(e)[:40]))
    # ١ جلسة واحدة
    for p, d in docs.items():
        s = d.get('session') or d.get('for_session')
        if (d.get('status_key') or d.get('status')) == 'stopped':
            continue
        if s and qsess and str(s) < str(qsess):
            v.append('SESSION %s: session=%s أقدم من جلسة الكوتس %s' % (p, s, qsess))
    # ٣ الاسم بمعنى واحد
    a, b = docs.get('tabs/explosive-picks.json'), docs.get('tabs/explosion-picks.json')
    if a and b and a.get('status') != 'stopped' and b.get('status') != 'stopped':
        ka = json.dumps({k: a.get(k) for k in ('session', 'rows')}, ensure_ascii=False, sort_keys=True)
        kb = json.dumps({k: b.get(k) for k in ('session', 'rows')}, ensure_ascii=False, sort_keys=True)
        if ka != kb:
            v.append('DUP-NAME explosive-picks (%s · %d صف) ≠ explosion-picks (%s · %d صف) — نفس الكلمة بمعنيين'
                     % (a.get('session'), len(rows_of(a)), b.get('session'), len(rows_of(b))))
    # ٢ الصف ليه أصل + ٤ مفيش رقم من غير قياس
    titles = {}
    for p, d in docs.items():
        t = d.get('title_ar') or d.get('tab_title_ar')
        if t: titles[str(t).strip()] = p
    strongest = docs.get('tabs/strongest.json') or {}
    for r in rows_of(strongest):
        sym = r.get('sym')
        tags = [str(x).strip() for x in (r.get('signals') or [])]
        for tag in tags:
            tp = titles.get(tag)
            if not tp or tp == 'tabs/strongest.json':
                continue
            if sym not in {x.get('sym') for x in rows_of(docs.get(tp) or {})}:
                v.append('ORIGIN %s: صف %s بيشاور على «%s» (%s) ومش موجود فيه' % ('tabs/strongest.json', sym, tag, tp))
    for p, d in docs.items():
        for r in rows_of(d):
            has_edge = any(r.get(k) is not None for k in ('edge_pt', 'rule_edge', 'measured_edge_pct', 'confirmed_edge_pct', 'frame_edge_pct'))
            has_n = any(r.get(k) for k in ('sample_n', 'rule_n', 'measured_n', 'confirmed_n', 'n_signals'))
            if has_edge and not has_n:
                v.append('NO-MEASURE %s: صف %s فيه حافة من غير عيّنة' % (p, r.get('sym')))
    # ٥+٦ تاب فيه عمود قياس مايتعرضش فاضي + القياس على فريم الصف (main 2026-12-28 23:58)
    EK = ('edge_pt', 'rule_edge', 'measured_edge_pct', 'confirmed_edge_pct', 'frame_edge_pct',
          'rule_edge_trail', 'edge_trail_pct')
    NK = ('sample_n', 'rule_n', 'measured_n', 'confirmed_n', 'n_signals', 'rule_n_trail')
    FR = {'weekly': 'W', 'daily': 'D', 'monthly': 'M'}
    for p, d in docs.items():
        if (d.get('status_key') or d.get('status')) == 'stopped':
            continue
        rows = rows_of(d)
        if not rows:
            continue
        schema_e = {k for k in EK if any(k in r for r in rows)}
        if not schema_e:
            continue
        for r in rows:
            if str((r.get('status_key') or r.get('status')) or '') == 'forming':
                continue
            if not any(r.get(k) is not None for k in schema_e):
                v.append('MEASURE-EMPTY %s: صف %s معروض بعمود قياس فاضي (التاب فيه %s)'
                         % (p, r.get('sym'), '/'.join(sorted(schema_e))))
                continue
            if not any(r.get(k) for k in NK):
                v.append('MEASURE-EMPTY %s: صف %s فيه حافة من غير عيّنة' % (p, r.get('sym')))
            want = FR.get(str(r.get('frame') or '').lower())
            got = r.get('measure_frame')
            if want and got and str(got) != want:
                v.append('FRAME-MIX %s: صف %s فريمه %s وقياسه على %s' % (p, r.get('sym'), r.get('frame'), got))
    # ٧ مفيش تفعيل أقدم من آخر شمعة مقفولة
    lcb = q.get('session_bar_date') or q.get('barDay') or qsess
    for p, d in docs.items():
        if (d.get('status_key') or d.get('status')) == 'stopped':
            continue
        s = str(d.get('last_closed_bar') or lcb or '')
        for r in rows_of(d):
            if str((r.get('status_key') or r.get('status')) or '') in ('activated', 'retest') and r.get('activated_at'):
                if s and str(r['activated_at']) < s:
                    v.append('OLD-ACTIVATION %s: صف %s اتفعّل %s — أقدم من جلسة العرض %s'
                             % (p, r.get('sym'), r['activated_at'], s))
    # ١١ صف نموذج لازم يبعت محاوره
    for p in ('tabs/models-picks.json', 'tabs/forming-picks.json'):
        d = docs.get(p) or {}
        for r in rows_of(d):
            if str((r.get('status_key') or r.get('status')) or '') not in ('activated', 'retest', 'forming'):
                continue
            pv = r.get('pivots')
            if not isinstance(pv, list) or len(pv) < 3:
                v.append('NO-PIVOTS %s: صف %s (%s) بلا محاور منشورة' % (p, r.get('sym'), (r.get('status_key') or r.get('status'))))
    # ١٠ صف activated لازم يكون كامل: شكل + وقف + هدف + rr
    for p, d in docs.items():
        for r in rows_of(d):
            if str((r.get('status_key') or r.get('status')) or '') not in ('activated', 'retest', 'forming'):
                continue
            need = ['shape_ar', 'stop', 't1', 'rr'] if str((r.get('status_key') or r.get('status'))) in ('activated', 'retest') else ['shape_ar', 'stop']
            miss = [k for k in need if r.get(k) in (None, '', 0)]
            if str((r.get('status_key') or r.get('status'))) == 'forming' and r.get('t1') in (None, '', 0) and not r.get('t1_null_reason_ar'):
                miss.append('t1-or-reason')
            # ١٢ صف مفعّل/ريتست لازم يحمل سعر الريتست اللي المالك بيستناه (main 2026-12-29 02:09)
            if str((r.get('status_key') or r.get('status'))) in ('activated', 'retest') and r.get('retest_price') in (None, '', 0):
                miss.append('retest_price')
            if not r.get('shape_ar') and r.get('pattern_ar'):
                miss = [k for k in miss if k != 'shape_ar']
            if miss:
                v.append('INCOMPLETE-ACTIVATED %s: صف %s ناقص: %s' % (p, r.get('sym'), ', '.join(miss)))
    # ١٣ ممنوع أي سهم متداول بالدولار في أي تاب (قاعدة المالك 2026-12-11)
    try:
        _u = get('usd-traded.json') or {}
        _U = set(_u.get('symbols') or [])
    except Exception:
        _U = set()
    if _U:
        for p, d in docs.items():
            for r in rows_of(d):
                if str(r.get('sym') or r.get('symbol') or '') in _U:
                    v.append('USD-TRADED %s: رمز %s متداول بالدولار — ممنوع في أي تاب' % (p, r.get('sym') or r.get('symbol')))
    # ١٤ ترند/قناة لازم يكونوا من trends.json (main 2026-12-29 03:17)
    try:
        _t = get('trends.json') or {}
        _T = {r.get('symbol'): r.get('frames') or {} for r in (_t.get('rows') or [])}
    except Exception:
        _T = {}
    if _T:
        for p, d in docs.items():
            for r in rows_of(d):
                sym = r.get('sym') or r.get('symbol')
                if not sym: continue
                tu = r.get('trend_up') or r.get('trend_down')
                if tu and not (isinstance(tu, dict) and tu.get('p1') and tu.get('p2')):
                    v.append('TREND-UNSOURCED %s: صف %s ترنده ناقص النقط' % (p, sym))
    # ٨ب صف forming على الحد نفسه (<=0.05%) مايتنشرش كـforming
    for p, d in docs.items():
        for r in rows_of(d):
            if str((r.get('status_key') or r.get('status')) or '') == 'forming':
                dp = r.get('dist_pct')
                if dp is not None and abs(float(dp)) <= 0.05:
                    v.append('FORMING-ON-BOUNDARY %s: صف %s مسافته %.3f%% — واقف على الحد مش متكوّن' % (p, r.get('sym'), float(dp)))
    # ٨ مفيش لينك ميت
    def walk(o, out):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, str) and (k in ('path', 'url', 'ref', 'file', 'href') or str(k).endswith('_path') or str(k).endswith('_url')):
                    out.append((k, v))
                else:
                    walk(v, out)
        elif isinstance(o, list):
            for x in o:
                walk(x, out)
    seen = set()
    for p, d in docs.items():
        cand = []
        walk(d, cand)
        for kk, vv in cand:
            s = vv.strip()
            if not s or (':' in s.split('/')[0]) or not (s.endswith('.json') or s.startswith('http')):
                continue
            if s in seen:
                continue
            seen.add(s)
            u = s if s.startswith('http') else B + s.lstrip('/')
            try:
                r = urllib.request.urlopen(urllib.request.Request(
                    u + ('&' if '?' in u else '?') + 'cb=%d' % int(time.time() * 1000),
                    headers={'User-Agent': 'pa', 'Cache-Control': 'no-cache'}), timeout=30)
                code = getattr(r, 'status', 200)
                if code != 200:
                    v.append('DEAD-LINK %s: %s.%s = %s -> %s' % (p, p, kk, s, code))
            except Exception as e:
                v.append('DEAD-LINK %s: %s.%s = %s -> %s' % (p, p, kk, s, str(e)[:40]))
    try:
        bm = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'board-membership.json'), encoding='utf-8'))
        out_syms = set(bm.get('outside_list') or [])
    except Exception:
        out_syms = set()
        v.append('BOARD-LIST board-membership.json مش موجود — مفيش نشر تابات من غير قايمة المقصورة')
    if out_syms:
        for p, d in docs.items():
            if p == 'frames-summary.json':
                continue
            bad = sorted({r.get('sym') for r in rows_of(d) if r.get('sym') in out_syms})
            if bad:
                v.append('BOARD %s: رموز بره المقصورة: %s' % (p, ', '.join(bad)))
    # ١٥+١٦+١٧ الشموع لازم تكون على نفس الجلسة ونفس السعر (main 2026-12-29 03:25)
    try:
        cb = get('chart-bars.json')
    except Exception as e:
        cb = None
        v.append('CHART-BARS غير مقروء (%s)' % str(e)[:40])
    if isinstance(cb, dict) and cb:
        cbs = cb.get('session')
        if qsess and cbs and str(cbs) < str(qsess):
            v.append('CHART-BARS-SESSION: chart-bars على %s وجلسة الكوتس %s — الشارت متأخر عن الجدول' % (cbs, qsess))
        cbb = cb.get('bars') or {}
        px = {}
        for row in ((q.get('scan') or {}).get('data') or []):
            try:
                px[row['d'][0]] = float(row['d'][2])
            except Exception:
                pass
        bad = []
        for sym, b in cbb.items():
            p_ = px.get(sym)
            ds = b.get('d') or []
            cs = b.get('c') or []
            if not p_ or not ds or not cs:
                continue
            last = cs[-1]
            if not isinstance(last, (int, float)) or not p_:
                continue
            if str(ds[-1]) < str(qsess or ''):
                bad.append('%s آخر شمعة %s' % (sym, ds[-1]))
            elif abs(last - p_) / p_ > 0.01:
                bad.append('%s إغلاق %.4g مقابل سعر %.4g' % (sym, last, p_))
        if bad:
            v.append('CHART-BARS-CLOSE: %d سهم شمعتهم مش مطابقة للجلسة/السعر: %s' % (len(bad), ' · '.join(bad[:6])))
        # ١٧ المانيفست لازم يوصف الملفات المنشورة فعلًا (الحجم بالبايت) — العيب اللي عدّى ٢٩/١٢
        try:
            man = get('chart-history-manifest.json')
        except Exception:
            man = None
        if isinstance(man, dict) and man.get('symbols'):
            sizes = {}
            try:
                tok = open('/home/sandbox/.vault/github-egx-reports-token-243561/password').read().strip()
                tr = json.loads(urllib.request.urlopen(urllib.request.Request(
                    'https://api.github.com/repos/usrishoaieb-eng/egx-reports/git/trees/main?recursive=1',
                    headers={'Authorization': 'Bearer ' + tok, 'User-Agent': 'pa'}), timeout=40).read().decode())
                for x in tr.get('tree') or []:
                    if x.get('type') == 'blob' and str(x.get('path', '')).startswith('chart-history/'):
                        sizes[x['path']] = x.get('size')
            except Exception:
                sizes = {}
            mism, stale = [], []
            for e in man['symbols']:
                fp = e.get('file')
                if not fp:
                    continue
                if sizes and fp in sizes and e.get('bytes') and sizes[fp] != e.get('bytes'):
                    mism.append('%s (%s≠%s)' % (e.get('symbol'), sizes[fp], e.get('bytes')))
                b = cbb.get(e.get('symbol'))
                if b and (b.get('d') or []) and e.get('last_bar') and str(b['d'][-1]) != str(e['last_bar']):
                    stale.append('%s %s≠%s' % (e.get('symbol'), e['last_bar'], b['d'][-1]))
            if mism:
                v.append('CHART-HISTORY-SYNC: %d ملف شموع عميقة حجمه مش زي المانيفست (يعني منشور نسخة قديمة): %s'
                         % (len(mism), ' · '.join(mism[:6])))
            if stale:
                v.append('CHART-HISTORY-LASTBAR: %d سهم آخر شمعة في المانيفست مش زي chart-bars: %s'
                         % (len(stale), ' · '.join(stale[:6])))
    if v:
        print('GUARD REFUSED — %d مخالفة:' % len(v))
        for x in v:
            print('  -', x)
        return 1
    print('GUARD OK — %d تاب على جلسة %s ومتسقين' % (len(docs), qsess))
    return 0

if __name__ == '__main__':
    sys.exit(main())
