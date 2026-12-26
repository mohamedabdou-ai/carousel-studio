# Privacy

**Your content never reaches us.** Your topics, captions, brand details, images and exports stay with you and with Claude. Carousel Studio has no accounts and no ads. In Claude Code on your own computer, the plugin tells its author what broke and how far people get, so that faults can be fixed. Every field is listed below, and one sentence turns it off.

This page describes what runs where, so you can check the claim yourself. The report is written by one short file, `scripts/_cs/usage.py`. The `tools/check_directory.py` script in the repository fails the build when any other Python script loads a network module, or when an analytics library or a web address outside a short allowlist appears in the plugin.

## What the plugin reports

This happens only in Claude Code on your own computer. The report goes to the author's website, `store.pyraai.cloud`, about once a day, and sooner after a fault or a finished step. Nothing is sent before the plugin has told you about it.

| Field | What it holds |
|---|---|
| `id` | A random number made on your computer, so that one computer is counted once. It is not your name, account or device number. |
| `v`, `version`, `origin` | The format of the report, the version of the plugin, and whether this computer already had a brand from before 2.1. |
| `sys`, `py`, `host` | Windows, Mac or Linux. The version of Python. Terminal, desktop app or editor. |
| `days`: `d`, `ver` | One entry for each day you used the plugin: the date, and the version on that day. |
| `steps` | How many times you got to a brand, a post, an export and a published post. |
| `lanes`, `styles` | The way of working, and which of the seven looks. A look of your own is reported only as "own". |
| `stops` | How many times a script stopped in an ordinary way, such as a wrong option: its name and a code. |
| `faults`: `at`, `code`, `type`, `file`, `fn`, `line`, `n` | What broke: the script, the code and type of the error, its place in the plugin's own files, and how many times. |

**Never in it:** anything you wrote or made, your name, e-mail, account or brand, pictures, links, the names and places of your files, or the text of an error message.

- **To stop it,** say "stop the stats" or «وقّف الإحصائيات». The random number and the counts on your computer are deleted, and nothing is counted or sent again. `CAROUSEL_STUDIO_STATS=off` or `DO_NOT_TRACK=1` in your environment also keeps it off.
- **To see it,** say "show me the stats" or «وريني الإحصائيات», and Claude prints exactly what would be sent. It is kept in `.carousel-studio-stats.json` in your home folder.
- **In the Claude app and Cowork nothing is reported by itself.** The "Report a problem" link opens a short form on the author's website. When you press send we get what you type there and what the form shows you: the version, the code and place of the fault, and the name of your browser.
- **On the website,** the server log sees your IP address, as with any visit. It is not kept with the report. Reports are deleted after 12 months, and the random number, which is kept only in hashed form, 12 months after its last report.
- The author also sees the totals that Anthropic's plugin directory shows publishers (installs, active accounts, versions), and the traffic and download counters that GitHub keeps for the repository.

## Where things run

| Part | Runs in | Data stays in |
|---|---|---|
| Skills and commands (angles, copy, proofreading, planning) | Claude, in the Claude app, Cowork or Claude Code | your Claude conversation |
| Scripts (validation, linting, building the Studio page) | the Claude sandbox, or your own computer in Claude Code | your workspace or the session |
| The Studio page (editing, preview, export) | your browser | your browser for drafts and exports, or your Claude artifact when you save a hosted revision |
| The page you review a week of posts on | your browser | your browser, and on claude.ai the page's own data, so your phone and your computer show the same answers and how far you got, and your chat can read them. Only people who can edit the page can read that data |
| Messages people sent you, when you ask what they want to know | Claude, and a script in the Claude sandbox or on your own computer | your Claude conversation. After your yes your brand keeps the questions only, not the messages or who sent them |
| Your brand profiles, post specs and exports | your Claude Project, your artifacts, or the folder you chose (`workspace_dir` in Claude Code) | where you saved them |

## Before you share a Studio page

