#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_text_numbers.py — أي رقم مذكور في نص عربي لازم يطابق الحقل اللي بيوصفه.

أمر الأب 2027-01-02 11:12: «النص اللي بيكدب على رقمه أخطر من الرقم الغلط، لأن الرقم بيتفحص
والنص بيتبني عليه». النهاردة اتكرر ٣ مرات: rr ثابت ٢٫٠ ومسمّى نسبة · rr_reason_ar بيقول مقاومة
وresistance_1 فاضي · التكلفة ١٪ والرقم ٠٫٣.

الطريقة: جدول تصريحي (ملف · مسار النص · الحقول اللي النص بيوصفها). النص بيتحوّل لأرقام عربية،
وكل رقم متوقع لازم يظهر في النص. مفيش تخمين: الحقول مذكورة بالمسار.
"""
import json, re, os, sys

AR = '٠١٢٣٤٥٦٧٨٩'


def to_ar(x):
    """أرقام عربية بإشكال الكتابة الشائعة (فاصلة عربية أو نقطة، بكسور أو بدون)."""
    if x is None:
        return []
    out = set()
    s = ('%g' % float(x)) if isinstance(x, (int, float)) else str(x)
    out.add(s)                     # الشكل اللاتيني مقبول كمان (١٢٫٠ و12.0 نفس الرقم)
    if '.' in s:
        out.add(s + '٪'); out.add(s + '%')
    for sep in ('٫', '.'):
        t = ''.join(AR[int(c)] if c.isdigit() else (sep if c == '.' else c) for c in s)
        out.add(t)
        if '.' in s:
            out.add(t + '٪'); out.add(t + '%')
    return out


def get(doc, path):
    cur = doc
    for part in path.split('.'):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


# (ملف, مسار النص, [(مسار الحقل, وصف عربي), ...])
PAIRS = [
    ('rule-edges-2r.json', 'definitions.edge_definition_ar', [('definitions.cost_pct', 'التكلفة')]),
    ('rule-edges-2r.json', 'definitions.warmup_note_ar', [('definitions.warmup_bars', 'الإحماء')]),
    ('rule-edges-2r.json', 'definitions.spacing_rule_ar', [('definitions.spacing_bars', 'التباعد')]),
    ('rule-edges-2r.json', 'definitions.cost_note_ar',
     [('definitions.cost_pct', 'التكلفة'), ('definitions.cost_basis_previous', 'الأساس القديم')]),
    ('canonical.json', 'stop_cap_rule_ar', [('stop_cap_pct', 'سقف الوقف')]),
    ('canonical.json', 'rr_rule_ar', [('rr_constant_value', 'نسبة الهدف')]),
    ('canonical.json', 'target_rule_ar', [('rr_constant_value', 'نسبة الهدف')]),
]


def check_file(path):
    if not os.path.exists(path):
        return []
    doc = json.load(open(path, encoding='utf-8'))
    bad = []
    for f, tpath, fields in PAIRS:
        if f != path:
            continue
        txt = get(doc, tpath)
        if not isinstance(txt, str):
            continue
        for npath, label in fields:
            val = get(doc, npath)
            if val is None:
                continue
            forms = to_ar(val)
            if not any(x in txt for x in forms):
                bad.append({'file': path, 'text_field': tpath, 'number_field': npath,
                            'expected_any_of': sorted(forms), 'value': val,
                            'why_ar': '%s مذكور في النص لازم يطابق %s = %s — النص مش بيذكر الرقم ده.'
                                      % (label, npath, val)})
    return bad


ASCII_IN_AR = re.compile(r'(?<![A-Za-z_0-9])[0-9]+(?:[.,][0-9]+)?')


def ascii_numerals_in_ar_fields(path):
    """أرقام لاتينية جوه حقل عربي — مش كذب على الرقم، بس مخالف لقاعدة «حقل _ar عربي». تحذير مش مخالفة."""
    if not os.path.exists(path):
        return []
    doc = json.load(open(path, encoding='utf-8'))
    out = []
    def walk(o, path_=''):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, str) and k.endswith('_ar') and ASCII_IN_AR.search(v):
                    out.append({'file': path, 'field': (path_ + '.' + k).lstrip('.'), 'sample': v[:60]})
                else:
                    walk(v, path_ + '.' + k)
        elif isinstance(o, list) and len(o) < 40:
            for i, v in enumerate(o):
                walk(v, path_ + '/%d' % i)
    walk(doc)
    return out


def check_all(files=None):
    files = files or sorted({f for f, _, _ in PAIRS})
    out = []
    for f in files:
        out += check_file(f)
    return out


if __name__ == '__main__':
    v = check_all()
    w = []
    for f in ('canonical.json', 'rule-edges-2r.json'):
        w += ascii_numerals_in_ar_fields(f)
    print(json.dumps({'violations_n': len(v), 'violations': v, 'warnings_n': len(w),
                      'ascii_in_ar_warnings': w[:10]}, ensure_ascii=False, indent=1))
    sys.exit(0 if not v else 4)
