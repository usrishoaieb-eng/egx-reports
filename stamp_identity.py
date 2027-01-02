#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""stamp_identity.py — هوية الملفات المقاسة: generated_at موجود + result_digest على النتايج.

أمر الأب 2027-01-02 11:43: الملف بيقول هويته الحقيقية مش الهوية اللي تتمنى.
مشتق يقول مشتق · مقاس يقول مقاس · ومفيش ملف يقول مقاس وهو مشتق.
"""
import json, hashlib, os, datetime

FIELDS = {
    'canonical.json': ('rows', lambda r: (r.get('sym'), str(r.get('frame')), r.get('entry'), r.get('stop'),
                                          r.get('t1'), r.get('rr'), r.get('rule_id'), r.get('status'),
                                          r.get('recommendation_ok'))),
    'tabs-table.json': ('tabs', lambda t: (t.get('tab'), t.get('state'), t.get('rules_pass'),
                                           t.get('rules_measured'), t.get('file'))),
}
for p, (listkey, keyfn) in FIELDS.items():
    if not os.path.exists(p):
        continue
    d = json.load(open(p, encoding='utf-8'))
    items = d.get(listkey) or []
    sig = sorted([keyfn(x) for x in items], key=lambda t: str(t))
    dg = hashlib.md5(json.dumps(sig, ensure_ascii=False, sort_keys=True,
                                separators=(',', ':')).encode()).hexdigest()
    d['result_digest'] = dg
    d['identity'] = {'kind': 'derived_from_build', 'result_digest': dg,
                     'items_n': len(items), 'digest_fields': list(keyfn(items[0])) if items else [],
                     'generated_at': d.get('generated_at'),
                     'rule_ar': ('result_digest على حقول النتيجة لكل صف — أي تغيير في صف أو حكم يغيّر البصمة.'),}
    open(p, 'w', encoding='utf-8').write(json.dumps(d, ensure_ascii=False, separators=(',', ':')))
    print(p, 'result_digest', dg[:12], 'items', len(items))
