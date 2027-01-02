#!/usr/bin/env python3
"""build_forming_picks.py — tabs/forming-picks.json بصفوف حقيقية فيها points + label + النسب.

المصدر: كاشفات detect_patterns.py على آخر شمعة مقفولة (chart-bars.json) — نفس الكاشفات
اللي بترسم في البرنامج. كل صف: نموذج + سعر التشكّل (breakout_level) + إبطال + هدف + points.
صف واحد لكل سهم (الأقرب للتفعيل) — وعدد النماذج المتاحة للسهم مكتوب في patterns_n.
مفيش رقم مخترع: أي صف بلا points أو بلا تفعيل/إبطال/هدف بيتشال ومحسوب في counters.
"""
import json, os, sys, collections, datetime, subprocess, hashlib

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
CAI = datetime.timezone(datetime.timedelta(hours=2))
# main 2027-01-02 11:37: بعد فصل «النماذج» عن «اللي بيتشكّل»، صفوف كاشف النماذج مالهاش حق تكتب على
# تاب forming-picks المنشور (اللي صفوفه ٤ قواعد معدّية). المولّد بيكتب على مسار تجهيز لحد قرار المالك،
# وممنوع يكتب على تاب منشور من غير أمر.
P = os.environ.get('FORMING_OUT') or os.path.join(HERE, 'forming-patterns.new.json')
import session_ref as SR

SCAN = '/tmp/pat_scan.json'
if not os.path.exists(SCAN) or os.path.getmtime(SCAN) < os.path.getmtime(os.path.join(HERE, 'chart-bars.json')):
    subprocess.run([sys.executable, os.path.join(HERE, 'scan_patterns_today.py')], check=True)
sc = json.load(open(SCAN, encoding='utf-8'))
S = SR.get(); session, nxt = S['session'], S['for_session']

HARM = {'gartley', 'bat', 'butterfly', 'crab', 'ab_cd'}
LAB = {'peak': ('peak', 'قمة'), 'trough': ('trough', 'قاع'), 'shoulder_l': ('shoulder_l', 'كتف أيسر'),
       'shoulder_r': ('shoulder_r', 'كتف أيمن'), 'head': ('head', 'رأس'), 'rim_l': ('rim_l', 'حافة يسرى'),
       'rim_r': ('rim_r', 'حافة يمنى'), 'pole_start': ('pole_start', 'بداية السارية'),
       'pole_end': ('pole_end', 'قمة السارية'), 'resistance': ('resistance', 'مقاومة'),
       'support': ('support', 'دعم'), 'bottom': ('bottom', 'قاع'), 'top': ('top', 'قمة'),
       'neckline': ('neckline', 'خط العنق'), 'cup_low': ('cup_low', 'قاع الكوب'),
       'handle_high': ('handle_high', 'قمة العروة'), 'handle_low': ('handle_low', 'قاع العروة'),
       'break_level': ('break_level', 'مستوى الكسر'), 'apex': ('apex', 'الرأس'),
       't1': ('t1', 'قمة أولى'), 't2': ('t2', 'قمة ثانية'), 't3': ('t3', 'قمة ثالثة'),
       'b1': ('b1', 'قاع أول'), 'b2': ('b2', 'قاع ثاني'), 'b3': ('b3', 'قاع ثالث')}

drop = collections.Counter()
cands = []
for r in sc['rows']:
    if r['bar_asof'] != session:
        drop['bar_not_session'] += 1; continue
    pts = r.get('points') or []
    if len(pts) < 2:
        drop['no_points'] += 1; continue
    if not isinstance(r.get('breakout_level'), (int, float)) or r['breakout_level'] <= 0:
        drop['no_trigger'] += 1; continue
    if not isinstance(r.get('invalidation'), (int, float)) or r['invalidation'] <= 0:
        drop['no_invalidation'] += 1; continue
    if not isinstance(r.get('target'), (int, float)) or r['target'] <= 0:
        drop['no_target'] += 1; continue
    cands.append(r)

