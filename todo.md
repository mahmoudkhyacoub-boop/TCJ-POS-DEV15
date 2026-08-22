# V118 Visual-Only Web-Style Redesign

- [x] Audit existing CustomTkinter layout and style helpers.
- [x] Preserve all database, accounting, transaction, and role logic unchanged.
- [x] Restyle the shell as a web-style dashboard with persistent sidebar, header, cards, and responsive content regions.
- [x] Preserve Arial Bold 14 and Arabic text handling.
- [x] Preserve TCJ branding and icon behavior.
- [x] Compile and smoke-check the modified application.
- [x] Package the visual-only V118 update with main.py, build.yml, icon.ico, and icon.png.
- [x] Deliver a concise change report and usage instructions.

- [x] Deliver the updated V118 package with configurable database and invoice storage paths.

## Scope Guard

This task must not alter SQLite schemas, SQL queries, accounting formulas, transaction handlers, permissions, invoice calculations, payment logic, WhatsApp behavior, or feature availability. Only UI styling, layout geometry, widget grouping, colors, spacing, and appearance-level helpers may change.

## Style Direction

Royal Crimson Executive web-dashboard styling: persistent crimson sidebar, white content cards, compact top header, clear section hierarchy, responsive expansion, preserved Arial Bold 14 typography, and no business-logic changes.

## Style Decisions

- Keep the existing font family and requested bold sizing.
- Use crimson only for primary navigation and high-priority actions; use neutral cards for data clarity.
- Preserve Arabic reshaping and existing labels.
- Prefer appearance-only edits over refactoring handlers.

## References

- Existing V118 source: `/home/ubuntu/trend_center_advanced/main.py`
- Existing build workflow: `/home/ubuntu/trend_center_advanced/build.yml`
- Existing assets: `/home/ubuntu/trend_center_advanced/icon.ico`, `/home/ubuntu/trend_center_advanced/icon.png`

## دورة الأرصدة وتقرير المطابقة
- [x] فحص جداول الدورات والمطابقات الحالية وترحيل الحقول القديمة دون فقدان البيانات.
- [x] حفظ الرصيد الافتتاحي الفعلي عند تثبيت تاريخ الدورة وربطه بنطاقها.
- [x] حفظ أرصدة نهاية الفترة الفعلية عند حفظ المطابقة.
- [x] إنشاء تقرير مالي PDF عربي من بيانات الدورة والمطابقة.
- [x] اختبار السيناريو من بداية الدورة إلى حفظ التقرير والتحقق من عدم تعديل الحركات السابقة.

## استكمال تطوير دورة الأرصدة والتقرير المالي
- [x] تقييد تعديل الأرصدة الافتتاحية في مطابقة الأرصدة حتى إغلاق الدورة.
- [x] جعل إغلاق الفترة يعيد فتح التعديل وإعادة التثبيت.
- [x] اختبار بقاء سجل المطابقة السابقة دون حذف.
- [x] التحقق من بقاء المرجع الأساسي بعد إغلاق وإعادة تشغيل البرنامج.
- [x] منع اللقطات الحالية من استبدال المرجع الأساسي.
- [x] ربط المقارنة دائماً بآخر مرجع أساسي محفوظ.
- [x] اختبار الحفظ وإعادة التحميل وتجهيز الحزمة.
- [x] إضافة زر إغلاق الفترة بجانب حفظ المطابقة.
- [x] حفظ حالة الإغلاق دون حذف حركات الفترة السابقة.
- [x] إعادة تفعيل تثبيت دورة جديدة بعد الإغلاق.
- [x] اختبار فتح الأرصدة وتعديلها وإعادة تثبيت الدورة.
- [x] التحقق من بقاء الرصيد الافتتاحي بعد إغلاق وإعادة تشغيل البرنامج.
- [x] التحقق من استخدام الرصيد الافتتاحي المحفوظ في معادلة المطابقة.
- [x] إعادة مراجعة حفظ الرصيد الافتتاحي وربطه بنطاق الدورة.
- [x] التحقق من حفظ الأرصدة الفعلية النهائية وعدم الكتابة فوق الحركات السابقة.
- [x] التحقق من إصدار PDF وربطه بسجل المطابقة.
- [x] إعادة بناء الحزمة النهائية بعد التحقق.

## Current Focused Fix

- [x] Inspect the financial-position screen status label that appears highlighted in yellow.
- [x] Apply only a visual RTL-safe fix without changing accounting behavior.
- [x] Validate Python syntax and package the corrected V130 files.

## Status Strip Removal

- [ ] Remove the highlighted current-status strip from the financial-position header.
- [ ] Preserve status updates internally without changing calculations or permissions.
- [x] Validate and package the corrected V130 files.
