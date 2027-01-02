#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""stamp_rule_edges_2r_identity.py — هوية rule-edges-2r: وقت حقيقي · بصمة كود صادقة · result_digest.

أمر الأب 2027-01-02 11:42: نسختين من نفس الملف بمحتوى مختلف ونفس generated_at ونفس measured_on.
⇒ أي ملف بيقول «أنا قست بكذا» لازم يثبت كذا.

الصدق هنا مهم: الملف المنشور **مش ناتج تشغيل هارنس** — هو نسخة الوكيل (10:07:52) بعد تصحيح حسابي
ثابت (+0.27 أساس البول). فـhitrate_md5 بتاع التشغيل مش موجود عند الناشر، ومكتوب كده صريح بدل
ما يتكتب رقم مش بتاعه.
"""
import json, hashlib, datetime

P = 'rule-edges-2r.json'
d = json.load(open(P, encoding='utf-8'))
prev = d.get('identity_stamp') or {}
now = datetime.datetime.now().astimezone()

# ١) بصمة النتايج نفسها — اللي بتفرّق نسختين حتى لو الكود واحد
sig = [(r.get('rule_id'), r.get('edge_2r_pct'), r.get('verdict_2r'), r.get('verdict_2r_on_t_edge'),
        r.get('n')) for r in sorted(d.get('rules') or [], key=lambda x: str(x.get('rule_id')))]
result_digest = hashlib.md5(json.dumps(sig, ensure_ascii=False, sort_keys=True,
                                       separators=(',', ':')).encode()).hexdigest()
summary_digest = hashlib.md5(json.dumps(d.get('summary'), ensure_ascii=False, sort_keys=True,
                                        separators=(',', ':')).encode()).hexdigest()

d['generated_at'] = now.isoformat(timespec='seconds')          # وقت الكتابة الفعلي
d['result_digest'] = result_digest
d['summary_digest'] = summary_digest
d['identity_stamp'] = {
    'generated_at': d['generated_at'],
    'result_digest': result_digest,
    'file_md5_before_stamp': hashlib.md5(open(P, 'rb').read()).hexdigest(),
    'stamped_by': 'ناشر الفيدات (task agent)',
    'derivation': 'constant_correction',
    'derivation_rule_ar': ('الملف مش ناتج تشغيل هارنس عند الناشر: هو نسخة وكيل القياس '
                           '(generated_at الأصلي 2027-01-02T10:07:52+02:00 · md5 19777291…) بعد تصحيح '
                           'حسابي ثابت +0.27 على edge_2r_pct (أساس بول بلا هدف 1.125 ← بول 2R 0.855). '
                           'التصحيح مكتوب على كل صف في pool_basis_ar وedge_2r_pct_was.'),
    'source_generated_at': '2027-01-02T10:07:52+02:00',
    'source_md5': (d.get('pool_basis_fix') or {}).get('corrected_from_md5'),
    'hitrate_md5': None,
    'hitrate_md5_status': 'not_available_to_publisher',
    'hitrate_md5_rule_ar': ('بصمة hitrate.py اللي اشتغلت مش عند الناشر — الهارنس عند وكيل القياس. '
                            'مكتوبة null صريح بدل رقم مش بتاع التشغيل ده. اللي يطابق لازم ياخدها من '
                            'تشغيل الوكيل نفسه، والـresult_digest فوق هو اللي يميّز النسخة دي.'),
    'measured_on_rule_ar': ('measured_on (panel/helpers/engine/horizon/leak/hitrate) بتوصف تشغيل الوكيل '
                            'اللي الأرقام جاية منه — مش تشغيل عند الناشر. أي تصحيح بعد كده حسابي ومسجّل هنا.'),
    'identity_rule_ar': ('وقت حقيقي وقت الكتابة · result_digest على الأرقام · وبصمة الكود بتنزل null لو '
                         'الكود مش عند اللي كتب الملف. ممنوع رقم كود مش بتاع التشغيل.'),
}
b = json.dumps(d, ensure_ascii=False, separators=(',', ':')).encode()
open(P, 'wb').write(b)
print('generated_at', d['generated_at'])
print('result_digest', result_digest)
print('summary_digest', summary_digest)
print('file md5', hashlib.md5(b).hexdigest()[:8])