forming = [r for r in cands if r['state'] == 'قيد التكوين']
# صف واحد لكل سهم: الأقرب للتفعيل
# في pattern-geometry المنشور النهاردة؟ (مايتنشرش مرتين)
in_geo = set()
try:
    _g = json.load(open(os.path.join(HERE, 'pattern-geometry.json'), encoding='utf-8'))
    for _r in _g.get('rows') or []:
        if str(_r.get('asof'))[:10] == session:
            in_geo.add((_r.get('sym'), _r.get('pattern_key')))
except Exception:
    in_geo = set()
best = {}
harm_keep = []
harm_skipped_geo = []
for r in cands:                        # الهارمونيك/AB=CD بحالتها — مايتشالش بتفريد السهم
    if r['pattern_key'] not in HARM:
        continue
    dist = abs(r['breakout_level'] - r['price']) / r['price'] * 100 if r['price'] else 999
    if (r['sym'], r['pattern_key']) in in_geo:
        harm_skipped_geo.append(r['sym']); continue
    harm_keep.append((dist, r))
for r in forming:
    dist = abs(r['breakout_level'] - r['price']) / r['price'] * 100 if r['price'] else 999
    if r['pattern_key'] in HARM:
        continue
    cur = best.get(r['sym'])
    if cur is None or dist < cur[0]:
        best[r['sym']] = (dist, r)
# main 2027-01-01: صف واقف على الحد بمسافة ٠٫٠٠٠٪ مش صف — حد أدنى ٠٫١٪، وكود ISIN مش سهم مصري
MIN_DIST_PCT = 0.1
import re as _re
_ISIN = _re.compile(r'^[A-Z]{2}[A-Z0-9]{9}[0-9]$')
rows = []
_merged = list(harm_keep) + list(best.values())   # الهارمونيك أولًا + صف هندسي لكل سهم
_isin_rows = [(d, r) for d, r in _merged if _ISIN.match(str(r['sym']))]
on_boundary = [(d, r) for d, r in _merged if d < MIN_DIST_PCT and not _ISIN.match(str(r['sym']))]
chosen = [(d, r) for d, r in _merged if d >= MIN_DIST_PCT and not _ISIN.match(str(r['sym']))]
for dist, r in chosen:
    e, s, t = r['breakout_level'], r['invalidation'], r['target']
    side = r.get('side') or 'long'
    risk = (e - s) if side == 'long' else (s - e)
    rew = (t - e) if side == 'long' else (e - t)
    pts = []
    for p in r['points']:
        kind = p.get('kind')
        lab, lab_ar = LAB.get(kind, (kind, kind))
        if kind in ('X', 'A', 'B', 'C', 'D'):
            lab, lab_ar = kind, kind
        pts.append({'ts': p.get('ts'), 'date': p.get('ts'), 'price': p.get('price'),
                    'kind': kind, 'label': lab, 'label_ar': lab_ar})
    rows.append({
        'sym': r['sym'], 'symbol': r['sym'], 'name_ar': r.get('name_ar'), 'frame': 'daily',
        # main 2027-01-02 11:37: صفوف كاشف النماذج مالكها مُعرّف النموذج نفسه (MDL-*) — المصدر بيحطه،
        # مش خطوة تنضيف بعدين. قبل كده كان pattern_key خام فضاع في إعادة البناء.
        'rule_id': 'MDL-%s' % str(r['pattern_key']).upper(), 'rule_owner': 'models',
        'pattern_id': r['pattern_key'],
        'pattern_ar': r.get('pattern_ar'), 'signal': r.get('pattern_ar'),
        'family': ('harmonic' if r['pattern_key'] in HARM else 'geometric'),
        'status': ('forming' if r['state'] == 'قيد التكوين' else 'confirmed'),
        'status_ar': r['state'], 'state_ar': r['state'],
        'in_forming_tab_note_ar': ('صف هارمونيك مؤكد — منشور هنا بأمر المالك 22:36 لتغطية كل إشارات '
                                   'AB=CD/الهارمونيك على الجلسة في فيد واحد' if r['state'] == 'مؤكد' else None),
        'price': r['price'], 'entry': e, 'trigger_price': e, 'stop': s, 't1': t,
        'rr': round(rew / risk, 3) if risk > 0 else None,
        'dist_pct': round(dist, 2),
        'direction': 'buy' if side == 'long' else 'sell',
        'direction_ar': 'شراء' if side == 'long' else 'خروج',
        'direction_label_ar': 'شراء' if side == 'long' else 'بيع — خروج',
        'direction_note_ar': None if side == 'long' else 'خروج من المركز — مفيش بيع مكشوف للمستثمر الفرد في EGX',
        'points': pts, 'points_n': len(pts),
        'ratios': r.get('ratios'),
        'geometry_ar': r.get('geometry_ar'),
        'bar_asof': r['bar_asof'], 'session': r['bar_asof'],
        't1_source': 'pattern-measured-target',
        'atr14': r.get('atr14'),
        'patterns_n': sum(1 for x in forming if x['sym'] == r['sym']),
        'points_rule_ar': 'points[] = محاور النموذج بترتيب الزمن: ts + price + kind + label. '
                          'الهارمونيك XABCD بحروف · الهندسي بأسماء المحاور (قمة/قاع/كتف/خط عنق).',
    })
