import os, sys, csv, json, shutil, threading, time, webbrowser, urllib.parse, datetime as dt
for _stream in ("stdout", "stderr"):
    if getattr(sys, _stream) is None:
        setattr(sys, _stream, open(os.devnull, "w"))
from PySide6.QtCore import Qt, QTimer, Signal, QPropertyAnimation, QSize
from PySide6.QtGui import QPixmap, QIcon
from PySide6.QtWidgets import *
import core

P = os.path.join
PREFS = P(core.BASE, "prefs.json")
def load_json(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
def read_csv(name):
    path = P(core.BASE, name)
    return list(csv.reader(open(path, encoding="utf-8-sig"))) if os.path.exists(path) else []
def write_csv(name, rows):
    with open(P(core.BASE, name), "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)
def stamp():
    return dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
def open_file(path):
    if hasattr(os, "startfile"):
        os.startfile(path)

def style(dark):
    bg, card, ink, line = ("#0f1524", "#19223a", "#e8edfa", "#2c3858") if dark else ("#f4f6fb", "#ffffff", "#14203a", "#dbe1f0")
    return f"""* {{ font-family: "Segoe UI"; font-size: 14px; color: {ink}; }}
QMainWindow, QDialog, QScrollArea, QWidget#page {{ background: {bg}; }}
QScrollArea {{ border: 0; }}
QListWidget#nav {{ background: #254396; border: 0; padding: 8px; min-width: 190px; max-width: 190px; }}
QListWidget#nav::item {{ color: white; padding: 12px; border-radius: 10px; margin: 2px; }}
QListWidget#nav::item:selected {{ background: #179639; }}
QListWidget#nav::item:hover {{ background: #3557b5; }}
QGroupBox {{ background: {card}; border: 1px solid {line}; border-radius: 14px; margin-top: 16px; padding: 14px; font-weight: bold; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 14px; right: 14px; padding: 0 6px; }}
QLineEdit, QPlainTextEdit, QComboBox, QListWidget, QTableWidget, QHeaderView::section {{ background: {card}; border: 1px solid {line}; border-radius: 8px; padding: 6px; }}
QPushButton {{ background: #254396; color: white; border: 0; border-radius: 9px; padding: 10px 16px; font-weight: bold; }}
QPushButton:hover {{ background: #179639; }} QPushButton:disabled {{ background: #8b93a7; }}
QTabWidget::pane {{ border: 0; }}
QTabBar::tab {{ background: {card}; border: 1px solid {line}; border-radius: 8px; padding: 9px 18px; margin: 2px; }}
QTabBar::tab:selected {{ background: #254396; color: white; }}
QHeaderView::section {{ font-weight: bold; }}
QTableWidget {{ gridline-color: {line}; }}
QLabel#title {{ font-size: 24px; font-weight: bold; padding: 6px; border-bottom: 3px solid #179639; }}
QPushButton:pressed {{ background: #0e5a25; }}
QLabel#big {{ font-size: 34px; font-weight: bold; color: #179639; }}"""

class Main(QMainWindow):
    finished = Signal(object)

    def __init__(self):
        super().__init__()
        self.prefs = {"lang": "ar", "dark": False, "tg": False, **load_json(PREFS)}
        self.photos, self.posts, self.turn, self.script, self.busy = [], [], 0, "", False
        self.finished.connect(lambda f: f())
        for d in ("inbox", "done", "failed"):
            os.makedirs(P(core.BASE, d), exist_ok=True)
        core.start_ollama(); self.found = core.models()
        self.setWindowIcon(QIcon(P(core.BASE, "logos", "company.jpg")))
        self.resize(1150, 760)
        self.jobs = 0; self.progress = QProgressBar(); self.progress.setRange(0, 0); self.progress.setMaximumWidth(180)
        self.statusBar().addPermanentWidget(self.progress); self.progress.hide()
        self.build()
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(30000)
        self.reply_timer = QTimer(self); self.reply_timer.timeout.connect(self.auto_reply); self.reply_timer.start(600000)

    # ---------- helpers
    def t(self, ar, en):
        return ar if self.prefs["lang"] == "ar" else en
    def save_prefs(self):
        json.dump(self.prefs, open(PREFS, "w"))
    def say(self, message):
        self.statusBar().showMessage(message)
    def warn(self, message):
        QMessageBox.warning(self, "Janat Studio", message)
    def sure(self, message):
        return QMessageBox.question(self, "Janat Studio", message) == QMessageBox.Yes
    def cfg(self):
        c = load_json(core.CFG)
        if c.get("page") and c.get("token"):
            return c
        self.warn(self.t("حط معلومات فيسبوك بالإعدادات", "Add the Facebook details in Settings"))
    def run(self, work, done=lambda r: None, button=None):
        if button:
            button.setEnabled(False)
        self.say(self.t("دا يشتغل...", "Working..."))
        self.jobs += 1; self.progress.show()
        def job():
            try:
                result, error = work(), None
            except Exception as e:
                result, error = None, core.redact(str(e))
            def back():
                self.jobs -= 1; self.progress.setVisible(self.jobs > 0)
                if button:
                    button.setEnabled(True)
                if error:
                    self.busy = False; self.say(self.t("صار خطأ", "Error")); self.warn(error)
                else:
                    self.say(self.t("جاهز", "Ready")); done(result)
            self.finished.emit(back)
        threading.Thread(target=job, daemon=True).start()
    def group(self, layout, title):
        box = QGroupBox(title); inner = QVBoxLayout(box); layout.addWidget(box); return inner
    def button(self, layout, text, action):
        b = QPushButton(text); b.setCursor(Qt.PointingHandCursor)
        b.clicked.connect(lambda: action()); layout.addWidget(b); return b
    def field(self, layout, label, widget=None):
        layout.addWidget(QLabel(label)); w = widget or QLineEdit(); layout.addWidget(w); return w
    def combo(self, layout, label, items):
        c = self.field(layout, label, QComboBox()); c.addItems(items); return c
    def check(self, layout, text, on):
        c = QCheckBox(text); c.setChecked(on); layout.addWidget(c); return c

    def build(self):
        ar = self.prefs["lang"] == "ar"
        QApplication.instance().setLayoutDirection(Qt.RightToLeft if ar else Qt.LeftToRight)
        QApplication.instance().setStyleSheet(style(self.is_dark()))
        self.setWindowTitle(self.t("استوديو جنة الحارث", "Janat Al-Hareth Studio") + " — " + core.DEVELOPER)
        root = QWidget(); row = QHBoxLayout(root); row.setContentsMargins(0, 0, 0, 0)
        self.nav = QListWidget(objectName="nav"); self.pages = QStackedWidget()
        for icon, a, e, maker in (("🏠", "الرئيسية", "Home", self.home), ("✨", "منشور جديد", "New post", self.post), ("🎬", "الفيديو والصوت", "Video & voice", self.video),
                ("💬", "الرد التلقائي", "Auto reply", self.replies), ("📷", "التصوير", "Photography", self.shoot), ("📅", "المجدولة", "Scheduled", self.scheduled), ("🗂️", "مكتبتي", "Library", self.library), ("📄", "قوائم الأسعار", "Quotes", self.quotes), ("👥", "الزبائن", "Customers", self.customers), ("💰", "المبيعات", "Sales", self.sales),
                ("🤖", "المساعد", "Assistant", self.assistant), ("⚙️", "الإعدادات", "Settings", self.settings), ("❓", "الشرح", "Guide", self.guide)):
            page = QWidget(objectName="page"); lay = QVBoxLayout(page); lay.addWidget(QLabel(f"{icon}  {self.t(a, e)}", objectName="title")); maker(lay)
            boxes = [lay.itemAt(k).widget() for k in range(lay.count()) if isinstance(lay.itemAt(k).widget(), QGroupBox)]
            if len(boxes) > 1:
                tabs = QTabWidget()
                for box in boxes:
                    lay.removeWidget(box); title = box.title(); box.setTitle(""); holder = QWidget(objectName="page")
                    inner = QVBoxLayout(holder); inner.addWidget(box); inner.addStretch(); tabs.addTab(holder, title)
                lay.addWidget(tabs)
            lay.addStretch()
            area = QScrollArea(); area.setWidgetResizable(True); area.setWidget(page)
            self.pages.addWidget(area); self.nav.addItem(f"{icon}  {self.t(a, e)}")
        self.nav.currentRowChanged.connect(self.show_page)
        row.addWidget(self.nav); row.addWidget(self.pages); self.setCentralWidget(root)
        self.statusBar().addPermanentWidget(QLabel(core.DEVELOPER)) if not hasattr(self, "credit") else None
        if not hasattr(self, "credit"):
            switch = QPushButton("🌙 / ☀️"); switch.clicked.connect(lambda: self.toggle_theme()); self.statusBar().addPermanentWidget(switch)
        self.credit = True; self.nav.setCurrentRow(0)

    def show_page(self, i):
        self.pages.setCurrentIndex(i)
        if i == 0:
            counts = self.numbers()
            for label, n in zip(self.counters, counts):
                label.setText(str(n))
        page = self.pages.currentWidget()
        if i == 6:
            self.fill_library()
        if i == 5:
            self.log_list.clear(); self.log_list.addItems(sorted(self.log_lines()))
        effect = QGraphicsOpacityEffect(page); page.setGraphicsEffect(effect)
        self.anim = QPropertyAnimation(effect, b"opacity"); self.anim.setDuration(260)
        self.anim.setStartValue(0.1); self.anim.setEndValue(1.0)
        self.anim.finished.connect(lambda: page.setGraphicsEffect(None)); self.anim.start()

    # ---------- pages
    def home(self, lay):
        head = QLabel(); head.setPixmap(QPixmap(P(core.BASE, "logos", "company.jpg")).scaledToHeight(150, Qt.SmoothTransformation)); head.setAlignment(Qt.AlignCenter); lay.addWidget(head)
        cards = QHBoxLayout(); lay.addLayout(cards)
        log = P(core.BASE, "schedule_log.txt")
        counts = self.numbers()
        self.counters = []
        for n, a, e in zip(counts, ("منشورات مجدولة", "تصاميم", "صور تنتظر"), ("Scheduled", "Designs", "Waiting photos")):
            box = self.group(cards, self.t(a, e)); label = QLabel(str(n), objectName="big"); label.setAlignment(Qt.AlignCenter); box.addWidget(label); self.counters.append(label)
        g = self.group(lay, self.t("إجراءات سريعة", "Quick actions"))
        for a, e, i in (("✨ سوي منشور", "✨ New post", 1), ("📷 افحص صوري", "📷 Check photos", 4), ("📄 قائمة أسعار", "📄 New quote", 7), ("❓ شلون أشتغل", "❓ How to use", 12)):
            self.button(g, self.t(a, e), lambda i=i: self.nav.setCurrentRow(i))
        self.button(g, self.t("📊 أقوى المنشورات", "📊 Top posts"), self.report)

    def post(self, lay):
        cols = QHBoxLayout(); lay.addLayout(cols)
        a = self.group(cols, self.t("١. المنتج", "1. Product")); b = self.group(cols, self.t("٢. التصميم", "2. Design")); c = self.group(cols, self.t("٣. النشر", "3. Publish"))
        self.button(a, self.t("📷 اختار الصور", "📷 Choose photos"), self.pick)
        self.product = self.combo(a, self.t("المنتج", "Product"), core.PRODUCTS)
        brands = sorted(x[:-4] for x in os.listdir(P(core.BASE, "logos")) if x.endswith(".jpg") and x != "company.jpg")
        self.brand = self.combo(a, self.t("الماركة", "Brand"), [""] + brands)
        self.specs = self.field(a, self.t("المواصفات (كل وحدة بسطر)", "Specs (one per line)"), QPlainTextEdit()); self.specs.setMaximumHeight(100)
        self.badge = self.field(a, self.t("شارة العرض", "Offer badge"))
        self.button(a, self.t("🔍 اقرا الصورة بالذكاء", "🔍 Read photo with AI"), self.smart)
        self.size = self.combo(b, self.t("القياس", "Size"), list(core.SIZES)); self.theme = self.combo(b, self.t("لون الخلفية", "Background"), list(core.THEMES))
        self.nobg = self.check(b, self.t("إزالة الخلفية", "Remove background"), True); self.shadow = self.check(b, self.t("ظل", "Shadow"), True)
        self.adjust = []
        for x, y in (("الإضاءة", "Brightness"), ("التباين", "Contrast"), ("الحدة", "Sharpness")):
            s = self.field(b, self.t(x, y), QSlider(Qt.Horizontal)); s.setRange(50, 180); s.setValue(100); self.adjust.append(s)
        self.button(b, self.t("↻ تدوير", "↻ Rotate"), lambda: (setattr(self, "turn", (self.turn + 90) % 360), self.say(f"{self.turn}°")))
        self.make = self.button(b, self.t("⚡ سوي المنشور", "⚡ Create"), self.create)
        self.preview = QLabel(); self.preview.setAlignment(Qt.AlignCenter); b.addWidget(self.preview)
        self.cap = self.field(c, self.t("النص (راجعه)", "Caption (review)"), QPlainTextEdit())
        self.tone = self.combo(c, self.t("أسلوب النص", "Tone"), [self.t("حماسي", "Energetic"), self.t("رسمي", "Formal"), self.t("قصير", "Short")])
        self.button(c, self.t("✨ أعد كتابة النص بالذكاء", "✨ Rewrite with AI"), self.rewrite)
        self.kind = self.combo(c, self.t("النوع", "Type"), [self.t("فيديو", "Video"), self.t("صورة", "Image")])
        self.when = self.field(c, self.t("الموعد", "Date and time")); self.when.setText(f"{core.free_slot():%Y-%m-%d %H:%M}")
        self.button(c, self.t("📅 جدولة فيسبوك", "📅 Schedule on Facebook"), self.schedule)
        self.button(c, self.t("🚀 انشر هسه", "🚀 Publish now"), self.now)
        self.button(c, self.t("✈️ تيليگرام", "✈️ Telegram"), self.telegram)
        self.button(c, self.t("🎵 تيك توك", "🎵 TikTok"), self.tiktok)
        for column in (a, b, c):
            column.addStretch()

    def video(self, lay):
        g = self.group(lay, self.t("🎬 مونتاج ريلز من منشوراتك", "🎬 Reel from your posts"))
        self.outro = self.check(g, self.t("ختام بمعلومات الشركة", "End with a contact card"), True)
        self.button(g, self.t("سوي المونتاج (مع موسيقى اختيارية)", "Build reel (optional music)"), self.reel)
        sc = self.group(lay, self.t("📝 كاتب السيناريو", "📝 Script writer"))
        self.sc_topic = self.field(sc, self.t("المنتج أو الفكرة", "Product or idea"))
        self.sc_len = self.combo(sc, self.t("المدة بالثواني", "Seconds"), ["15", "30", "60"])
        self.sc_text = QPlainTextEdit(); self.sc_text.setMinimumHeight(180)
        self.button(sc, self.t("اكتب السيناريو", "Write script"), self.scenario)
        sc.addWidget(self.sc_text)
        self.button(sc, self.t("💾 احفظ السيناريو", "💾 Save script"), self.save_scenario)
        v = self.group(lay, self.t("🎙️ فكرة ← نص ← صوت عراقي", "🎙️ Idea → script → Iraqi voice"))
        self.thought = self.field(v, self.t("فكرتك", "Your idea"))
        self.voicetext = self.field(v, self.t("نص التعليق", "Voice script"), QPlainTextEdit())
        self.voice = self.combo(v, self.t("الصوت للفيديو", "Video voice"), [self.t("بدون", "None"), "ar-IQ-BasselNeural", "ar-IQ-RanaNeural"])
        self.speed = self.field(v, self.t("السرعة", "Speed"), QSlider(Qt.Horizontal)); self.speed.setRange(-30, 30)
        for a, e, f in (("✍️ ولّد النص من الفكرة", "✍️ Write from idea", self.idea), ("🔊 ولّد MP3", "🔊 Make MP3", self.mp3), ("💾 احفظ النص فقط", "💾 Save text only", self.txt)):
            self.button(v, self.t(a, e), f)

    def replies(self, lay):
        g = self.group(lay, self.t("💬 تعليقات فيسبوك غير المجاوبة", "💬 Unanswered Facebook comments"))
        self.auto_r = self.check(g, self.t("رد تلقائي كل 10 دقايق على أسئلة السعر والعنوان والرقم فقط", "Auto reply every 10 min (price, address, phone only)"), self.prefs.get("reply", False))
        self.auto_r.toggled.connect(self.toggle_reply)
        self.button(g, self.t("جيب التعليقات", "Load comments"), self.load_comments)
        self.comments = QListWidget(); self.comments.setMinimumHeight(220); g.addWidget(self.comments)
        self.answer = self.field(g, self.t("الرد", "Reply"), QPlainTextEdit())
        self.comments.currentItemChanged.connect(lambda item, _: item and self.answer.setPlainText(core.rule_reply(item.text()) or ""))
        self.button(g, self.t("🤖 اقترح رد ذكي", "🤖 Suggest with AI"), self.suggest)
        self.button(g, self.t("إرسال الرد", "Send reply"), self.send_reply)

    def shoot(self, lay):
        g = self.group(lay, self.t("📷 فحص الصور وتحسينها", "📷 Check and enhance photos"))
        self.shots = QListWidget(); self.shots.setMinimumHeight(220)
        self.button(g, self.t("اختار الصور وافحصها", "Choose and check"), self.check_photos)
        g.addWidget(self.shots)
        self.button(g, self.t("✨ حسّنها وحولها لمنشور جديد", "✨ Enhance and use in a post"), self.enhance)
        tips = self.group(lay, self.t("دليل التصوير", "Shooting guide"))
        for ar, en in (("خلفية بيضاء مطفية بدون خطوط", "Plain matte white background"), ("ضوءين من الجهتين أو شمس بالظل، بدون فلاش", "Two side lights or open shade, no flash"),
                       ("٤ لقطات: أمام، جانب، زاوية 45، لوحة المواصفات", "4 shots: front, side, 45°, nameplate"), ("امسح العدسة وثبت الموبايل ولا تستعمل الزوم", "Clean the lens, steady phone, no zoom")):
            tips.addWidget(QLabel("✔ " + self.t(ar, en)))

    def scheduled(self, lay):
        g = self.group(lay, self.t("📅 المنشورات المجدولة من هذا البرنامج", "📅 Posts scheduled by this app"))
        self.log_list = QListWidget(); self.log_list.setMinimumHeight(180); g.addWidget(self.log_list)
        f = self.group(lay, self.t("على صفحة فيسبوك هسه", "On the Facebook page now"))
        self.fb_list = QListWidget(); self.fb_list.setMinimumHeight(220)
        self.button(f, self.t("🔄 جيب المجدول", "🔄 Load scheduled"), self.load_scheduled)
        f.addWidget(self.fb_list)
        self.button(f, self.t("🗑️ إلغاء المنشور المحدد", "🗑️ Cancel selected"), self.cancel_scheduled)

    def library(self, lay):
        g = self.group(lay, self.t("🗂️ كل تصاميمك", "🗂️ All your designs"))
        self.gallery = QListWidget(); self.gallery.setViewMode(QListWidget.IconMode); self.gallery.setIconSize(QSize(150, 220))
        self.gallery.setResizeMode(QListWidget.Adjust); self.gallery.setSelectionMode(QListWidget.ExtendedSelection); self.gallery.setMinimumHeight(440)
        g.addWidget(self.gallery)
        for ar, en, action in (("♻️ استعمل المحدد للنشر", "♻️ Use selected", self.reuse), ("👁️ افتح", "👁️ Open", self.open_design), ("🗑️ احذف", "🗑️ Delete", self.delete_design)):
            self.button(g, self.t(ar, en), action)

    def quotes(self, lay):
        self.qtabs = QTabWidget(); lay.addWidget(self.qtabs)
        def tab(ar, en):
            holder = QWidget(objectName="page"); inner = QVBoxLayout(holder); self.qtabs.addTab(holder, self.t(ar, en)); return inner
        def side(parent, label, widget=None):
            column = QVBoxLayout(); parent.addLayout(column); return self.field(column, label, widget)
        new, store, old = tab("🧾 قائمة جديدة", "🧾 New list"), tab("📦 المنتجات", "📦 Products"), tab("🗂️ المحفوظة", "🗂️ Saved")
        head = self.group(new, self.t("١. الزبون", "1. Customer")); row = QHBoxLayout(); head.addLayout(row)
        self.who = side(row, self.t("اسم الزبون", "Customer name")); self.phone = side(row, self.t("الهاتف", "Phone"))
        self.number = side(row, self.t("رقم القائمة", "List number")); self.number.setText(str(core.next_list_number(read_csv("quotes.csv"))))
        self.date = side(row, self.t("التاريخ", "Date")); self.date.setText(str(dt.date.today()))
        body = self.group(new, self.t("٢. المواد", "2. Items"))
        pick = QHBoxLayout(); body.addLayout(pick)
        self.choose = QComboBox(); pick.addWidget(self.choose, 1)
        self.button(pick, self.t("➕ من المنتجات", "➕ From products"), self.add_item)
        self.button(pick, self.t("➕ سطر فارغ", "➕ Empty row"), lambda: self.add_line(["", "", "1", ""]))
        self.button(pick, self.t("➖ احذف السطر", "➖ Remove row"), self.remove_line)
        self.items = QTableWidget(0, 4); self.items.setMinimumHeight(230); body.addWidget(self.items)
        self.items.setHorizontalHeaderLabels([self.t("المادة", "Item"), self.t("المواصفات", "Specs"), self.t("العدد", "Qty"), self.t("سعر الوحدة", "Unit price")])
        self.items.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        money_box = self.group(new, self.t("٣. الحساب", "3. Totals")); row = QHBoxLayout(); money_box.addLayout(row)
        self.currency = side(row, self.t("العملة", "Currency"), QComboBox())
        for code, name in core.CURRENCIES.items():
            self.currency.addItem(name, code)
        self.discount = side(row, self.t("الخصم", "Discount")); self.rate = side(row, self.t("سعر الدولار بالدينار (اختياري)", "IQD per USD (optional)"))
        self.notes = self.field(money_box, self.t("ملاحظات", "Notes"))
        self.total_label = QLabel(objectName="big"); self.total_label.setAlignment(Qt.AlignCenter); money_box.addWidget(self.total_label)
        row = QHBoxLayout(); money_box.addLayout(row)
        self.button(row, "📕 PDF", lambda: self.document("pdf")); self.button(row, "📘 Word", lambda: self.document("docx"))
        self.button(row, self.t("واتساب الزبون", "WhatsApp"), lambda: self.whatsapp(self.phone.text(), "") if any(ch.isdigit() for ch in self.phone.text()) else self.warn(self.t("اكتب رقم الزبون", "Enter the phone")))
        self.button(row, self.t("🆕 قائمة جديدة", "🆕 Clear"), self.new_list)
        self.button(money_box, self.t("✅ سجل هاي القائمة كمبيعة", "✅ Record this list as a sale"), self.sell_list)
        g = self.group(store, self.t("منتج محفوظ", "Saved product"))
        self.item = self.field(g, self.t("المنتج", "Product"), QComboBox()); self.item.setEditable(True)
        self.ispecs = self.field(g, self.t("المواصفات", "Specs")); self.price = self.field(g, self.t("السعر", "Price"))
        self.icur = self.field(g, self.t("العملة", "Currency"), QComboBox())
        for code, name in core.CURRENCIES.items():
            self.icur.addItem(name, code)
        self.item.activated.connect(lambda _: self.load_product())
        for x, y, f in (("💾 حفظ المنتج", "💾 Save product", self.save_item), ("دليل المنتجات PDF", "Catalog PDF", lambda: self.document("catalog")), ("بطاقة مواصفات PDF", "Spec sheet PDF", lambda: self.document("sheet"))):
            self.button(g, self.t(x, y), f)
        h = self.group(old, self.t("القوائم المحفوظة (دوس مرتين للفتح)", "Saved lists (double click to open)"))
        self.search = self.field(h, self.t("ابحث باسم الزبون حتى تطلع كل قوائمه", "Search by customer name"))
        self.search.textChanged.connect(lambda _: self.fill_saved())
        self.saved_total = QLabel(); h.addWidget(self.saved_total)
        self.saved = QListWidget(); self.saved.setMinimumHeight(360); h.addWidget(self.saved)
        self.saved.itemDoubleClicked.connect(lambda item: open_file(item.data(Qt.UserRole)))
        self.items.itemChanged.connect(lambda _: self.update_total())
        self.currency.currentIndexChanged.connect(lambda _: self.update_total())
        self.discount.textChanged.connect(lambda _: self.update_total())
        self.fill_saved(); self.fill_products(); self.add_line(["", "", "1", ""]); self.update_total()

    def products(self):
        return {r[0]: (r + ["IQD"])[:4] for r in read_csv("products.csv") if len(r) >= 3}
    def fill_products(self):
        names = list(self.products())
        for box in (self.choose, self.item):
            current = box.currentText(); box.clear(); box.addItems(names); box.setCurrentText(current)
    def load_product(self):
        row = self.products().get(self.item.currentText())
        if row:
            self.ispecs.setText(row[1]); self.price.setText(row[2]); self.icur.setCurrentIndex(self.icur.findData(row[3]))
    def line(self, r):
        return [self.items.item(r, c).text().strip() if self.items.item(r, c) else "" for c in range(4)]
    def add_line(self, values):
        r = self.items.rowCount(); self.items.insertRow(r)
        for c, v in enumerate(values):
            self.items.setItem(r, c, QTableWidgetItem(v))
    def remove_line(self):
        r = self.items.currentRow()
        if r < 0:
            return self.warn(self.t("اختار سطر", "Select a row"))
        self.items.removeRow(r); self.update_total()
    def filled_lines(self):
        return [v for v in (self.line(r) for r in range(self.items.rowCount())) if v[0] or v[3]]
    def update_total(self):
        total = 0
        try:
            for v in self.filled_lines():
                total += int(v[2] or 0) * float(v[3].replace(",", "") or 0)
            total -= float(self.discount.text().replace(",", "") or 0)
            self.total_label.setText(f"{core.money(total)} {self.currency.currentText()}")
        except ValueError:
            self.total_label.setText(self.t("أكو رقم مو صحيح", "Invalid number"))
    def new_list(self):
        if self.filled_lines() and not self.sure(self.t("أمسح القائمة الحالية؟", "Clear the current list?")):
            return
        for w in (self.who, self.phone, self.discount, self.notes):
            w.clear()
        self.items.setRowCount(0); self.add_line(["", "", "1", ""]); self.update_total()
        self.number.setText(str(core.next_list_number(read_csv("quotes.csv")))); self.date.setText(str(dt.date.today()))
        self.say(self.t("قائمة فارغة", "New list"))

    def customers(self, lay):
        g = self.group(lay, self.t("👥 الزبائن والمتابعة", "👥 Customers and follow-up"))
        self.table = QTableWidget(0, 4); self.table.setMinimumHeight(380); g.addWidget(self.table)
        self.table.setHorizontalHeaderLabels([self.t("الاسم", "Name"), self.t("الهاتف", "Phone"), self.t("الطلب", "Request"), self.t("الحالة", "Status")])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for row in read_csv("customers.csv"):
            self.add_row(row)
        self.button(g, self.t("➕ زبون", "➕ Add"), lambda: self.add_row(["", "", "", ""]))
        self.button(g, self.t("💾 حفظ", "💾 Save"), lambda: (write_csv("customers.csv", [[self.cell(r, c) for c in range(4)] for r in range(self.table.rowCount())]), self.say(self.t("انحفظ", "Saved"))))
        self.button(g, self.t("متابعة واتساب", "Follow up"), self.follow)
        self.button(g, self.t("📄 كل قوائم هذا الزبون", "📄 All lists of this customer"), self.customer_lists)

    def sales(self, lay):
        g = self.group(lay, self.t("🧾 سجل المبيعات", "🧾 Sales"))
        row = QHBoxLayout(); g.addLayout(row)
        def cell(label, widget):
            column = QVBoxLayout(); row.addLayout(column); return self.field(column, label, widget)
        self.s_who = cell(self.t("الزبون", "Customer"), QLineEdit()); self.s_sum = cell(self.t("المبلغ", "Amount"), QLineEdit())
        self.s_cur = cell(self.t("العملة", "Currency"), QComboBox())
        for code, name in core.CURRENCIES.items():
            self.s_cur.addItem(name, code)
        self.button(g, self.t("➕ ضيف مبيعة", "➕ Add sale"), self.add_sale_manual)
        self.s_find = self.field(g, self.t("فلتر: اسم الزبون أو الشهر مثل 2026-12", "Filter: customer or month like 2026-12"))
        self.s_table = QTableWidget(0, 6); self.s_table.setMinimumHeight(300); g.addWidget(self.s_table)
        self.s_table.setHorizontalHeaderLabels(self.sale_headers()); self.s_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.s_table.setEditTriggers(QTableWidget.NoEditTriggers); self.s_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.s_total = QLabel(objectName="big"); self.s_total.setAlignment(Qt.AlignCenter); g.addWidget(self.s_total)
        self.button(g, self.t("🗑️ احذف المبيعة المحددة", "🗑️ Delete selected sale"), self.delete_sale)
        x = self.group(lay, self.t("📤 تصدير", "📤 Export"))
        for ar, en, kind in (("المبيعات", "Sales", "sales"), ("الزبائن", "Customers", "customers"), ("المنتجات", "Products", "products"), ("قوائم الأسعار", "Price lists", "quotes")):
            self.button(x, self.t(f"تصدير {ar} (Excel أو CSV)", f"Export {en} (Excel or CSV)"), lambda kind=kind: self.export(kind))
        self.s_find.textChanged.connect(lambda _: self.fill_sales())
        self.fill_sales()

    def sale_headers(self):
        return [self.t(a, e) for a, e in (("الرقم", "No."), ("التاريخ", "Date"), ("الزبون", "Customer"), ("القائمة", "List"), ("المبلغ", "Amount"), ("العملة", "Currency"))]
    def shown_sales(self):
        want = self.s_find.text().strip()
        return [r for r in read_csv("sales.csv") if len(r) == 6 and (want in r[2] or r[1].startswith(want))]
    def fill_sales(self):
        rows = self.shown_sales(); self.s_table.setRowCount(0)
        for values in reversed(rows):
            i = self.s_table.rowCount(); self.s_table.insertRow(i)
            shown = values[:4] + [core.money(values[4]), core.CURRENCIES[values[5]]]
            for col, v in enumerate(shown):
                self.s_table.setItem(i, col, QTableWidgetItem(v))
        t = core.sales_totals(rows)
        self.s_total.setText(f"{core.money(t['IQD'])} د.ع   |   {core.money(t['USD'])} $")
    def add_sale(self, customer, amount, currency, list_no=""):
        rows = read_csv("sales.csv")
        if list_no and any(r[3] == list_no for r in rows if len(r) == 6):
            return self.warn(self.t("هاي القائمة مسجلة مبيعة من قبل", "This list is already recorded"))
        number = core.next_list_number(rows)
        write_csv("sales.csv", rows + [[number, str(dt.date.today()), customer, list_no, amount, currency]])
        self.fill_sales(); self.say(self.t(f"انسجلت المبيعة {number}", f"Sale {number} recorded"))
    def add_sale_manual(self):
        try:
            amount = float(self.s_sum.text().replace(",", ""))
        except ValueError:
            amount = 0
        if not self.s_who.text().strip() or not 0 < amount < float("inf"):
            return self.warn(self.t("اكتب اسم الزبون ومبلغ صحيح", "Enter the customer and a valid amount"))
        self.add_sale(self.s_who.text().strip(), amount, self.s_cur.currentData())
        self.s_who.clear(); self.s_sum.clear()
    def sell_list(self):
        try:
            rows = core.parse_items("\n".join("|".join(x.replace("|", "/") for x in v) for v in self.filled_lines()))
            amount = sum(n * p for _, _, n, p in rows) - float(self.discount.text().replace(",", "") or 0)
        except ValueError:
            amount = 0
        name, number = self.who.text().strip(), self.number.text().strip()
        if not name or not number or not 0 < amount < float("inf"):
            return self.warn(self.t("القائمة تحتاج اسم زبون ومواد بأسعار صحيحة", "The list needs a customer and valid items"))
        if self.sure(self.t(f"أسجل {core.money(amount)} {self.currency.currentText()} كمبيعة؟", "Record this as a sale?")):
            self.add_sale(name, amount, self.currency.currentData(), number)
    def delete_sale(self):
        r = self.s_table.currentRow()
        if r < 0:
            return self.warn(self.t("اختار مبيعة", "Select a sale"))
        number = self.s_table.item(r, 0).text()
        if self.sure(self.t(f"أحذف المبيعة {number}؟", f"Delete sale {number}?")):
            write_csv("sales.csv", [x for x in read_csv("sales.csv") if x and x[0] != number]); self.fill_sales()
    def export(self, kind):
        heads = {"sales": self.sale_headers(), "customers": ["الاسم", "الهاتف", "الطلب", "الحالة"], "products": ["المنتج", "المواصفات", "السعر", "العملة"],
                 "quotes": ["رقم القائمة", "الزبون", "الهاتف", "المبلغ", "الملف", "التاريخ", "العملة"]}[kind]
        rows = self.shown_sales() if kind == "sales" else read_csv(kind + ".csv")
        if not rows:
            return self.warn(self.t("ماكو بيانات للتصدير", "Nothing to export"))
        path, _ = QFileDialog.getSaveFileName(self, "", f"{kind}_{dt.date.today()}.xlsx", "Excel (*.xlsx);;CSV (*.csv)")
        if path:
            def done(n):
                self.say(self.t(f"انصدر {n} سطر", f"Exported {n} rows")); open_file(path)
            self.run(lambda: core.export_table(path, kind, heads, rows), done)

    def assistant(self, lay):
        g = self.group(lay, self.t("🤖 المساعد الذكي", "🤖 Assistant"))
        self.question = self.field(g, self.t("اكتب طلبك", "Your request"), QPlainTextEdit())
        self.reply_box = QPlainTextEdit()
        for x, y, task in (("رد على زبون", "Customer reply", "اكتب رد مهذب"), ("خطة أسبوع", "Week plan", "اقترح 3 منشورات"), ("حملة 7 أيام", "7-day campaign", "اكتب خطة ترويج 7 أيام"), ("إعلان ممول", "Paid ad", "اقترح إعلان فيسبوك هدفه رسائل واتساب"), ("سيناريو فيديو", "Video script", "اكتب سيناريو 20 ثانية")):
            self.button(g, self.t(x, y), lambda task=task: self.ai(f"{task} باللهجة العراقية لشركة {core.SLOGAN}. لا تخترع أسعار أو مواصفات.\n{self.question.toPlainText()}", self.reply_box.setPlainText))
        self.reply_box.setMinimumHeight(260); g.addWidget(self.reply_box)
        self.button(g, self.t("▶️ نفذ طلبي", "▶️ Run my request"), lambda: self.ai(f"أنت مساعد تسويق لشركة {core.SLOGAN}. لا تخترع أسعار. {self.question.toPlainText()}", self.reply_box.setPlainText))

    def settings(self, lay):
        g = self.group(lay, self.t("المظهر واللغة", "Appearance"))
        lang = self.combo(g, "Language / اللغة", ["العربية", "English"]); lang.setCurrentIndex(self.prefs["lang"] == "en")
        dark = self.check(g, self.t("الوضع الليلي 🌙", "Dark mode 🌙"), self.prefs["dark"])
        clock = self.check(g, self.t("تلقائي حسب الوقت (ليلي من 6 المسا)", "Follow the clock (dark after 6 pm)"), self.prefs.get("clock", False))
        clock.toggled.connect(lambda on: (self.prefs.update(clock=on), self.save_prefs()))
        self.button(g, self.t("تطبيق", "Apply"), lambda: self.apply(lang.currentIndex(), dark.isChecked()))
        ai = self.group(lay, self.t("الذكاء الاصطناعي", "AI"))
        self.model = self.combo(ai, self.t("الموديل", "Model"), self.found + [self.t("بدون", "None")]); self.model.setCurrentText(self.prefs.get("model") if self.prefs.get("model") in self.found else core.best_model(self.found))
        self.model.textActivated.connect(lambda m: (self.prefs.update(model=m), self.save_prefs()))
        self.button(ai, self.t("🧪 جرب الذكاء", "🧪 Test AI"), lambda: self.ai("گول: هلا، أني شغال. بس هاي الجملة.", lambda r: QMessageBox.information(self, "AI", r)))
        pull = self.field(ai, self.t("نزّل موديل Ollama", "Download Ollama model"), QComboBox()); pull.setEditable(True); pull.addItems(core.OLLAMA_CHOICES)
        self.button(ai, self.t("⬇️ نزّل", "⬇️ Download"), lambda: self.pull(pull.currentText()))
        d = self.group(lay, self.t("🩺 فحص النظام", "🩺 System check"))
        self.report_box = QPlainTextEdit(); self.report_box.setReadOnly(True); self.report_box.setMinimumHeight(150)
        self.button(d, self.t("افحص كلشي", "Check everything"), lambda: self.run(core.diagnose, self.report_box.setPlainText))
        d.addWidget(self.report_box)
        self.button(d, self.t("📋 انسخ النتيجة", "📋 Copy result"), lambda: (QApplication.clipboard().setText(self.report_box.toPlainText()), self.say(self.t("انتسخ", "Copied") if self.report_box.toPlainText() else self.t("افحص أول", "Run the check first"))))
        k = self.group(lay, self.t("🔑 المفاتيح (مجانية ضمن حدود)", "🔑 API keys (free tiers have limits)"))
        old = load_json(core.CFG); flat = {**old, **old.get("keys", {})}; boxes = {}
        for name in ["page", "token", "tg_token", "tg_chat"] + [n for n in core.CLOUD if n != "custom"] + ["custom_url", "custom"]:
            boxes[name] = self.field(k, {"page": "Facebook Page ID", "token": "Facebook Page Token", "tg_token": "Telegram Bot Token", "tg_chat": "Telegram @channel"}.get(name, name + " API key") if name != "custom_url" else self.t("رابط مزود إضافي (متوافق OpenAI)", "Extra provider URL (OpenAI compatible)"))
            boxes[name].setText(flat.get(name, ""))
            if name not in ("page", "tg_chat", "custom_url"):
                boxes[name].setEchoMode(QLineEdit.Password)
        self.button(k, self.t("💾 حفظ المفاتيح", "💾 Save keys"), lambda: self.save_keys({n: b.text().strip() for n, b in boxes.items()}))
        self.button(k, self.t("فحص فيسبوك", "Test Facebook"), self.test_fb)
        self.button(k, self.t("فحص المزودين", "Test providers"), self.test_providers)
        s = self.group(lay, self.t("💾 نسخة احتياطية", "💾 Backup"))
        self.button(s, self.t("احفظ نسخة من شغلي", "Back up my work"), self.backup)
        a = self.group(lay, self.t("التلقائي", "Automation"))
        self.auto = self.check(a, self.t("تلقائي كامل: صور مجلد inbox تنجدول بدون مراجعة", "Full auto: inbox photos are scheduled without review"), os.path.exists(core.FLAG))
        self.auto.clicked.connect(self.toggle_auto)
        self.tg = self.check(a, self.t("انشر على تيليگرام هم", "Also post to Telegram"), self.prefs["tg"])
        self.tg.toggled.connect(lambda v: (self.prefs.update(tg=v), self.save_prefs()))
        self.button(a, self.t("تشغيل ويه ويندوز (تشغيل/إلغاء)", "Start with Windows (on/off)"), self.startup)

    def guide(self, lay):
        g = self.group(lay, self.t("❓ الشرح", "❓ Guide"))
        text = QTextBrowser(); text.setMinimumHeight(520); text.setOpenExternalLinks(True); g.addWidget(text)
        text.setHtml(open(P(core.BASE, "guide.html"), encoding="utf-8").read())

    # ---------- actions
    def apply(self, lang, dark):
        self.prefs.update(lang="en" if lang else "ar", dark=dark); self.save_prefs(); self.build()
    def pick(self):
        files, _ = QFileDialog.getOpenFileNames(self, "", "", "Images (*.jpg *.jpeg *.png *.webp)")
        if files:
            self.photos = files; self.say(f"{len(files)} 📷")
    def ai(self, prompt, done):
        model = self.model.currentText()
        if model not in self.found:
            self.nav.setCurrentRow(11)
            return self.warn(self.t("ماكو موديل ذكاء شغال. حط مفتاح Gemini المجاني هنا بالإعدادات ودوس حفظ، أو نصب Ollama ونزّل gemma3:4b.",
                                    "No AI model yet. Add a free Gemini key in Settings, or install Ollama and download gemma3:4b."))
        self.run(lambda: core.ask(model, prompt), done)
    def chosen_voice(self):
        return self.voice.currentText() if self.voice.currentIndex() else ""
    def smart(self):
        model = self.model.currentText()
        if not self.photos or model not in self.found:
            return self.warn(self.t("اختار صورة وموديل", "Choose a photo and a model"))
        path = self.photos[0]
        self.run(lambda: core.read_photo(model, path), lambda r: (self.product.setCurrentText(r[0]) if r[0] else None, self.specs.setPlainText(r[1])))
    def create(self):
        if not self.photos:
            return self.warn(self.t("اختار صورة", "Choose a photo"))
        args = (self.product.currentText(), self.brand.currentText(), self.specs.toPlainText().strip())
        look = (core.SIZES[self.size.currentText()], self.theme.currentText(), self.shadow.isChecked(), self.badge.text().strip())
        edit = (self.nobg.isChecked(), self.turn, *[s.value() / 100 for s in self.adjust])
        photos, voice, script = list(self.photos), self.chosen_voice(), self.voicetext.toPlainText().strip()
        model = self.model.currentText() if self.model.currentText() in self.found else ""
        def work():
            made = []
            for photo in photos:
                name = P(core.OUT, stamp())
                core.compose(core.cutout(photo, *edit)[0], *args, *look).save(name + ".png")
                if voice:
                    core.add_voice(name + ".png", name + ".mp4", script or f"{args[0]}. {args[2]}. شركة جنة الحارث", voice)
                else:
                    core.make_video(name + ".png", name + ".mp4")
                made.append(name)
            text = core.caption(*args, model=model)
            for name in made:
                open(name + ".txt", "w", encoding="utf-8").write(text)
            return made, text
        def done(r):
            self.posts, caption = r
            self.cap.setPlainText(caption)
            self.preview.setPixmap(QPixmap(self.posts[-1] + ".png").scaled(260, 340, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.run(work, done, self.make)
    def queue(self):
        if not self.posts:
            return self.warn(self.t("سوي منشور أول", "Create a post first"))
        return list(self.posts), ".mp4" if self.kind.currentIndex() == 0 else ".png", self.cap.toPlainText().strip()
    def schedule(self):
        q = self.queue(); c = q and self.cfg()
        if not c:
            return
        try:
            when = dt.datetime.strptime(self.when.text().strip(), "%Y-%m-%d %H:%M")
        except ValueError:
            return self.warn("2026-12-14 20:00")
        if not self.sure(self.t(f"أجدول {len(q[0])}؟", f"Schedule {len(q[0])}?")):
            return
        def work():
            slot = when
            for name in q[0]:
                pid = core.fb_schedule(c, name + q[1], q[2], slot)
                self.posts.remove(name)
                with open(P(core.BASE, "schedule_log.txt"), "a", encoding="utf-8") as log:
                    log.write(f"{slot:%Y-%m-%d %H:%M}  {os.path.basename(name)}{q[1]}  {pid}\n")
                slot = core.next_slot(slot)
            return slot
        self.run(work, lambda slot: self.when.setText(f"{slot:%Y-%m-%d %H:%M}"))
    def now(self):
        q = self.queue(); c = q and self.cfg()
        if c and self.sure(self.t("أنشر هسه؟", "Publish now?")):
            self.run(lambda: core.fb_schedule(c, q[0][0] + q[1], q[2], None), lambda _: self.posts.remove(q[0][0]))
    def telegram(self):
        q = self.queue()
        if q and self.sure(self.t("أنشر على تيليگرام؟", "Post to Telegram?")):
            self.run(lambda: [core.telegram(n + q[1], q[2]) for n in q[0]])
    def tiktok(self):
        if self.queue():
            QApplication.clipboard().setText(self.cap.toPlainText()); open_file(core.OUT)
            webbrowser.open("https://www.tiktok.com/tiktokstudio/upload")
    def reel(self):
        if not self.posts:
            return self.warn(self.t("سوي المنشورات أول", "Create posts first"))
        music, _ = QFileDialog.getOpenFileName(self, "", "", "Audio (*.mp3 *.m4a *.wav)")
        pngs, name = [p + ".png" for p in self.posts], P(core.OUT, "reel_" + stamp())
        def done(_):
            self.posts = [name]; self.kind.setCurrentIndex(0); open_file(name + ".mp4")
        if self.outro.isChecked():
            pngs.append(core.contact_card(core.Image.open(pngs[0]).size))
        self.run(lambda: (core.montage(pngs, name + ".mp4", music or None), shutil.copy(pngs[0], name + ".png")), done)
    def idea(self):
        self.ai(f"اكتب نص تعليق صوتي 20 ثانية باللهجة العراقية لشركة جنة الحارث {core.SLOGAN}، بدون إيموجي ولا أسعار مخترعة. الفكرة: {self.thought.text()}", self.voicetext.setPlainText)
    def scenario(self):
        self.ai(f"اكتب سيناريو تصوير مدته {self.sc_len.currentText()} ثانية بالموبايل لشركة {core.SLOGAN} عن: {self.sc_topic.text()}. "
                "لكل لقطة: الوقت، شنو تصور وزاوية الكاميرا، والكلام باللهجة العراقية. لا تخترع أسعار أو مواصفات.", self.sc_text.setPlainText)
    def save_scenario(self):
        path, _ = QFileDialog.getSaveFileName(self, "", "scenario.txt", "Text (*.txt)")
        if path:
            open(path, "w", encoding="utf-8").write(self.sc_text.toPlainText())
    def mp3(self):
        if not (self.voicetext.toPlainText().strip()):
            return self.warn(self.t("اكتب نص التعليق أول", "Write the script first"))
        text = self.voicetext.toPlainText().strip()
        if text:
            path = P(core.OUT, "voice_" + stamp() + ".mp3")
            voice, rate = self.chosen_voice() or "ar-IQ-BasselNeural", f"{self.speed.value():+d}%"
            self.run(lambda: core.speak(text, path, voice, rate), lambda _: open_file(path))
    def txt(self):
        path, _ = QFileDialog.getSaveFileName(self, "", "script.txt", "Text (*.txt)")
        if path:
            open(path, "w", encoding="utf-8").write(self.voicetext.toPlainText())
    def load_comments(self):
        c = self.cfg()
        def done(found):
            self.comments.clear()
            for cid, message in found:
                item = QListWidgetItem(message); item.setData(Qt.UserRole, cid); self.comments.addItem(item)
        if c:
            self.run(lambda: core.fb_comments(c), done)
    def suggest(self):
        if not (self.comments.currentItem()):
            return self.warn(self.t("جيب التعليقات واختار واحد", "Load and select a comment"))
        item = self.comments.currentItem()
        if item:
            self.ai(f"رد بسطرين باللهجة العراقية على تعليق زبون لشركة مضخات، رقمنا {core.PHONE}. لا تذكر سعر أو توفر. التعليق: {item.text()}", self.answer.setPlainText)
    def send_reply(self):
        if not (self.comments.currentItem() and self.answer.toPlainText().strip()):
            return self.warn(self.t("اختار تعليق واكتب الرد", "Select a comment and write a reply"))
        item, c = self.comments.currentItem(), self.cfg()
        text = self.answer.toPlainText().strip()
        if item and c and text:
            self.run(lambda: core.fb_reply(c, item.data(Qt.UserRole), text), lambda _: self.comments.takeItem(self.comments.row(item)))
    def toggle_reply(self, on):
        self.prefs["reply"] = on; self.save_prefs()
        if on:
            self.auto_reply()
    def auto_reply(self):
        c = load_json(core.CFG)
        if not self.prefs.get("reply") or not c.get("token"):
            return
        def work():
            sent = 0
            for cid, message in core.fb_comments(c):
                answer = core.rule_reply(message)
                if answer and sent < 10:
                    core.fb_reply(c, cid, answer); sent += 1
            return sent
        self.run(work, lambda n: self.say(f"💬 {n}"))
    def fill_saved(self):
        self.saved.clear(); want = self.search.text().strip()
        for r in reversed(read_csv("quotes.csv")):
            if len(r) > 4 and want in r[1]:
                date = r[5] if len(r) > 5 else ""
                unit = "$" if len(r) > 6 and r[6] == "USD" else "د.ع"
                item = QListWidgetItem(f"{self.t('قائمة', 'List')} {r[0]} | {r[1]} | {date} | {r[3]} {unit} | {r[4].rsplit('.', 1)[-1].upper()}")
                item.setData(Qt.UserRole, P(core.OUT, r[4])); self.saved.addItem(item)
        self.saved_total.setText(self.t(f"عدد الملفات: {self.saved.count()}", f"Files: {self.saved.count()}"))
    def customer_lists(self):
        r = self.table.currentRow()
        if r < 0 or not self.cell(r, 0):
            return self.warn(self.t("اختار زبون من الجدول", "Select a customer"))
        self.search.setText(self.cell(r, 0)); self.nav.setCurrentRow(7); self.qtabs.setCurrentIndex(2)
    def save_item(self):
        name = self.item.currentText().strip()
        if not name:
            return self.warn(self.t("اكتب اسم المنتج", "Enter the product name"))
        rows = [r for r in read_csv("products.csv") if r and r[0] != name]
        write_csv("products.csv", rows + [[name, self.ispecs.text(), self.price.text(), self.icur.currentData()]])
        self.fill_products(); self.say(self.t("انحفظ المنتج", "Product saved"))
    def add_item(self):
        row = self.products().get(self.choose.currentText())
        if not row:
            return self.warn(self.t("ماكو منتج محفوظ. ضيفه من تبويب المنتجات", "Save a product in the Products tab first"))
        if row[3] != self.currency.currentData():
            if self.filled_lines():
                return self.warn(self.t("عملة هذا المنتج غير عملة القائمة", "This product uses the other currency"))
            self.currency.setCurrentIndex(self.currency.findData(row[3]))
        if self.items.rowCount() and not any(self.line(self.items.rowCount() - 1)[i] for i in (0, 3)):
            self.items.removeRow(self.items.rowCount() - 1)
        self.add_line([row[0], row[1], "1", row[2]]); self.update_total()
    def document(self, kind):
        path = P(core.OUT, f"{kind}_{stamp()}.pdf")
        try:
            if kind == "catalog":
                core.make_catalog(list(self.products().values()), path)
            elif kind == "sheet":
                photo, _ = QFileDialog.getOpenFileName(self, "", "", "Images (*.jpg *.jpeg *.png)")
                core.make_spec_sheet(self.item.currentText(), self.ispecs.text(), photo, path)
            else:
                name, number = self.who.text().strip(), self.number.text().strip()
                if not name or not number.isdigit():
                    return self.warn(self.t("اكتب اسم الزبون ورقم القائمة", "Enter the customer name and list number"))
                rows = read_csv("quotes.csv")
                if any(r[0] == number and r[1] != name for r in rows if len(r) > 1):
                    return self.warn(self.t("هذا الرقم مستعمل لزبون ثاني", "This number belongs to another customer"))
                path = P(core.OUT, core.quote_filename(number, name, kind))
                maker = core.make_quote if kind == "pdf" else (lambda cu, raw, pa, *x: core.quote_docx(pa, cu, raw, *x))
                raw = "\n".join("|".join(x.replace("|", "/") for x in v) for v in self.filled_lines())
                code = self.currency.currentData()
                total = maker(name, raw, path, number, float(self.discount.text().replace(",", "") or 0), self.date.text().strip(), self.notes.text(), code, float(self.rate.text().replace(",", "") or 0))
                rows = [r for r in rows if not (len(r) > 4 and r[4] == os.path.basename(path))]
                write_csv("quotes.csv", rows + [[number, name, self.phone.text(), "" if total is None else total, os.path.basename(path), self.date.text().strip(), code]])
                self.fill_saved()
        except (ValueError, RuntimeError, OSError) as e:
            return self.warn(self.t("تأكد من المعلومات: ", "Check the details: ") + str(e))
        self.say(os.path.basename(path)); open_file(path)
    def add_row(self, values):
        r = self.table.rowCount(); self.table.insertRow(r)
        for c, v in enumerate((values + [""] * 4)[:4]):
            self.table.setItem(r, c, QTableWidgetItem(v))
    def cell(self, r, c):
        item = self.table.item(r, c); return item.text() if item else ""
    def whatsapp(self, phone, message):
        d = "".join(ch for ch in phone if ch.isdigit()).lstrip("0")
        if d:
            webbrowser.open(f"https://wa.me/{d if d.startswith('964') else '964' + d}?text={urllib.parse.quote(message)}")
    def follow(self):
        if not (self.table.currentRow() >= 0 and self.cell(self.table.currentRow(), 1)):
            return self.warn(self.t("اختار زبون بيه رقم هاتف", "Select a customer with a phone"))
        r = self.table.currentRow()
        if r >= 0:
            self.whatsapp(self.cell(r, 1), f"هلا {self.cell(r, 0)}، وياك شركة جنة الحارث بخصوص: {self.cell(r, 2)}")
    def fill_library(self):
        self.gallery.clear()
        names = sorted((f for f in os.listdir(core.OUT) if f.endswith(".png") and f != "test.png"), reverse=True)
        for f in names[:60]:
            item = QListWidgetItem(QIcon(P(core.OUT, f)), f[:13]); item.setData(Qt.UserRole, P(core.OUT, f[:-4])); self.gallery.addItem(item)
    def chosen_designs(self):
        return [i.data(Qt.UserRole) for i in self.gallery.selectedItems()]
    def reuse(self):
        if not (self.chosen_designs()):
            return self.warn(self.t("اختار تصميم أول", "Select a design first"))
        names = self.chosen_designs()
        if not names:
            return
        note = names[0] + ".txt"
        self.cap.setPlainText(open(note, encoding="utf-8").read() if os.path.exists(note) else core.caption(self.product.currentText(), "", ""))
        self.posts = names; self.kind.setCurrentIndex(0 if all(os.path.exists(n + ".mp4") for n in names) else 1)
        self.when.setText(f"{core.free_slot():%Y-%m-%d %H:%M}"); self.nav.setCurrentRow(1)
    def open_design(self):
        if not (self.chosen_designs()):
            return self.warn(self.t("اختار تصميم أول", "Select a design first"))
        for name in self.chosen_designs()[:1]:
            open_file(name + ".png")
    def delete_design(self):
        if not (self.chosen_designs()):
            return self.warn(self.t("اختار تصميم أول", "Select a design first"))
        names = self.chosen_designs()
        if names and self.sure(self.t(f"أحذف {len(names)} نهائياً؟", f"Delete {len(names)} for good?")):
            for name in names:
                for ext in (".png", ".mp4", ".txt", ".mp3", ".product"):
                    if os.path.exists(name + ext):
                        os.remove(name + ext)
                if name in self.posts:
                    self.posts.remove(name)
            self.fill_library()
    def load_scheduled(self):
        c = self.cfg()
        def done(rows):
            self.fb_list.clear()
            for pid, label in rows:
                item = QListWidgetItem(label); item.setData(Qt.UserRole, pid); self.fb_list.addItem(item)
        if c:
            self.run(lambda: core.fb_scheduled(c), done)
    def cancel_scheduled(self):
        if not (self.fb_list.currentItem()):
            return self.warn(self.t("جيب المجدول واختار منشور", "Load and select a post"))
        item = self.fb_list.currentItem()
        c = item and self.cfg()
        if c and self.sure(self.t("ألغي هذا المنشور من فيسبوك؟", "Cancel this post on Facebook?")):
            self.run(lambda: core.fb_cancel(c, item.data(Qt.UserRole)), lambda _: self.fb_list.takeItem(self.fb_list.row(item)))
    def is_dark(self):
        if self.prefs.get("clock"):
            return not 6 <= dt.datetime.now().hour < 18
        return self.prefs["dark"]
    def toggle_theme(self):
        self.prefs.update(dark=not self.is_dark(), clock=False); self.save_prefs()
        QApplication.instance().setStyleSheet(style(self.prefs["dark"]))
    def backup(self):
        path, _ = QFileDialog.getSaveFileName(self, "", f"JanatBackup_{dt.date.today()}.zip", "Zip (*.zip)")
        if path:
            self.run(lambda: core.backup(path), lambda n: self.say(self.t(f"انحفظ {n} ملف", f"Saved {n} files")))
    def log_lines(self):
        log = P(core.BASE, "schedule_log.txt")
        return open(log, encoding="utf-8").read().splitlines() if os.path.exists(log) else []
    def numbers(self):
        designs = len([f for f in os.listdir(core.OUT) if f.endswith(".png") and f != "test.png"])
        return len(self.log_lines()), designs, len([f for f in os.listdir(P(core.BASE, "inbox")) if not f.endswith(".txt")])
    def check_photos(self):
        files, _ = QFileDialog.getOpenFileNames(self, "", "", "Images (*.jpg *.jpeg *.png *.webp)")
        if files:
            self.checked = files
            self.run(lambda: [f"{os.path.basename(f)}: {core.photo_check(f)}" for f in files], lambda r: (self.shots.clear(), self.shots.addItems(r)))
    def enhance(self):
        files = getattr(self, "checked", [])
        if not files:
            return self.warn(self.t("اختار صور أول", "Choose photos first"))
        def done(made):
            self.photos = made; self.nav.setCurrentRow(1)
        self.run(lambda: [core.enhance(f) for f in files], done)
    def rewrite(self):
        product, brand, specs = self.product.currentText(), self.brand.currentText(), self.specs.toPlainText().strip()
        footer = core.caption(product, brand, specs).split("\n\n", 1)[1]
        self.ai(f"اكتب إعلان {self.tone.currentText()} من سطرين باللهجة العراقية عن {product} {brand}. المواصفات: {specs}. "
                "لا تخترع سعر أو مواصفات أو ضمان. رجع السطرين فقط.", lambda r: self.cap.setPlainText(f"{r}\n\n{specs}\n\n{footer}"))
    def refresh_models(self, found):
        self.found = found
        chosen = self.prefs.get("model") if self.prefs.get("model") in found else core.best_model(found)
        self.model.clear(); self.model.addItems(found + [self.t("بدون", "None")]); self.model.setCurrentText(chosen)
        self.say(self.t(f"الموديلات المتاحة: {len(found)}", f"Models available: {len(found)}"))
    def pull(self, name):
        def work():
            r = core.requests.post(core.OLLAMA + "/api/pull", json={"model": name, "stream": False}, timeout=7200); r.raise_for_status()
            return core.models()
        self.run(work, self.refresh_models)
    def save_keys(self, v):
        json.dump({"page": v.pop("page"), "token": v.pop("token"), "keys": v}, open(core.CFG, "w"))
        self.run(core.models, self.refresh_models)
    def test_providers(self):
        def done(found):
            self.found = found
            names = [n for n, v in core.keys().items() if v and n in core.CLOUD]
            lines = [f"{'✅' if any(m.startswith(n + '|') for m in found) else '❌'} {n}: {sum(m.startswith(n + '|') for m in found)}" for n in names]
            QMessageBox.information(self, "AI", "\n".join(lines) or self.t("ماكو مفاتيح محفوظة", "No saved keys"))
        self.run(core.models, done)
    def test_fb(self):
        c = self.cfg()
        if c:
            self.run(lambda: core.fb_error(core.requests.get(f"{core.API}/{c['page']}", params={"fields": "name", "access_token": c["token"]}, timeout=30))["name"], lambda n: self.say("✅ " + n))
    def report(self):
        c = self.cfg()
        if c:
            self.run(lambda: core.top_posts(c), lambda r: QMessageBox.information(self, "📊", r))
    def toggle_auto(self, on):
        if not on:
            if os.path.exists(core.FLAG):
                os.remove(core.FLAG)
        elif self.model.currentText() in self.found and self.cfg() and self.sure(self.t("النشر بدون مراجعة، موافق؟", "Publish without review?")):
            open(core.FLAG, "w").write("on"); self.tick()
        else:
            self.auto.setChecked(False)
    def tick(self):
        if self.busy or not os.path.exists(core.FLAG) or self.model.currentText() not in self.found:
            return
        box = P(core.BASE, "inbox")
        ready = sorted(P(box, f) for f in os.listdir(box) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) and time.time() - os.path.getmtime(P(box, f)) > 20)
        c = load_json(core.CFG)
        if not ready or not c.get("token"):
            return
        path, model, voice, tg = ready[0], self.model.currentText(), self.chosen_voice(), self.prefs["tg"]
        self.busy = True
        def work():
            try:
                video = core.auto_post(path, model, voice, c)
            except Exception as e:
                shutil.move(path, P(core.BASE, "failed", os.path.basename(path))); return f"❌ {e}"
            if tg:
                try:
                    core.telegram(video, core.caption(core.read_name(video), "", ""))
                except Exception as e:
                    return f"✅ Facebook, ❌ Telegram: {e}"
            return "✅ " + os.path.basename(path)
        self.run(work, lambda m: (setattr(self, "busy", False), self.say(m)))
    def startup(self):
        folder = P(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
        if not os.environ.get("APPDATA") or not os.path.isdir(folder):
            return self.warn("Windows only")
        link = P(folder, "JanatStudio.bat")
        if os.path.exists(link):
            os.remove(link); return self.say(self.t("انلغى", "Off"))
        open(link, "w", encoding="utf-8").write(f'@echo off\nchcp 65001 >nul\nstart "" /min "{P(core.BASE, "start.bat")}"\n')
        self.say(self.t("تفعّل", "On"))

def log_error(kind, value, trace):
    import traceback
    text = core.redact("".join(traceback.format_exception(kind, value, trace)))
    with open(P(core.BASE, "errors.log"), "a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%Y-%m-%d %H:%M}\n{text}\n")

if __name__ == "__main__":
    sys.excepthook = log_error
    app = QApplication(sys.argv); window = Main(); window.show(); sys.exit(app.exec())
