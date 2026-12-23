"""Short creator-facing copy. Paths, hashes, template ids and engine diagnostics belong in the JSON report."""

DIALECTS = ("eg", "gulf", "levant", "msa-white", "en")
LINES = {
    "font": (
        "راجع الخط ومقاسه وتباعد السطور.",
        "راجع الخط وحجمه وتباعد السطور.",
        "راجع الخط وحجمه والمسافة بين السطور.",
        "راجع الخط وحجمه وتباعد السطور.",
        "Check the font family, size and line spacing.",
    ),
    "contrast": (
        "راجع ألوان الكتابة والخلفية عشان الكلام يبقى واضح.",
        "راجع لون النص والخلفية عشان تكون القراءة واضحة.",
        "راجع لون الخط والخلفية لحتى يبين الكلام.",
        "راجع ألوان النص والخلفية لضمان وضوح القراءة.",
        "Check text and background colours for readable contrast.",
    ),
    "size": (
        "صغّر ملف الشكل لحد 150 كيلوبايت.",
        "صغّر ملف الشكل إلى 150 كيلوبايت.",
        "صغّر ملف الشكل لحد 150 كيلوبايت.",
        "قلّل حجم الملف إلى 150 كيلوبايت.",
        "Keep the look file within 150 KB.",
    ),
    "draft": (
        "جهّزت الشكل للمعاينة.",
        "جهّزت لك الشكل للمعاينة.",
        "حضّرتلك الشكل لتشوفه.",
        "الشكل جاهز للمعاينة.",
        "Your draft is ready to preview.",
    ),
    "pairReady": (
        "جهّزت لك شكلين تختار بينهم.",
        "جهّزت لك شكلين تختار بينهم.",
        "حضّرتلك شكلين لتختار بيناتن.",
        "جهّزت شكلين للاختيار بينهما.",
        "Two looks are ready to compare.",
    ),
    "ok": ("الشكل جاهز.", "الشكل جاهز.", "الشكل جاهز.", "الشكل جاهز.", "The look is ready."),
    "saved": (
        "حفظت شكل «{}» للبوستات الجاية.",
        "حفظت شكل «{}» لمنشوراتك الجاية.",
        "حفظت شكل «{}» لمنشوراتك الجاية.",
        "حفظت شكل «{}» للمنشورات القادمة.",
        "Saved “{}” for future posts.",
    ),
    "clear": (
        "شلت الشكل المحفوظ واحتفظت بالصور.",
        "شلت الشكل المحفوظ وخليت الصور.",
        "شلت الشكل المحفوظ وخلّيت الصور.",
        "أزلت الشكل المحفوظ وأبقيت الصور.",
        "Removed the saved look and kept the pictures.",
    ),
    "empty": (
        "لسّه ما حفظتش شكل للبراند ده.",
        "ما حفظت شكل لهالعلامة للحين.",
        "لسّا ما حفظت شكل لهالعلامة.",
        "لا يوجد شكل محفوظ لهذه العلامة.",
        "This brand has no saved look yet.",
    ),
    "schema": (
        "راجع بيانات الشكل واختيارات الألوان والخطوط.",
        "راجع بيانات الشكل واختيارات الألوان والخطوط.",
        "راجع بيانات الشكل والألوان والخطوط.",
        "راجع بيانات الشكل والألوان والخطوط.",
        "Check the look settings, colours and fonts.",
    ),
    "colors": (
        "ابعتلي من لون لتلاتة من ألوان البراند.",
        "أرسل لي من لون إلى ثلاثة من ألوان علامتك.",
        "ابعتلي من لون لتلاتة من ألوان علامتك.",
        "أرسل من لون إلى ثلاثة من ألوان علامتك.",
        "Send one to three brand colours.",
    ),
    "picture": (
        "راجع ملف الصورة وحجمها، الحد الأقصى ٢ ميجا.",
        "تأكّد من الصورة وحجمها، الحد الأعلى ٢ ميجا.",
        "تأكّد من ملف الصورة وحجمها، الحد ٢ ميغا.",
        "تحقّق من ملف الصورة وحجمها، الحد الأقصى ٢ ميغابايت.",
        "Check the picture file and keep it within 2 MB.",
    ),
    "photo": (
        "الصورة لشخص ولا لمنتج؟",
        "الصورة لشخص أو لمنتج؟",
        "الصورة لشخص ولا لمنتج؟",
        "هل الصورة لشخص أم لمنتج؟",
        "Is the photo of a person or an object?",
    ),
    "brand": (
        "راجع اسم البراند وملفّه.",
        "تأكّد من اسم العلامة وملفها.",
        "تأكّد من اسم العلامة وملفها.",
        "تحقّق من اسم العلامة وملفها.",
        "Check the brand name and file.",
    ),
    "pair": (
        "اختار شكلين مختلفين من المجموعة.",
        "اختر شكلين مختلفين من المجموعة.",
        "اختار شكلين مختلفين من المجموعة.",
        "اختر شكلين مختلفين من المجموعة.",
        "Choose two different looks from the collection.",
    ),
    "template": (
        "في تصميم محتاج تعديل قبل ما يتحفظ.",
        "فيه تصميم يحتاج تعديل قبل الحفظ.",
        "في تصميم بدّه تعديل قبل الحفظ.",
        "يحتاج أحد التصاميم إلى تعديل قبل الحفظ.",
        "A page layout needs changes before it can be saved.",
    ),
    "literal": (
        "شيل أي لينك أو اسم حساب أو كلام ثابت من التصميم.",
        "شِل الروابط وأسماء الحسابات والنصوص الثابتة من التصميم.",
        "شيل الروابط وأسماء الحسابات والكلام الثابت من التصميم.",
        "أزل الروابط وأسماء الحسابات والنصوص الثابتة من التصميم.",
        "Remove links, account names and fixed wording from the layout.",
    ),
    "approval": (
        "اعرض الشكل الحالي وخلّي صاحب البراند يوافق عليه الأول.",
        "اعرض الشكل الحالي وخذ موافقة صاحب العلامة أول.",
        "اعرض الشكل الحالي وخد موافقة صاحب العلامة بالأول.",
        "اعرض الشكل الحالي واحصل على موافقة صاحبه أولًا.",
        "Show the current look and get the creator’s approval first.",
    ),
    "record": (
        "اعرض الشكل تاني بعد مراجعة كل تصميم بالمحتوى القصير والطويل.",
        "اعرض الشكل مرّة ثانية بعد مراجعة كل تصميم بالنص القصير والطويل.",
        "اعرض الشكل مرّة تانية بعد مراجعة كل تصميم بالنص القصير والطويل.",
        "أعد عرض الشكل بعد مراجعة كل تصميم بنص قصير وآخر طويل.",
        "Show the look again after checking every layout with short and long content.",
    ),
    "kit": (
        "صدّر النسخة دي بنفس الشكل وراجع ملفات النشر الأول.",
        "صدّر هالنسخة بنفس الشكل وراجع ملفات النشر أول.",
        "صدّر هالنسخة بنفس الشكل وراجع ملفات النشر بالأول.",
        "صدّر هذه النسخة بالشكل نفسه وراجع ملفات النشر أولًا.",
        "Export this version with the same look and check its publishing files first.",
    ),
    "preset": (
        "البوست ده بستايل جاهز، أقدر أقترح لك شكلين خاصّين بيك.",
        "هالمنشور بتصميم جاهز، أقدر أقترح لك شكلين خاصّين فيك.",
        "هالمنشور بتصميم جاهز، فيني اقترحلك شكلين خاصّين فيك.",
        "هذا المنشور بتصميم جاهز، ويمكنني اقتراح شكلين خاصّين بك.",
        "This post uses a preset. I can propose two personal looks instead.",
    ),
    "skipped": (
        "ما حفظتش صفحة {} لأن كلامها مش مربوط بخانات قابلة للتغيير.",
        "ما حفظت صفحة {} لأن نصها مو مربوط بخانات قابلة للتغيير.",
        "ما حفظت صفحة {} لأن كلامها مو مربوط بخانات قابلة للتغيير.",
        "لم أحفظ الصفحة {} لأن نصها غير مرتبط بحقول قابلة للتغيير.",
        "I left out page {} because its wording is not fully bound to editable fields.",
    ),
    "product": ("حدّثت منتجاتك.", "حدّثت منتجاتك.", "حدّثت منتجاتك.", "حدّثت منتجاتك.", "Updated your products."),
    "products": (
        "تقدر تحفظ لحد ١٢ منتج، كل واحد باسم مختلف.",
        "تقدر تحفظ إلى ١٢ منتج، كل واحد باسم مختلف.",
        "فيك تحفظ لحد ١٢ منتج، كل واحد باسم مختلف.",
        "يمكنك حفظ ١٢ منتجًا بأسماء مختلفة.",
        "Keep up to 12 products with distinct names.",
    ),
    "missing": (
        "مفيش لوجو محفوظ لـ{}، فكتبت الاسم.",
        "ما فيه شعار محفوظ لـ{}، فكتبت الاسم.",
        "ما في شعار محفوظ لـ{}، فكتبت الاسم.",
        "عرضت اسم {} لعدم وجود شعار محفوظ.",
        "No logo is saved for {}, so I used its name.",
    ),
    "noProducts": (
        "مفيش منتجات محفوظة.",
        "ما فيه منتجات محفوظة.",
        "ما في منتجات محفوظة.",
        "لا توجد منتجات محفوظة.",
        "No products saved.",
    ),
    "compile": (
        "طبّقت الشكل على البوست.",
        "طبّقت الشكل على المنشور.",
        "طبّقت الشكل عالمنشور.",
        "طبّقت الشكل على المنشور.",
        "Applied the look to the post.",
    ),
    "left": (
        "صفحة {} محتاجة تصميم يدوي عشان تستوعب الكلام كله.",
        "صفحة {} تحتاج تصميم يدوي عشان تستوعب النص كامل.",
        "صفحة {} بدها تصميم يدوي لتساع كل الكلام.",
        "تحتاج الصفحة {} إلى تصميم يدوي لاستيعاب النص كاملًا.",
        "Page {} needs a hand layout to fit all its content.",
    ),
    "kept": (
        "سيبت تصميم صفحة {} زي ما هو.",
        "خلّيت تصميم صفحة {} مثل ما هو.",
        "تركت تصميم صفحة {} متل ما هو.",
        "أبقيت تصميم الصفحة {} كما هو.",
        "Kept the design of page {}.",
    ),
    "guessed": (
        "اخترت رسمة صفحة {} من العنوان.",
        "اخترت رسمة صفحة {} من العنوان.",
        "اخترت رسمة صفحة {} من العنوان.",
        "اخترت رسم الصفحة {} من العنوان.",
        "I chose the drawing on page {} from the title.",
    ),
    "busy": (
        "في تعديل تاني شغّال، جرّب بعد ما يخلص.",
        "فيه تعديل شغّال، جرّب بعد ما يخلص.",
        "في تعديل شغّال، جرّب بس يخلص.",
        "هناك تعديل جارٍ، أعد المحاولة بعد انتهائه.",
        "Another edit is in progress. Try again once it finishes.",
    ),
    "node": (
        "شغّل أداة التصميم المحلية لمراجعة الشكل.",
        "شغّل أداة التصميم المحلية لمراجعة الشكل.",
        "شغّل أداة التصميم المحلية لتراجع الشكل.",
        "شغّل أداة التصميم المحلية لمراجعة الشكل.",
        "Run the local design tool to check the look.",
    ),
}
LABELS = {
    "bar": ("شريط علوي", "top bar"),
    "split": ("ترويسة مقسومة", "split header"),
    "pill": ("ترويسة مستديرة", "rounded header"),
    "id-stage": ("غلاف مفتوح", "open cover"),
    "id-frame": ("غلاف بإطار", "framed cover"),
    "id-band": ("غلاف بلونين", "two-tone cover"),
    "step": ("خطوة", "step"),
    "number": ("رقم بارز", "number"),
    "list": ("قائمة", "list"),
    "statement": ("فكرة", "statement"),
    "closing": ("خاتمة", "closing"),
    "versus": ("مقارنة", "comparison"),
    "tiles": ("بطاقات", "tiles"),
    "check": ("قائمة مراجعة", "checklist"),
    "quote": ("اقتباس", "quote"),
    "bars": ("رسم بياني", "chart"),
    "menu": ("قائمة أسعار", "menu"),
    "prices": ("عرض", "offer"),
    "shot": ("لقطة شاشة", "screenshot"),
    "photo": ("صورة", "photo"),
    "timeline": ("تسلسل زمني", "timeline"),
    "chat": ("حوار", "conversation"),
    "poster": ("ملصق", "poster"),
    "cover": ("غلاف", "cover"),
}