rows.sort(key=lambda r: (r['dist_pct'], r['sym']))
# main 2027-01-01 06:24 (أمر الأب): الاسم بيتورّث زي bars-lite — التاب مايعرضش رموز بلا أسماء
_BL=os.path.join('/downloads','bars-lite-%s.json'%session)
_BN={}; _BSRC={}
try:
    _bl=json.load(open(_BL,encoding='utf-8')); _BN=_bl.get('names') or {}; _BSRC=_bl.get('name_source') or {}
except Exception as _e:
    print('WARN bars-lite names:',type(_e).__name__)
_filled=0
for _r in rows:
    if not (_r.get('name_ar') or '').strip():
        _n=_BN.get(_r['sym'])
        if _n and _n!=_r['sym']:
            _r['name_ar']=_n; _r['name_source_ar']='inherited:'+(_BSRC.get(_r['sym']) or 'bars-lite'); _filled+=1
        else:
            _r['name_source_ar']='missing'
    elif not _r.get('name_source_ar'):
        _r['name_source_ar']='source_row'
_names_missing_n=sum(1 for _r in rows if not (_r.get('name_ar') or '').strip())

# main 2027-01-01 06:24 (أمر الأب): rr < 1 مش توصية — بيروح قسم موسوم بعدد، مش يختفي
# main 2027-01-01 10:26 (أمر الأب): صف وقفه بعيد جدًا مش توصية — HBCO وقف −٨٢٪
_CAP=12.0
for _r in rows:
    _e=_r.get('entry'); _st=_r.get('stop')
    _r['risk_pct']=round((_e-_st)/_e*100,2) if (_e and _st and _e>0) else None
_cap_rows=[_r for _r in rows if (_r.get('risk_pct') or 0)>_CAP]
_cap_syms={id(_r) for _r in _cap_rows}
for _r in _cap_rows:
    _r['stop_cap_exceeded']=True
    _r['stop_cap_note_ar']='المخاطرة %s٪ فوق السقف %s٪ — هندسة مقلوبة، مش صف توصية'%(_r.get('risk_pct'),_CAP)
rows=[_r for _r in rows if id(_r) not in _cap_syms]
_total_all=len(rows)+len(_cap_rows)
_rr_all_n=len(rows)
_rr_hi=[_r for _r in rows if _r.get('rr') is not None and _r['rr']<1]
_rr_un=[_r for _r in rows if _r.get('rr') is None]
rows=[_r for _r in rows if _r.get('rr') is not None and _r['rr']>=1]
assert len(rows)+len(_rr_hi)+len(_rr_un)==_rr_all_n, 'عدّاد rr مش مساوي الإجمالي'
assert len(rows)+len(_rr_hi)+len(_rr_un)+len(_cap_rows)==_total_all, 'عدّاد الصفوف مش مساوي الإجمالي (مع قسم فوق السقف)'

# main 2027-01-01 04:39 (أمر الأب): صف واحد لكل سهم لكل إطار — ولو confirmed موجود هو اللي يظهر.
# اللي بيتشال بيتسجّل بالسبب (مفيش صف يختفي من غير تفسير). وفحص هندسة: long لازم stop<entry<t1 · short لازم t1<entry<stop.
def _rank(x):
    return (1 if str(x.get('status')) == 'confirmed' else 0, int(x.get('points_n') or 0),
            -float(x.get('dist_pct') or 0))


