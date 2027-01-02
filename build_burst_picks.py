#!/usr/bin/env python3
"""tabs/burst-picks.json — مولّد مسمّى (main 2026-12-31 21:07، ملكية الناشر).

النطاق: تحديث خطة الصفوف الموجودة على آخر جلسة مقفولة (31/12) — سعر · وقف بهندسة المالك ·
هدف١ لازم فوق السعر. اختيار الصفوف نفسه من البناء السابق ومش بيتغير هنا (مفيش إعادة اكتشاف).
الاستخدام: python3 build_burst_picks.py [--dry]
"""
import json, os, sys
import refresh_tab_plan as R

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'tabs', 'burst-picks.json')
# main 2027-01-02 11:35: مالك المسار واحد — المولّد بيكتب على المسار المنشور مباشرة.
# قبل كده كان بيكتب /tmp وخطوة تانية بتنقل، فالعدّاد كان بيضيع في النقل (rows_n 15 مقابل 14 صف).
OUT = 'tabs/burst-picks.json'
SCOPE = ('تحديث خطة على 31/12: السعر وآخر شمعة من chart-bars · الوقف بهندسة المالك · '
         'هدف١ لازم فوق السعر. اختيار الصفوف من البناء السابق — مفيش إعادة اكتشاف أنماط هنا.')


def main():
    dry = '--dry' in sys.argv
    d = json.load(open(SRC, encoding='utf-8'))
    bars = R.load_bars()
    rows = d.get('rows') or []
    moved = t1_nulled = skipped = 0
    for r in rows:
        ch = R.refresh(r, bars, price_key='price', t1_key='t1', stop_key='stop',
                       asof_key='bar_asof', frame_key='frame')
        if ch.get('refresh_skip_ar'):
            skipped += 1
            r['refresh_skip_ar'] = ch['refresh_skip_ar']
            continue
        if r.get('price') != ch.get('price'):
            r['price_was'] = r.get('price')
            moved += 1
        if 't1_was' in ch:
            t1_nulled += 1
        r.update(ch)
    # main 2027-01-01 04:33: السعر لازم يطابق quotes-lite — البوابة رفضت النشر على drift 4.28/4.25.
    # المصدر الرسمي للسعر هو فيد الأسعار، مش آخر شمعة في chart-bars.
    _ql = {str(x.get('sym')): x for x in (json.load(open(os.path.join(HERE, 'quotes-lite.json'), encoding='utf-8')).get('rows') or [])}
    psync = 0
    for r in rows:
        q = _ql.get(str(r.get('sym')))
        if q and q.get('price') is not None:
            if r.get('price') != q['price']:
                r['price_was'] = r.get('price')
                r['price'] = q['price']
                psync += 1
            r['price_asof'] = str(q.get('bar_date') or q.get('price_session') or '')[:10]
            r['price_source'] = 'quotes-lite'
    d['price_synced_from_quotes_n'] = psync
    d['price_source_rule_ar'] = 'سعر الصف = quotes-lite (فيد الأسعار الرسمي) · price_asof = جلسته · مفيش سعر من شمعة تانية.'
    d['rows'] = rows
    d['rows_n'] = len(rows)
    d['price_refreshed_n'] = moved
    d['t1_nulled_n'] = t1_nulled
    d['refresh_skipped_n'] = skipped
    # main 2026-12-31 22:05: stale لازم يبان على الشاشة مش يتخبّى
    if d.get('stale'):
        d['stale_reason_ar'] = ('التاب مبني على مصدر جلسة أقدم (%s) — الأسعار والخطة محدّثة على %s، '
                                'بس اختيار الصفوف نفسه من المصدر القديم.' % (str(d.get('source_session') or 'مصدر قديم'),
                                                                              str(d.get('session') or '31/12')))
        d['stale_visible_ar'] = 'stale=true — السبب مكتوب في stale_reason_ar، وممنوع يختفي من الشاشة.'
    d['dropped_rows_n'] = sum(1 for r in rows if r.get('dropped_reason'))
    d['counts_check_ar'] = 'rows_n = rows · price_refreshed_n + (اللي سعره ما اتغيرش) = rows_n - refresh_skipped_n'
    R.stamp(d, 'build_burst_picks.py', SCOPE)
    txt = json.dumps(d, ensure_ascii=False, separators=(',', ':'))
    if not dry:
        open(OUT, 'w', encoding='utf-8').write(txt)
    print('burst-picks rows %d · price moved %d · t1 nulled %d · skipped %d' % (len(rows), moved, t1_nulled, skipped))
    return 0


if __name__ == '__main__':
    sys.exit(main())
