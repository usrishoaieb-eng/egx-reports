# تدقيق الحراس — ٢٨/١٢/٢٠٢٦

طلب main 13:33: كل ملف بمولّده، مين فيه حارس مستحيل يفشل (`or True` · `except: pass` · `assert True` · `try` بيسكت).

## حراس حقيقية — اتصلحت أو مستنية

| الملف:السطر | النوع | كان بيحصل إيه | الحالة |
|---|---|---|---|
| `build_last_session_result.py` (نهاية `main`) | `assert ... or True` | `assert` مستحيل يفشل — أول ما اتشال بان إن صيغة العدّ غلط (`_rows - عدد التابات الفاضية` بدل صفوفها) | **اتصلح** ٢٨/١٢ ١٣:٣٤ — الصيغة `_expect = _rows`، والعدّ ٨٢ = ٤ + ٧٨ |
| `publish_feeds.py:51` | `except Exception: pass` | لو قراءة الجلسة المنشورة فشلت، `remote_sess` يفضل `None` والحارس يتخطى → كتابة فوق جلسة أحدث | **اتصلح** ٢٨/١٢ ١٣:٣٧ — الفشل بيمنع نشر الملف ويقول السبب |
| `commit_cycle.py:91` | `except Exception: pass` | فشل قراءة وقت آخر كوميت = عمر مجهول؛ كان بيطلع تحذير صامت السبب | **اتصلح** ٢٨/١٢ ١٣:٣٧ — بيطبع `AGE UNKNOWN` بالسبب |
| `quotes_tick.py:590` | `except Exception: pass` | فحص مدى سعر البورصة جوه `try` بيسكت → صف برّه المدى يعدّي | **مستني** — بعد كوميت الأسعار الجاي (main: ممنوع نلمس quotes_tick وسط الجلسة) |
| `quotes_tick.py:596` | `except Exception: pass` | فحص الإغلاق السابق الرسمي، نفس النمط | **مستني** — نفس السبب |

## حالة محلية — مش حراس (سايبها بقرار main 13:35)

كل المواضع دي بتكتب أو بتقرا ملف حالة محلي (cache · seen · snapshot). فشلها بيضيّع تحسين أداء أو بيخلي القيمة تتحسب من جديد، مش بيسمح بمرور رقم غلط.

| الملف:السطر | النوع | بيعمل إيه |
|---|---|---|
| `quotes_tick.py:405` | `except: pass` | كتابة ملف حالة الأسعار |
| `quotes_tick.py:521` | `except: pass` | كتابة `last_seen` |
| `quotes_tick.py:537` | `except: pass` | كتابة تاريخ الأسعار |
| `quotes_tick.py:758` | `except: pass` | كتابة علامة وقت |
| `quotes_tick.py:1025` | `except: pass` | قراءة نسخة منشورة سابقة للمقارنة |
| `quotes_tick.py:1108` | `except: pass` | كتابة بصمة النشر |
| `publish_bars_lite.py:21` | `except: pass` | قراءة sha الملف الموجود |
| `publish_rec.py:20` | `except: pass` | قراءة sha الملف الموجود |
| `publish_report.py:25` | `except: pass` | قراءة sha الملف الموجود |
| `publish_feeds.py:16` | `except: pass` | قراءة sha الملف الموجود |
| `build_feeds.py:34` | `except: pass` | قراءة sha الملف الموجود |
| `build_symbols.py:322` | `except: pass` | كتابة نسخة المانيڤست السابقة |
| `filings_build.py:26` | `except: pass` | قراءة ملف الإفصاحات المقروءة |

## قاعدة

الحارس اللي مش ممكن يفشل مش حارس. أي `try` حوالين فحص لازم يا إما يوقّف النشر، يا إما يطبع السبب — الصمت ممنوع.