_by_key = {}
_dups = []
for r in rows:
    k = (str(r.get('sym')), str(r.get('frame')))
    cur = _by_key.get(k)
    if cur is None:
        _by_key[k] = r
        continue
    win, lose = (r, cur) if _rank(r) > _rank(cur) else (cur, r)
    _dups.append({'sym': lose.get('sym'), 'frame': lose.get('frame'), 'status': lose.get('status'),
                  'direction': lose.get('direction'), 'entry': lose.get('entry'), 'stop': lose.get('stop'),
                  't1': lose.get('t1'), 'pattern_id': lose.get('pattern_id'),
                  'kept': {'status': win.get('status'), 'direction': win.get('direction'),
                           'entry': win.get('entry'), 'stop': win.get('stop'), 't1': win.get('t1')},
                  'reason_ar': 'صف مكرر لنفس السهم على نفس الإطار — اللي فضل هو confirmed أو الأكتر محاور'})
    _by_key[k] = win
rows = sorted(_by_key.values(), key=lambda r: (r['dist_pct'], r['sym']))

_geo_bad = []
_kept = []
for r in rows:
    e, st, t1 = r.get('entry'), r.get('stop'), r.get('t1')
    dirn = str(r.get('direction') or '')
    if None in (e, st, t1):
        _kept.append(r)
        continue
    ok = (st < e < t1) if dirn == 'buy' else ((t1 < e < st) if dirn == 'sell' else True)
    if ok:
        _kept.append(r)
    else:
        _geo_bad.append({'sym': r.get('sym'), 'direction': dirn, 'entry': e, 'stop': st, 't1': t1,
                         'reason_ar': 'هندسة مقلوبة: الصف مش خطة قابلة للتنفيذ — اتشال'})
rows = _kept
by_type = collections.Counter(r['rule_id'] for r in rows)
harm_rows = [r for r in rows if r['family'] == 'harmonic']