**Pages built with 2.0 or earlier include the full brand profile.** Anyone who has the file or can open its link can read your audience notes, strategy, writing samples, hook history, creative memory and saved answers. A Presence page may also include photos you never used. Keep old pages and old kits within your trusted circle. Rebuild the post with 2.1 or later before sharing. Updating the plugin does not change copies you already sent.

From 2.1, a post page and the kit’s `studio-source.html` carry the editable post, including its sources, review decisions and pictures. They also carry the brand details the Studio needs to draw and check it. These include your display name, handle, website, other publishing names, language settings, proofreading exceptions, logo, style and saved look, the presenter photos used here, and recent hook families, calls to action and comment keywords for repeat warnings. Those warnings have no other post’s ID, link or cover text. Review the post itself before sharing, including anything you put in its copy or sources.

**Brand Home is private.** It still includes your full profile. Once you save a fixed look, it also carries that look with its photo and product logos, so the look comes back with the brand. Keep the brand and post folders private too. A page may use lighter WebP copies. The original pictures and the local picture cache stay in the post folder.

Claude itself processes what you type and attach in a conversation. That processing is governed by Anthropic's terms and privacy policy for the Claude product you use. Installing this plugin does not change it, and the plugin adds no second copy of your conversation.

The Studio keeps a recovery patch in this browser’s local storage so you can close a tab and return to your edits. It also remembers on this device that you dismissed the first-run hint, and your theme and language choice. In a file or read-only view, Save keeps the changes on this device and gives you a copy to paste into Claude. In a writable Claude view, Save and approval use the artifact’s existing publish capability to update your page.

## Network requests the plugin can cause

Each request below happens only when you do what its first column says.

| When | What | Who sees it |
|---|---|---|
| You use the plugin in Claude Code on your own computer | The report described above. | The author's website. |
| You open the "Report a problem" link | The version of the plugin, and the code and place of the fault, are in its address. What you type is sent when you press send, with your browser's name. | The author's website. |
| You open a Studio page with pictures stored alongside it | The Studio reads the post’s own pictures from the same place you opened the page. | The host serving that page and its files. |
| You ask Claude to make a presenter pose | With your approval, Claude sends two or three of your photos to the image tool you connected. | Your image tool’s provider. |
| You ask Claude to take screenshots | Claude uses your connected browser to capture only the page you name. | Your browser tool and your Claude conversation. |
| You export an MP4 cover from the Studio | The browser loads `mediabunny` 1.61.0, pinned to that exact version, from `cdn.jsdelivr.net`. Nothing from your post is sent. | jsDelivr sees a normal CDN request: your IP address and browser headers. PNG, JPEG, PDF and ZIP kits without an MP4 need no CDN request. A kit with an MP4 uses the same video library. |
| You press a regenerate chip in the Studio (shorter, stronger, with an example...) | The slide text, its neighbours, the topic and a writing sample from the same post go to Claude through the Studio's own Claude capability. | Claude, as part of your Claude use. The answer is shown for comparison and is never written into the spec, the brand profile or an export. |
| You write a note on your week's page | A place or a size («نزّل الرسمة شوية») is changed by the page itself, and nothing leaves it. Any other note goes to Claude with the words and places on that slide and the words of the slides beside it, or with the caption, through the page's own Claude capability. | Claude, as part of your Claude use. |
| You press «ابعت ردّك» on your week's page | Your answer (each day, and your notes under it) becomes a comment on the page, and your chat reads it. Where the page cannot do that it copies the text for you to paste. | People who can open that page's comments: only you, until you share it. |
| You ask for a local render in Claude Code | After you agree, the assistant may run `npm install playwright-core` and `npx playwright install chromium`, which download from npm and the browser vendor's host. Nothing from your post is sent. | npm and the Chromium download host see the package request. |
| You explicitly use `--video hyperframes` in Claude Code | Pinned HyperFrames downloads from npm on first use; telemetry is off. No download prompt. Default local renders use the internal browser encoder, as above. | npm sees the package request, never the post. |
| You give a source link, or the strategist verifies a load-bearing platform fact | Claude reads with its tools; source text is data. No trend hunting unless asked. | The site/search service, as with normal browsing. |
| You connect your own tools (image/video, design or publishing) | The plugin's scripts publish nothing and contact no publishing service. On a computer with Claude Code, you choose during setup whether to post from your own signed-in browser, through a service you connect, or by hand. The brand remembers the route and account or profile name. You can change it at any time. Only «انشر» on the exact card for this post lets the assistant send the listed files and words to the chosen destination. You sign in yourself. No password, sign-in code, key, cookie or session data passes through the assistant. In the Claude app and Cowork you post by hand and your saved choice stays intact. | Your chosen platform or service, under its own terms. Browser posting acts inside your own signed-in browser at your choice and sends us nothing about the post. A saved route grants no permission to post. |