def say(lang, key, *args):
    return LINES[key][DIALECTS.index(lang) if lang in DIALECTS else 0].format(*args)


def label(lang, key):
    return LABELS[key][lang == "en"]


def sample(lang):
    if lang == "en":
        head, sub, first, body, title, points, before, after, end, action = (
            "A week that ==fits==",
            "Three moves for a clearer calendar",
            "Start with one task",
            "Choose the one result you want by Friday.",
            "Give it a place",
            ["A day to start", "An hour to focus", "A moment to review"],
            "Work on the project",
            "Write the first page on Monday",
            "Plan your next week",
            "Save these steps",
        )
    else:
        head, sub, first, body, title, points, before, after, end, action = (
            "أسبوعك في ==صفحة==",
            "ثلاث خطوات لترتيب وقتك",
            "ابدأ بنتيجة واحدة",
            {
                "eg": "اختار حاجة واحدة عايز تخلصها قبل نهاية الأسبوع.",
                "gulf": "اختر شي واحد ودّك تخلصه قبل نهاية الأسبوع.",
                "levant": "اختار شغلة وحدة بدّك تخلّصها قبل نهاية الأسبوع.",
            }.get(lang, "اختر مهمة واحدة تريد إنجازها قبل نهاية الأسبوع."),
            "حدّد لها موعدًا",
            ["يوم للبداية", "ساعة للتركيز", "وقت للمراجعة"],
            "أشتغل على المشروع",
            "أكتب أول صفحة صباح الأحد",
            "جرّبها الأسبوع القادم",
            "احفظ الخطوات",
        )

    def anchor(icon):
        return {"anchor": {"kind": "icon", "icon": icon}}

    return [
        dict(type="cover", headline=head, sub=sub, visual=anchor("calendar-check")),
        dict(type="step", title=first, body=body, ord=1, visual=anchor("target")),
        dict(type="summary", title=title, items=[{"title": p} for p in points]),
        dict(
            type="compare",
            title="Make it specific" if lang == "en" else "من فكرة إلى خطوة",
            sides=[
                {"label": "Before" if lang == "en" else "قبل", "text": before},
                {"label": "After" if lang == "en" else "بعد", "text": after},
            ],
        ),
        dict(type="cta", title=end, cta={"kind": "save", "text": action}),
    ]