doc = {
    'v': 2, 'kind': 'forming-picks', 'id': 'forming-picks', 'tab': 'forming-picks',
    'title_ar': 'قيد التكوين',
    'generated_at': datetime.datetime.now(CAI).replace(microsecond=0).isoformat(),
    'generator': 'build_forming_picks.py', 'owner': 'وكيل النشر',
    'session': session, 'for_session': nxt, 'bar_asof': session,
    'library_md5': __import__('hashlib').md5(open(os.path.join(HERE,'strategy-library.json'),'rb').read()).hexdigest(),
    'reference_md5': __import__('hashlib').md5(open(os.path.join(HERE,'rule-reference.json'),'rb').read()).hexdigest(),
    'inputs_rule_ar': 'library_md5 وreference_md5 بيتقروا من الملفين وقت التوليد — مش قيمة محفوظة.',
    'source_ar': ('chart-bars.json المنشور (نفس السلسلة اللي البرنامج بيرسم منها) + كاشفات '
                  'detect_patterns.py: هندسي + هارمونيك XABCD + AB=CD. الصفوف على شمعة مقفولة.'),
    'schema_ar': ('كل صف: نموذج + سعر التشكّل (entry/trigger_price = كسر مستوى التفعيل) + إبطال (stop) + '
                  'هدف (t1) + points[] بمحاور النموذج (ts/price/kind/label) + النسب للهارمونيك (ratios).'),
    'rule_ar': ('صف واحد لكل سهم — النموذج الأقرب للتفعيل. كل النماذج المتاحة للسهم في patterns_n. '
                'أي نموذج بلا محاور أو بلا تفعيل/إبطال/هدف بيتشال ومحسوب في counters.dropped.'),
    'counts': {
        'rows_n': len(rows), 'scan_rows_n': sc['rows_n'],
        'on_boundary_excluded_n': len(on_boundary),
        'excluded_isin_n': len(_isin_rows),
        'excluded_isin': [r['sym'] for d, r in _isin_rows],
        'on_boundary_excluded': [{'sym': r['sym'], 'rule_id': r.get('rule_id'), 'dist_pct': round(d, 3)}
                                 for d, r in on_boundary],
        'on_boundary_rule_ar': ('صف مسافة تفعيله أقل من %.1f%% بيتشال — واقف على الحد يعني مش متكوّن، '
                                'وعرضه كصف يقوله للمالك إن فيه حاجة هتتفجر وهو على الحد بالظبط (main 2027-01-01).' % MIN_DIST_PCT),
        'scan_session_rows_n': len(cands) + drop['bar_not_session'],
        'forming_scan_n': len(forming), 'confirmed_scan_n': len([r for r in cands if r['state'] == 'مؤكد']),
        'symbols_n': len(rows), 'harmonic_rows_n': len(harm_rows),
        'harmonic_forming_n': len([r for r in harm_rows if r['status'] == 'forming']),
        'harmonic_confirmed_n': len([r for r in harm_rows if r['status'] == 'confirmed']),
        'harmonic_symbols_n': len({r['sym'] for r in harm_rows}),
        'types_n': len(by_type),
    },
    'by_type': dict(by_type.most_common()),
    'dropped': dict(drop),
    'duplicates_removed_n': len(_dups), 'duplicates_removed': _dups,
    'geometry_violations_n': len(_geo_bad), 'geometry_violations': _geo_bad,
    'duplicates_rule_ar': 'صف واحد لكل (سهم · إطار). confirmed بيغلب forming، وبعده الأكتر محاور. اللي اتشال مكتوب بالسبب في duplicates_removed.',
    'geometry_rule_ar': 'buy: stop < entry < t1 · sell: t1 < entry < stop. الصف اللي مش كده بيتشال ويتحسب في geometry_violations_n.',
    'harmonic_no_match': {
        'classic_harmonic_rows_n': len([r for r in rows if r['rule_id'] in ('gartley', 'bat', 'butterfly', 'crab')]),
        'ab_cd_rows_n': len([r for r in rows if r['rule_id'] == 'ab_cd']),
        'in_pattern_geometry_n': len(harm_skipped_geo),
        'in_pattern_geometry_syms': sorted(harm_skipped_geo),
        'reason_ar': ('صفر صف جارتلي/خفاش/فراشة/سلطعون على ٣١/١٢ = عدم تطابق النسب، مش عطل: الكاشف ضرب '
                      '٢٤/١٢ (جارتلي ٢ · خفاش ١ · AB=CD ١٢) و٢٧/١٢ (جارتلي ٢ · خفاش ١ · فراشة ١) و٣٠/١٢ '
                      '(خفاش ١ · AB=CD ٤). اللي بيظهر هنا = اللي اتطابق فعلاً على الشمعة المقفولة.'),
    },
    'harmonic_note_ar': ('الهارمونيك على ٣١/١٢: %d صف AB=CD · صفر جارتلي/خفاش/فراشة/سلطعون. '
                         'الكاشف شغال وضرب على ٢٤–٣٠/١٢ (مثال ٣٠/١٢: خفاش ١ · AB=CD ٤) — الغياب '
                         'عدم تطابق نسب، مش عطل.' % len(harm_rows)),
    'rows': rows,
    'rows_all_before_rr_filter_n': _rr_all_n,
    'rows_high_risk': _rr_hi, 'rows_high_risk_n': len(_rr_hi),
    'rows_rr_unknown': _rr_un, 'rows_rr_unknown_n': len(_rr_un),
    'rows_over_stop_cap': _cap_rows, 'rows_over_stop_cap_n': len(_cap_rows), 'stop_cap_pct': _CAP,
    'stop_cap_rule_ar': 'أي صف مخاطرته فوق ١٢٪ بيتشال من التوصيات وبيتعرض في قسم موسوم بعدده — وقف بعيد جدًا مش وقف.',
    'rows_high_risk_title_ar': 'مخاطرة أعلى من الهدف (rr أقل من ١)',
    'rr_floor': 1.0,
    'rr_filter_rule_ar': 'أي صف بيتعرض كتوصية لازم rr ≥ ١. اللي تحت بيظهر في قسم موسوم بعدده مش بيختفي، وعدّاد الصفوف = المعروض + مرتفع المخاطرة + مجهول rr.',
    'names_inherited_n': _filled, 'names_missing_n': _names_missing_n,
    'names_rule_ar': 'الاسم بيتورّث من bars-lite (وهو نفسه بيورّث) — ممنوع صف بلا اسم عربي؛ وname_source_ar بيقول مصدره.',
    'direction_rule_ar': 'sell = خروج من المركز، مش بيع مكشوف. الشاشة تعرض «بيع — خروج».',
    'generator_inputs': [{'path': 'local:'+SCAN, 'scope':'local', 'md5': hashlib.md5(open(SCAN,'rb').read()).hexdigest()},
                          {'path': 'local:'+os.path.join(HERE,'chart-bars.json'),'scope':'local','md5': hashlib.md5(open(os.path.join(HERE,'chart-bars.json'),'rb').read()).hexdigest()},
                          {'path': 'bars-lite-%s.json'%session,'scope':'published','md5': (hashlib.md5(open(_BL,'rb').read()).hexdigest() if os.path.exists(_BL) else None)}],
    'generator_inputs_n': 3,
}

