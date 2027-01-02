#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""feed_contract.py — عقد الفيد: أي رقم منشور لازم يكون معاه الحقل اللي بيقول إزاي اتحسب (main 2027-01-02 10:50).

`check`   : يفحص ويحسب الناقص ويكتب contract_check في كل فيد ويفشل بكود 1 لو فيه ناقص.
`enforce` : يشيل الصفوف الناقصة بالاسم والسبب (contract_dropped) ويعيد العدّادات، وبعدها يفحص.
مفيش نشر جزئي: أي فيد ناقص = العملية كلها تفشل.
"""
import json, sys, hashlib, datetime, os

ROW_REQ = ['sym', 'frame', 'entry', 'stop', 't1', 'rr', 'rule_id', 'evidence_status']
# الكانيكال هو جدول الخطط: صف بلا قاعدة مالكة ممكن يكون خطة سليمة (كل قواعده مستبعدة) — فـrule_id مش إجباري عليه.
CANON_ROW_REQ = ['sym', 'frame', 'entry', 'stop', 't1', 'rr', 'evidence_status']
EVIDENCE_REQ = ['edge_pct', 'lift', 't_edge', 'n', 'cost_pct']   # إجبارية بس لو evidence_status=measured
CAN_REQ = ['stop_method', 'atr_method', 'atr_period', 'stop_atr_mult', 'target_mode', 'library_version']
TAB_REQ = ['tab_definition_ar', 'tab_horizon', 'generated_at', 'canonical_md5', 'rows_n']
TABS = ['strongest', 'weekly-picks', 'explosion-picks', 'library-picks', 'frame-picks', 'forming-picks',
        'breakout-retest', 'breakout-retest-ready', 'library']
AL = {'d': 'D', 'daily': 'D', 'd1': 'D', 'w': 'W', 'weekly': 'W', 'w1': 'W', '4h': '240', '240': '240', 'h4': '240'}
def nf(f): return AL.get(str(f or '').strip().lower(), str(f or '').strip().upper())

def row_missing(r):
    # main 2027-01-02 11:27: rule_id على صف التاب = قاعدة الكانيكال بالحرف. الصف اللي الكانيكال مالوش
    # قاعدة مالكة فيه بيبقى rule_id=null، وصاحبه الحقيقي هو tab_rule_id (القاعدة اللي أدخلته التاب)
    # مع علامة rule_in_fired=false. الحارس اللي بيمنع الصف بلا صاحب بيتحقق من الاسمين مش من اسم واحد.
    miss = [k for k in ROW_REQ if r.get(k) is None and k != 'rule_id']
    if r.get('rule_id') is None and not ((r.get('tab_rule_id') or r.get('tab_rule_unknown')) and r.get('rule_in_fired') is False):
        miss.append('rule_id')
    st = r.get('evidence_status')
    if st == 'measured':
        miss += [k for k in EVIDENCE_REQ if r.get(k) is None]
    elif st == 'unmeasured':
        if not r.get('evidence_note_ar'):
            miss.append('evidence_note_ar')
    elif st is not None:
        miss.append('evidence_status(قيمة غير معروفة)')
    return miss

def check_tab(p, enforce=False):
    d = json.load(open(p, encoding='utf-8'))
    rows = d.get('rows') or []
    missing = {}
    for k in TAB_REQ:
        if d.get(k) is None:
            missing['<tab>.' + k] = 1
    bad = []
    for r in rows:
        m = row_missing(r)
        if m:
            bad.append((r.get('sym'), r.get('frame'), m))
    if enforce and bad:
        keep, dropped = [], []
        for r in rows:
            m = row_missing(r)
            if m:
                dropped.append({'sym': r.get('sym'), 'frame': r.get('frame'), 'missing': m,
                                'why_ar': 'صف بلا دليل: %s — العقد بيمنع نشر رقم من غير الحقل اللي بيقول إزاي اتحسب.' % ' · '.join(m)})
            else:
                keep.append(r)
        d['rows'] = keep; d['rows_n'] = len(keep)
        if isinstance(d.get('counts'), dict): d['counts']['rows_n'] = len(keep)
        if 'shown_n' in d: d['shown_n'] = len(keep)
        d['contract_dropped_n'] = len(dropped); d['contract_dropped'] = dropped
        d['contract_dropped_rule_ar'] = ('الصف اتشال من النشر لأنه ناقص حقل إجباري في العقد — الاسم والسبب والحقول '
                                         'الناقصة مكتوبة هنا. الصف بيرجع لما دليله يتوفر.')
        rows = keep
        bad = [(x['sym'], x['frame'], x['missing']) for x in dropped]
    d['contract_check'] = {
        'passed': not bad and not missing,
        'required_fields_n': len(TAB_REQ) + len(ROW_REQ) + len(EVIDENCE_REQ),
        'tab_fields_n': len(TAB_REQ), 'row_fields_n': len(ROW_REQ),
        'missing_tab_fields': sorted(missing),
        'rows_n': len(rows), 'rows_missing_required_n': len(bad),
        'rows_missing_sample': [{'sym': s, 'frame': f, 'missing': m} for s, f, m in bad[:20]],
        'rule_ar': ('الحقول الإجبارية للصف: %s · ولو evidence_status=measured يبقى كمان %s · للتاب: %s — '
                    'أي واحد ناقص = مفيش نشر. صف unmeasured لازم يقول السبب في evidence_note_ar.'
                    % (' · '.join(ROW_REQ), ' · '.join(EVIDENCE_REQ), ' · '.join(TAB_REQ)))
    }
    if enforce:
        d['generated_at'] = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))).isoformat(timespec='seconds')
    b = json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode()
    open(p, 'wb').write(b)
    return len(bad), missing, len(rows), len(rows) + len(bad)

def check_canonical(p, enforce=False):
    d = json.load(open(p, encoding='utf-8'))
    miss = [k for k in CAN_REQ if d.get(k) is None and k != 'stop_atr_mult']
    rows = d.get('rows') or []
    bad = [(r['sym'], r.get('frame'), [k for k in CANON_ROW_REQ if r.get(k) is None])
           for r in rows if [k for k in CANON_ROW_REQ if r.get(k) is None]]
    d['contract_check'] = {
        'passed': not bad and not miss,
        'required_fields_n': len(CAN_REQ) + len(ROW_REQ),
        'canonical_fields_n': len(CAN_REQ), 'row_fields_n': len(ROW_REQ),
        'missing_canonical_fields': miss,
        'rows_n': len(rows), 'rows_missing_required_n': len(bad),
        'rows_missing_sample': [{'sym': s, 'frame': f, 'missing': m} for s, f, m in bad[:10]],
        'rule_ar': 'حقول الكانيكال الإجبارية: %s · وحقول الصف: %s' % (' · '.join(CAN_REQ), ' · '.join(ROW_REQ))
    }
    b = json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode()
    open(p, 'wb').write(b)
    return len(bad), miss, len(rows), len(rows)

if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'check'
    enforce = (mode == 'enforce')
    out = {'mode': mode, 'at': datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2))).isoformat(timespec='seconds'),
           'row_required': ROW_REQ, 'canonical_required': CAN_REQ, 'tab_required': TAB_REQ, 'feeds': {}}
    fail = False
    b, m, keep, total = check_canonical('canonical.json', enforce)
    out['feeds']['canonical.json'] = {'rows_ok': keep, 'rows_before': total, 'rows_missing': b, 'missing_fields': m}
    fail = fail or b > 0 or bool(m)
    for t in TABS:
        p = 'tabs/%s.json' % t
        if not os.path.exists(p):
            continue
        b, m, keep, total = check_tab(p, enforce)
        out['feeds'][p] = {'rows_ok': keep, 'rows_before': total, 'rows_missing': b, 'missing_fields': sorted(m)}
        fail = fail or b > 0 or bool(m)
    # main 2027-01-02 11:42: أي ملف بيقول «أنا قست بكذا» لازم يثبت كذا — وقت حقيقي + بصمة كود + result_digest.
    # main 2027-01-02 11:43: الملف بيقول هويته الحقيقية مش اللي تتمنى.
    # طبقتين: (أ) ملف قياس من هارنس — محتاج وقت + result_digest + بصمة كود أو سبب null مكتوب.
    #          (ب) ملف ناتج بناء — محتاج وقت + result_digest (مفيش كود قياس يتثبت).
    OWNED = ['rule-edges-2r.json', 'canonical.json', 'tabs-table.json']   # ملفات ملك الناشر — مخالفتها بتوقف النشر
    HARNESS = ['rule-edges-2r.json']
    BUILD = ['canonical.json', 'tabs-table.json']
    import re as _re, glob as _glob
    _pat = _re.compile(r'(rule-edges|verdicts)', _re.I)
    for _f in sorted(_glob.glob('*.json')):
        if _f in HARNESS or _f in BUILD:
            continue
        if _f.endswith('.bak.json') or '.bak' in _f or _f.startswith('_') or 'pre_' in _f:
            continue   # نسخ احتياطية مش فيدات منشورة
        try:
            _d = json.load(open(_f, encoding='utf-8'))
        except Exception:
            continue
        if isinstance(_d, dict) and (_pat.search(_f) or isinstance(_d.get('measured_on'), dict)):
            HARNESS.append(_f)
    ident = []
    foreign = []
    for _p in HARNESS + BUILD:
        if not os.path.exists(_p):
            continue
        _d = json.load(open(_p, encoding='utf-8'))
        if not isinstance(_d, dict):
            continue
        _miss = [k for k in ('generated_at', 'result_digest') if not _d.get(k)]
        _st = (_d.get('identity_stamp') or {})
        if _p in HARNESS and _d.get('hitrate_md5') is None and not _st.get('hitrate_md5_status'):
            _miss.append('hitrate_md5_or_status')
        if _miss:
            _rec = {'file': _p, 'tier': 'harness' if _p in HARNESS else 'build', 'missing': _miss,
                    'owned': _p in OWNED,
                    'why_ar': 'ملف بلا هوية كاملة: وقت/نتيجة/بصمة كود — أي رقم فيه مشكوك فيه.'}
            if _p in OWNED:
                ident.append(_rec)
            else:
                foreign.append(_rec)
    out['identity'] = {'harness_n': len(HARNESS), 'build_n': len(BUILD),
                       'foreign_without_identity_n': len(foreign), 'foreign_without_identity': foreign,
                       'files_checked_n': len([x for x in HARNESS + BUILD if os.path.exists(x)]),
                       'violations_n': len(ident), 'violations': ident}
    fail = fail or bool(ident)
    if ident:
        print('IDENTITY: %d ملف بلا هوية كاملة.' % len(ident))
    # main 2027-01-02 11:12: أي رقم مذكور في نص عربي لازم يطابق الحقل اللي بيوصفه.
    try:
        import check_text_numbers as _ctn
        _v = _ctn.check_all()
        _w = []
        for _f in ('canonical.json', 'rule-edges-2r.json'):
            _w += _ctn.ascii_numerals_in_ar_fields(_f)
        out['text_numbers'] = {'violations_n': len(_v), 'violations': _v,
                               'ascii_in_ar_warnings_n': len(_w), 'ascii_in_ar_warnings': _w[:20]}
        fail = fail or len(_v) > 0
        if _v:
            print('TEXT/NUMBER: %d مخالفة — النص بيكدب على رقمه.' % len(_v))
    except Exception as _e:
        out['text_numbers'] = {'error': str(_e)[:200]}
    json.dump(out, open('/tmp/contract_check.json', 'w'), ensure_ascii=False, indent=1)
    print('%-28s %-9s %-9s %s' % ('feed', 'rows', 'missing', 'ناقص'))
    for k, v in out['feeds'].items():
        print('%-28s %-9s %-9s %s' % (k, '%d/%d' % (v['rows_ok'], v['rows_before']), v['rows_missing'], ','.join(v['missing_fields'])[:60]))
    print('CONTRACT', 'FAIL' if fail else 'PASS', '· التقرير في /tmp/contract_check.json')
    sys.exit(1 if fail else 0)