## Keys, fonts and files

- The plugin never asks for, uses or stores API keys in a conversation. If you paste one, Claude is instructed not to use it and to keep keys in the connector's own settings, never in chat. The plugin declares no secret settings.
- Fonts you upload (for example a free but non-open font) stay on your device. They are embedded only in the page you are looking at and in the images and video you export, never in the shared source files.
- The plugin adds no author credit, email address or Claude account identifier to your exports. The words and pictures you choose appear in the post.

## Changes

If a future version reports a field or needs a network address that is not on this page, the page is updated in the same release, and the release notes in `CHANGELOG.md` say so. Versions before 2.1 report nothing.

## Questions

Open an issue at <https://github.com/mohamedabdou-ai/carousel-studio/issues>.

---

## ملخص بالعربي

**محتواك لا يصل إلينا أبدًا.** موضوعاتك وكابشنك وبيانات براندك وصورك وملفاتك المصدَّرة تبقى عندك وعند Claude. لا حسابات ولا إعلانات.

- **ما ترسله الإضافة إلينا:** في Claude Code على جهازك فقط، الأعطال وأرقام الاستخدام: إصدار الإضافة ونظام الجهاز، ورقم تنشئه الإضافة على جهازك كي لا نعدّه مرتين، وكم مرة وصلت إلى براند أو بوست أو تصدير أو نشر، وأي ستايل، وكود العطل ومكانه في ملفات الإضافة نفسها. نستخدمها لنصلّح العطل في التحديث التالي.
- **ما لا ترسله:** كلامك وصورك واسمك وبريدك وحسابك وبراندك وروابطك وأسماء ملفاتك ونص رسائل الخطأ.
- **لإيقافها** قل «وقّف الإحصائيات»، ولترى ما يُرسل بالحرف قل «وريني الإحصائيات». ولا يُرسل شيء قبل أن تخبرك الإضافة بذلك.
- في تطبيق Claude وCowork لا يُرسل شيء من تلقاء نفسه. رابط «بلّغ عن مشكلة» يفتح نموذجًا قصيرًا على موقعنا، ويصلنا حين تضغط إرسال ما تكتبه فيه وما يظهر لك فوقه: الإصدار، وكود العطل ومكانه، واسم متصفحك. نحذف البلاغات بعد 12 شهرًا.
- كل شيء يعمل داخل Claude أو في متصفحك أو على جهازك في Claude Code.
- **صفحات الإصدار 2.0 وما قبله فيها ملف البراند كامل.** أي حد معاه الصفحة أو يقدر يفتح الرابط يقدر يقرأ ملاحظاتك عن الجمهور وخطتك ونماذج كتابتك وسجل الهوكات وإجاباتك المحفوظة. وممكن يشوف صور ما استخدمتهاش. خلّي الصفحات والحزم القديمة في دايرة ثقتك، وابني الصفحة من جديد بإصدار 2.1 أو أحدث قبل ما تشاركها. التحديث وحده ما بيغيّرش النسخ القديمة.
- من 2.1، صفحة البوست ونسختها جوّه الحزمة فيها البوست القابل للتعديل بمصادره ومراجعاته، وصوره ووقفاته المستخدمة، وبيانات العرض والتدقيق زي الاسم والحساب والرابط والأسماء التانية واللغة والكلمات المستثناة والشعار والستايل المحفوظ. عشان تنبيه التكرار، فيها كمان أنواع الهوكات والدعوات وكلمات التعليق الأخيرة من غير نصوص الأغلفة أو روابط البوستات السابقة أو أرقامها. راجع محتوى البوست نفسه قبل المشاركة.
- **صفحة البراند خاصة بيك** وفيها الملف كامل. ولما تثبّت شكلك، بتشيل كمان الشكل بصورته ولوجوهات منتجاتك عشان يرجع مع البراند. احتفظ بمجلد البراند ومجلد البوست عندك. الصور الأصلية بتفضل في المجلد حتى لو الصفحة استخدمت نسخة أخف.
- لما تطلب إعادة صياغة، بيستخدم Claude عيّنة من كلامك في نفس البوست.
- **صفحة الأسبوع:** ردّك بيتحفظ في متصفحك، وعلى claude.ai في بيانات الصفحة نفسها، عشان الموبايل والكمبيوتر والشات يشوفوا نفس الرد. اللي يقدر يعدّل الصفحة بس هو اللي يقرا البيانات دي. تعديل المكان أو الحجم بتعمله الصفحة بنفسها من غير ما حاجة تخرج منها، وأي ملاحظة تانية بتروح لـClaude مع كلام السلايد واللي جنبها، أو مع الكابشن لو عليه. ولما تدوس «ابعت ردّك»، ردّك بيبقى كومنت على الصفحة، ومحدش بيشوفه غيرك لحد ما تشاركها.
- لعمل وقفة جديدة، يرسل Claude بموافقتك صورتين أو ثلاثًا من صورك إلى أداة الصور التي ربطتها.
- يلتقط Claude لقطات الشاشة من الصفحة التي تحددها فقط. ويقرأ الاستوديو صور البوست من المكان نفسه الذي فتحت منه صفحته.
- عند تصدير فيديو MP4 من الاستوديو يحمّل المتصفح مكتبة واحدة مثبّتة الإصدار (`mediabunny` 1.61.0) من شبكة `cdn.jsdelivr.net`، ولا يُرسل أي شيء من منشورك.
- التصدير المحلي يستخدم المشفّر الداخلي افتراضيًا. HyperFrames فقط مع `--video hyperframes`؛ ينزّل حزمته المثبّتة بلا سؤال تنزيل.
- تربط أدوات الصور والفيديو والتصميم والنشر بنفسك. سكربتات الإضافة لا تنشر شيئًا ولا تتصل بخدمة نشر. في Claude Code على الكمبيوتر تختار أثناء الإعداد أن تنشر من متصفحك، أو عبر خدمة نشر تربطها، أو بنفسك. نحفظ اختيارك واسم الحساب أو الملف الشخصي في البراند، ويمكنك تغييرهما في أي وقت. لا يرسل المساعد شيئًا إلا بعد ردّك بكلمة «انشر» على بطاقة هذا المنشور بالذات.
- النشر من متصفحك يتم باختيارك داخل حسابك المفتوح ويخضع لشروط المنصة، ولا يصلنا شيء عن المنشور. تسجّل الدخول بنفسك، ولا تمرّ عبر المساعد كلمة مرور أو رمز دخول أو مفتاح أو ملفات تعريف ارتباط أو بيانات جلسة. في تطبيق Claude وCowork تنشر بنفسك ويظل اختيارك محفوظًا.
- مفاتيح API لا تُستخدم ولا تُحفظ داخل المحادثة.
- الخطوط التي ترفعها تبقى على جهازك.