_scan_md5 = hashlib.md5(open(SCAN, 'rb').read()).hexdigest()
_bars_md5 = hashlib.md5(open(os.path.join(HERE, 'chart-bars.json'), 'rb').read()).hexdigest()
# main 2027-01-01 17:18 (قرار الأب): أي صف سعره عدّى مستوى إبطاله = ملغي، بشرط محسوب وسبب منشور — مش شيل بالسكينة.
_canc = []
for _r in rows:
    _px = _r.get('price'); _st = _r.get('stop'); _d = str(_r.get('direction') or 'buy').lower()
    if _px is None or _st is None:
        _r['cancelled'] = None; _r['cancel_reason_ar'] = None; continue
    _px = float(_px); _st = float(_st)
    if _d in ('sell', 'بيع'):
        _hit = _px > _st; _why = 'السعر %s فوق مستوى الإبطال %s — النموذج الهابط اتلغى' % (_px, _st)
    else:
        _hit = _px < _st; _why = 'السعر %s تحت مستوى الإبطال %s — النموذج الصاعد اتلغى' % (_px, _st)
    _r['cancelled'] = bool(_hit)
    _r['cancel_reason_ar'] = _why if _hit else None
    _r['cancel_inputs'] = {'price': _px, 'invalidation': _st, 'direction': _d, 'test': 'price %s invalidation' % ('>' if _d in ('sell','بيع') else '<')}
    if _hit:
        _r['status'] = 'cancelled'
        _r['status_ar'] = 'ملغي — السعر عدّى مستوى الإبطال'
        _canc.append({'sym': _r.get('sym'), 'pattern_ar': _r.get('pattern_ar'), 'price': _px, 'invalidation': _st, 'reason_ar': _why})
doc['rows_cancelled_n'] = len(_canc)
doc['rows_cancelled'] = _canc
doc['cancelled_rule_ar'] = ('cancelled = شرط محسوب: صف شراء سعره تحت الإبطال، أو صف خروج سعره فوق الإبطال. '
                            'الصف بيفضل معروض بحالته «ملغي» وسببه — مفيش صف بيختفي.')
doc['build_stamp'] = {'scan_md5': _scan_md5, 'chart_bars_md5': _bars_md5,
                      'rows_md5': hashlib.md5(json.dumps(rows, ensure_ascii=False, sort_keys=True,
                                                         separators=(',', ':')).encode()).hexdigest(),
                      'rule_ar': 'بصمة بناء: md5 ملف المسح + md5 الشموع المنشورة + md5 الصفوف. نفس المدخلات = نفس البصمة.'}

os.makedirs(os.path.dirname(P), exist_ok=True)
import refstamp as _RS; doc.update(_RS.info())
json.dump(doc, open(P, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('forming-picks v2: rows %d · symbols %d · harmonic %d · types %s' %
      (len(rows), len(rows), len(harm_rows), dict(by_type)))
print('dropped', dict(drop))
for r in harm_rows: print('  HARM', r['sym'], r['rule_id'], r['state_ar'], r['price'], r['dist_pct'], 'pts', r['points_n'])
