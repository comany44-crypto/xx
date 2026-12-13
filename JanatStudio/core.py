import os, io, base64, time, json, shutil, threading, subprocess, webbrowser, datetime as dt
import requests, qrcode, arabic_reshaper, imageio_ffmpeg
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance, ImageFilter

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "output"); os.makedirs(OUT, exist_ok=True)
CFG = os.path.join(BASE, "config.json")
DEVELOPER = "Mustafa Saad @6g.r"   # shown in the app window only
BLUE, GREEN, PHONE = "#254396", "#179639", "07713213240"
WHATSAPP = "https://wa.me/964" + PHONE[1:]
ADDRESS = "بغداد - شارع سيد سلطان علي"
BRANCH = "فرع النهروان - السايد الواحد"
SLOGAN = "للمضخات والمنظومات الزراعية ومنظومات مكافحة الحريق"
API = "https://graph.facebook.com/v26.0"
OLLAMA = "http://localhost:11434"
SIZES = {"تيك توك 9:16": 1920, "فيسبوك 4:5": 1350, "مربع 1:1": 1080}
THEMES = {"أبيض": ("white", BLUE), "أزرق فاتح": ("#eef2fc", BLUE), "أخضر": ("#f0f9f2", "#116b29")}
PRODUCTS = ["مضخة زراعية", "مضخة ضغط عالي", "منظومة حريق", "غطاس", "محرك", "بلور", "مضخة زفت",
            "مضخة دهن", "مضخة لطش دبل بشارة", "مضخة لطش بشارة وحدة", "ماطور سنكل فيز", "ماطور ثري فيز"]

def font(size):
    for f in (r"C:\Windows\Fonts\arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if os.path.exists(f):
            return ImageFont.truetype(f, size, layout_engine=ImageFont.Layout.BASIC)
    raise RuntimeError("Arial font not found")

def text(d, y, s, size, color):
    s = get_display(arabic_reshaper.reshape(s))
    while size > 20 and d.textlength(s, font=font(size)) > 980:
        size -= 2
    d.text((540, y), s, font=font(size), fill=color, anchor="mm")

def paste(canvas, img, box):
    img = ImageOps.contain(img.convert("RGBA"), (box[2], box[3]))
    canvas.paste(img, (box[0] + (box[2] - img.width) // 2, box[1] + (box[3] - img.height) // 2), img)

REMBG = None

def cutout(path, remove_bg=True, turn=0, bright=1.0, contrast=1.0, sharp=1.0):
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGBA").rotate(-turn, expand=True)
    img.thumbnail((1600, 1600))
    ai = False
    if remove_bg:
        try:
            from rembg import remove, new_session
            global REMBG
            REMBG = REMBG or new_session("u2net")   # small, free for business use
            img = remove(img, session=REMBG).convert("RGBA")
            img = img.crop(img.getchannel("A").getbbox()); ai = True
        except Exception:
            pass
    alpha = img.getchannel("A"); rgb = img.convert("RGB")
    for tool, v in ((ImageEnhance.Brightness, bright), (ImageEnhance.Contrast, contrast), (ImageEnhance.Sharpness, sharp)):
        rgb = tool(rgb).enhance(v)
    rgb.putalpha(alpha)
    return rgb, ai

def compose(photo, product, brand, specs, H=1920, theme="أبيض", shadow=True, badge=""):
    bg, main = THEMES[theme]
    c = Image.new("RGB", (1080, H), bg); d = ImageDraw.Draw(c)
    d.rounded_rectangle((730, 30, 1040, 290), 24, fill="white")
    paste(c, Image.open(os.path.join(BASE, "logos", "company.jpg")), (745, 40, 280, 240))
    if brand:
        d.rounded_rectangle((40, 60, 350, 260), 24, fill="white")
        paste(c, Image.open(os.path.join(BASE, "logos", brand + ".jpg")), (55, 75, 280, 170))
    lines = [x.strip() for x in specs.splitlines() if x.strip()][:2 if H == 1080 else 4]
    title = H - 290 - len(lines) * 55
    top = 410 if badge else 310
    box = (90, top, 900, title - 60 - top)
    p = ImageOps.contain(photo, (box[2], box[3]))
    x, y = box[0] + (box[2] - p.width) // 2, box[1] + (box[3] - p.height) // 2
    if shadow:
        base = y + p.height
        mask = Image.new("L", c.size, 0)
        ImageDraw.Draw(mask).ellipse((x + 20, base - 18, x + p.width - 20, base + 18), fill=70)
        c.paste((60, 60, 60), (0, 0), mask.filter(ImageFilter.GaussianBlur(14)))
    c.paste(p, (x, y), p)
    text(d, title, product, 64, main)
    for i, line in enumerate(lines):
        text(d, title + 75 + i * 55, line, 40, "#222222")
    d.rectangle((60, H - 198, 1020, H - 190), fill=GREEN)
    d.rounded_rectangle((60, H - 175, 1020, H - 20), 28, fill=main)
    text(d, H - 145, ADDRESS, 32, "white"); text(d, H - 102, BRANCH, 32, "white"); text(d, H - 52, PHONE, 46, "white")
    qr = qrcode.make(WHATSAPP, border=2).convert("RGB").resize((140, 140), Image.NEAREST)
    c.paste(qr, (80, H - 168))
    if badge:
        d.rounded_rectangle((180, 290, 900, 390), 50, fill="#d7141a")
        text(d, 340, badge[:30], 52, "white")
    return c

def speak(words, mp3, voice, rate="+0%"):
    import asyncio, edge_tts   # free Microsoft voices, needs internet
    asyncio.run(edge_tts.Communicate(words, voice, rate=rate).save(mp3))

def add_voice(png, mp4, words, voice):
    mp3 = mp4[:-4] + ".mp3"
    speak(words, mp3, voice)
    info = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-i", mp3], capture_output=True, text=True, errors="ignore").stderr
    h, m, sec = info.split("Duration: ")[1].split(",")[0].split(":")
    make_video(png, mp4, max(8, int(float(sec) + int(m) * 60) + 2), mp3)

def read_photo(model, path):
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB"); img.thumbnail((1024, 1024))
    buf = io.BytesIO(); img.save(buf, "JPEG")
    prompt = ('Reply in JSON {"product": one of ' + json.dumps(PRODUCTS, ensure_ascii=False) +
              ', "specs": only text you can clearly read on the nameplate, else ""}')
    reply = ask(model, prompt, base64.b64encode(buf.getvalue()).decode())
    data = json.loads(reply[reply.find("{"):reply.rfind("}") + 1])
    product = data.get("product")
    return (product if product in PRODUCTS else ""), str(data.get("specs") or "")

def free_slot():
    last = dt.datetime.now()
    try:
        with open(os.path.join(BASE, "schedule_log.txt"), encoding="utf-8") as f:
            for line in f:
                last = max(last, dt.datetime.strptime(line[:16], "%Y-%m-%d %H:%M"))
    except FileNotFoundError:
        pass
    return next_slot(last)

def read_name(video):
    note = video[:-4] + ".product"
    return open(note, encoding="utf-8").read() if os.path.exists(note) else "مضخات"

def auto_post(path, model, voice, cfg):
    """One inbox photo -> post -> scheduled. Specs come only from a same-name .txt file."""
    product = read_photo(model, path)[0] if model else ""
    if not product:
        raise RuntimeError("الذكاء الاصطناعي ما عرف نوع المنتج")
    note = os.path.splitext(path)[0] + ".txt"
    specs = open(note, encoding="utf-8-sig").read().strip() if os.path.exists(note) else ""
    name = os.path.join(OUT, dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    compose(cutout(path)[0], product, "", specs).save(name + ".png")
    if voice:
        add_voice(name + ".png", name + ".mp4", f"{product}. {specs}. شركة جنة الحارث، شارع سيد سلطان علي", voice)
    else:
        make_video(name + ".png", name + ".mp4")
    slot = free_slot()
    pid = fb_schedule(cfg, name + ".mp4", caption(product, "", specs, model), slot)
    with open(os.path.join(BASE, "schedule_log.txt"), "a", encoding="utf-8") as log:
        log.write(f"{slot:%Y-%m-%d %H:%M}  {os.path.basename(name)}.mp4  {pid}\n")
    for f in (path, note):
        if os.path.exists(f):
            shutil.move(f, os.path.join(BASE, "done", os.path.basename(name) + os.path.splitext(f)[1]))
    open(name + ".product", "w", encoding="utf-8").write(product)
    return name + ".mp4"

def make_video(png, mp4, seconds=8, audio=None):
    w, h = Image.open(png).size
    z = f"zoompan=z='min(zoom+0.0003,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={seconds * 30}:s={w}x{h}:fps=30,fade=in:0:20"
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-i", png, *(["-i", audio] if audio else []), "-vf", z, "-frames:v", str(seconds * 30), *(["-c:a", "aac"] if audio else []),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", mp4], check=True, capture_output=True,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

CLOUD = {"gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
         "groq": "https://api.groq.com/openai/v1", "openrouter": "https://openrouter.ai/api/v1",
         "mistral": "https://api.mistral.ai/v1", "cerebras": "https://api.cerebras.ai/v1",
         "nvidia": "https://integrate.api.nvidia.com/v1", "sambanova": "https://api.sambanova.ai/v1", "huggingface": "https://router.huggingface.co/v1"}
OLLAMA_CHOICES = ["gemma3:4b", "gemma3:12b", "qwen2.5vl:7b", "llava:7b", "llama3.2-vision", "qwen3:8b", "llama3.1:8b", "mistral", "aya:8b"]

def keys():
    try:
        found = json.load(open(CFG)).get("keys", {})
        if found.get("custom_url", "").startswith("https://"):
            CLOUD["custom"] = found["custom_url"].rstrip("/")
        return found
    except (OSError, ValueError):
        return {}

def cloud_models():
    found = []
    for name, key in keys().items():
        if not key or name not in CLOUD:
            continue
        try:
            data = requests.get(CLOUD[name] + "/models", timeout=10, headers={"Authorization": "Bearer " + key}).json()["data"]
            ids = [m["id"].replace("models/", "") for m in data]
            if name == "openrouter":
                ids = [i for i in ids if i.endswith(":free")]
            found += [f"{name}|{i}" for i in ids]
        except Exception:
            pass
    return found

def ask(model, prompt, image=None):
    try:
        return ask_one(model, prompt, image)
    except Exception:
        local = best_model([m for m in models() if "|" not in m])
        if "|" not in model or local == "بدون":
            raise
        return ask_one(local, prompt, image)

def ask_one(model, prompt, image=None):
    provider, _, cloud = model.partition("|")
    if cloud and provider in CLOUD:
        content = prompt if not image else [{"type": "text", "text": prompt},
                  {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + image}}]
        r = requests.post(CLOUD[provider] + "/chat/completions", timeout=120,
                          headers={"Authorization": "Bearer " + keys().get(provider, "")},
                          json={"model": cloud, "messages": [{"role": "user", "content": content}]})
        if not r.ok:
            raise RuntimeError(f"{provider} رفض الموديل {cloud} ({r.status_code}): {r.text[:250]}")
        return r.json()["choices"][0]["message"]["content"].strip()
    body = {"model": model, "prompt": prompt, "stream": False}
    if image:
        body["images"] = [image]
    r = requests.post(OLLAMA + "/api/generate", timeout=300, json=body)
    r.raise_for_status()
    return r.json()["response"].strip()

def montage(pngs, out, music=None):
    """Join post images into one reel with cross fades."""
    pngs = list(pngs) * (2 if len(pngs) == 1 else 1)
    w, h = Image.open(pngs[0]).size
    cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y"]
    for p in pngs:
        cmd += ["-loop", "1", "-t", "3", "-i", p]
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
    graph = [f"[{i}:v]scale={w}:{h},fps=30,setsar=1,format=yuv420p[v{i}]" for i in range(len(pngs))]
    last = "v0"
    for i in range(1, len(pngs)):
        kind = ("fade", "slideleft", "wipeup", "circleopen")[i % 4]
        graph.append(f"[{last}][v{i}]xfade=transition={kind}:duration=0.6:offset={i * 2.4:.1f}[x{i}]")
        last = f"x{i}"
    seconds = 3 + 2.4 * (len(pngs) - 1)
    cmd += ["-filter_complex", ";".join(graph), "-map", f"[{last}]"]
    if music:
        cmd += ["-map", f"{len(pngs)}:a", "-c:a", "aac"]
    subprocess.run(cmd + ["-t", f"{seconds:.1f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", out],
                   check=True, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

def best_model(found):
    """Installed local vision model first, then any local one, then cloud."""
    local = [m for m in found if "|" not in m]
    for tag in ("qwen2.5vl", "qwen3-vl", "gemma3", "llama3.2-vision", "llava", "minicpm-v"):
        for m in local:
            if m.startswith(tag):
                return m
    if local:
        return local[0]
    skip = ("embed", "tts", "whisper", "guard", "image", "imagen", "veo", "audio", "rerank", "ocr", "moderation", "live", "aqa")
    chat = [m for m in found if not any(w in m.lower() for w in skip)]
    for tag in ("flash", "llama", "mistral", "qwen", "gemma"):
        for m in reversed(chat) if tag == "flash" else chat:
            if tag in m.lower():
                return m
    return (chat or found or ["بدون"])[0]

def start_ollama():
    if shutil.which("ollama"):
        try:
            requests.get(OLLAMA + "/api/tags", timeout=1)
        except requests.RequestException:
            subprocess.Popen(["ollama", "serve"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            time.sleep(3)

def top_posts(cfg):
    r = requests.get(f"{API}/{cfg['page']}/published_posts", timeout=60, params={"access_token": cfg["token"], "limit": 50,
        "fields": "message,created_time,shares,reactions.summary(total_count).limit(0),comments.summary(total_count).limit(0)"})
    rows = []
    for p in fb_error(r)["data"]:
        likes, talk = (p.get(k, {}).get("summary", {}).get("total_count", 0) for k in ("reactions", "comments"))
        shares = p.get("shares", {}).get("count", 0)
        rows.append((likes + 2 * talk + 3 * shares, p.get("created_time", "")[:10], likes, talk, shares, p.get("message", "")[:50]))
    return "\n\n".join(f"{d} | تفاعل {a}، تعليقات {b}، مشاركة {c}\n{m}" for _, d, a, b, c, m in sorted(rows, reverse=True)[:5]) or "ماكو منشورات بعد"

def rtl(d, right, y, value, size=26, color="#222222", width=600):
    value = get_display(arabic_reshaper.reshape(str(value)))
    while size > 14 and d.textlength(value, font=font(size)) > width:
        size -= 1
    d.text((right, y), value, font=font(size), fill=color, anchor="rm")

def letterhead(title):
    c = Image.new("RGB", (1240, 1754), "white"); d = ImageDraw.Draw(c)
    paste(c, Image.open(os.path.join(BASE, "logos", "company.jpg")), (60, 30, 260, 220))
    rtl(d, 1180, 80, "شركة جنة الحارث", 58, BLUE)
    rtl(d, 1180, 150, SLOGAN, 28, "#444444", 800)
    rtl(d, 1180, 210, title, 40, GREEN)
    d.rectangle((60, 265, 1180, 273), fill=BLUE)
    d.rectangle((60, 1640, 1180, 1644), fill=GREEN)
    rtl(d, 1180, 1675, f"{ADDRESS}  |  {BRANCH}", 24, BLUE, 800)
    rtl(d, 340, 1675, PHONE, 30, BLUE)
    return c, d

CURRENCIES = {"IQD": "دينار عراقي", "USD": "دولار أمريكي"}

def money(value):
    value = round(float(value), 2)
    return f"{value:,.0f}" if value == int(value) else f"{value:,.2f}"

def converted(amount, currency, rate):
    """rate = dinars for one dollar, typed by the user; never assumed."""
    if rate <= 0:
        return ""
    other, value = ("USD", amount / rate) if currency == "IQD" else ("IQD", amount * rate)
    return f"ما يعادل {money(value)} {CURRENCIES[other]} (سعر الصرف {money(rate)} دينار للدولار)"

def parse_items(raw):
    rows = []
    for line in raw.splitlines():
        if line.strip():
            parts = [x.strip() for x in line.split("|")]
            if len(parts) == 3:
                parts.insert(1, "")
            name, specs, count, price = parts
            rows.append((name, specs, int(count), float(price.replace(",", ""))))
    if not 0 < len(rows) <= 14:
        raise ValueError("rows")
    return rows

def make_quote(customer, raw, path, number="1", discount=0, date="", notes="", currency="IQD", rate=0):
    rows = parse_items(raw)
    total = sum(n * p for _, _, n, p in rows)
    if not 0 <= discount <= total:
        raise ValueError("discount")
    c, d = letterhead("قائمة أسعار")
    rtl(d, 1180, 310, f"السادة: {customer}", 30)
    rtl(d, 420, 310, f"رقم القائمة: {number}", 26, width=360)
    rtl(d, 420, 350, f"التاريخ: {date or dt.date.today()}", 26, width=360)
    cols = ((1170, 330, "المادة"), (830, 320, "المواصفات"), (500, 80, "العدد"), (400, 160, "السعر"), (220, 150, "المجموع"))
    d.rectangle((60, 390, 1180, 450), fill=BLUE)
    for x, w, title in cols:
        rtl(d, x, 420, title, 26, "white", w)
    for i, (name, specs, n, price) in enumerate(rows):
        y = 480 + i * 60
        if i % 2:
            d.rectangle((60, y - 30, 1180, y + 30), fill="#eef2fc")
        for (x, w, _), value in zip(cols, (name, specs, n, money(price), money(n * price))):
            rtl(d, x, y, value, 24, width=w)
    bottom = 450 + len(rows) * 60
    for x in (60, 230, 410, 505, 835, 1180):
        d.line((x, 450, x, bottom), fill="#b9c4e4", width=2)
    d.line((60, bottom, 1180, bottom), fill=BLUE, width=3)
    y = 500 + len(rows) * 60
    unit = CURRENCIES[currency]
    sums = (("المجموع", total), ("الخصم", discount), (f"الصافي ({unit})", total - discount)) if discount else ((f"المجموع ({unit})", total),)
    for label, value in sums:
        rtl(d, 700, y, label, 30, GREEN, 340); rtl(d, 280, y, money(value), 30, width=200); y += 52
    if rate > 0:
        rtl(d, 1180, y + 30, converted(total - discount, currency, rate), 24, width=1100)
    for i, line in enumerate(notes.splitlines()[:4]):
        rtl(d, 1180, y + 70 + i * 38, line, 24, width=1100)
    rtl(d, 400, 1580, "التوقيع والختم: ...................", 24, width=340)
    c.save(path, resolution=150)
    return total - discount

def make_spec_sheet(name, specs, photo, path):
    c, d = letterhead("بطاقة مواصفات")
    rtl(d, 1180, 330, name, 44, BLUE, 1100)
    if photo:
        paste(c, Image.open(photo), (170, 380, 900, 700))
    for i, line in enumerate([x.strip() for x in specs.replace("،", "\n").splitlines() if x.strip()][:9]):
        rtl(d, 1180, 1130 + i * 52, "• " + line, 30, width=1100)
    c.save(path, resolution=150)

TELEGRAM = "https://api.telegram.org"
FLAG = os.path.join(BASE, "auto.flag")

def telegram(path, cap):
    k = keys()
    if not k.get("tg_token") or not k.get("tg_chat"):
        raise RuntimeError("حط توكن البوت ومعرف القناة بالإعدادات")
    video = path.endswith(".mp4")
    with open(path, "rb") as fh:
        r = requests.post(f"{TELEGRAM}/bot{k['tg_token']}/{'sendVideo' if video else 'sendPhoto'}", timeout=600,
                          data={"chat_id": k["tg_chat"], "caption": cap[:1024]}, files={"video" if video else "photo": fh})
    if not r.ok:   # never echo the URL: it contains the bot token
        raise RuntimeError("تيليگرام رفض: " + r.json().get("description", str(r.status_code)))

def quote_docx(path, customer, raw, number, discount=0, date="", notes="", currency="IQD", rate=0):
    from docx import Document
    from docx.shared import Inches
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    rows = parse_items(raw)
    total = sum(n * p for _, _, n, p in rows)
    if not 0 <= discount <= total:
        raise ValueError("discount")
    doc = Document()
    def line(value, target=None):
        p = target or doc.add_paragraph()
        p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
        run = p.add_run(str(value))
        run._r.get_or_add_rPr().append(OxmlElement("w:rtl"))
    doc.add_picture(os.path.join(BASE, "logos", "company.jpg"), width=Inches(1.6))
    for value in ("شركة جنة الحارث", SLOGAN, f"قائمة رقم {number} - {date or dt.date.today()}", f"السادة: {customer}"):
        line(value)
    table = doc.add_table(rows=1, cols=5); table.style = "Light Grid Accent 1"
    table._tbl.tblPr.append(OxmlElement("w:bidiVisual"))
    for i, value in enumerate(("المادة", "المواصفات", "العدد", "السعر", "المجموع")):
        line(value, table.rows[0].cells[i].paragraphs[0])
    for name, specs, n, price in rows:
        for cell, value in zip(table.add_row().cells, (name, specs, n, money(price), money(n * price))):
            line(value, cell.paragraphs[0])
    for value in (f"المجموع: {money(total)}", f"الخصم: {money(discount)}", f"الصافي: {money(total - discount)} {CURRENCIES[currency]}", converted(total - discount, currency, rate),
                  notes, f"{ADDRESS} | {BRANCH}", PHONE):
        line(value)
    doc.save(path)

def make_catalog(products, path):
    pages = []
    for start in range(0, len(products), 12):
        c, d = letterhead("دليل المنتجات")
        for i, (name, specs, price, *extra) in enumerate(products[start:start + 12]):
            y = 340 + i * 105
            rtl(d, 1180, y, name, 32, BLUE, 700)
            rtl(d, 330, y, f"{price} {'$' if extra and extra[0] == 'USD' else 'د.ع'}" if price else "السعر عند الاتصال", 28, GREEN, 270)
            rtl(d, 1180, y + 42, specs, 24, width=1100)
            d.line((60, y + 72, 1180, y + 72), fill="#d8def0", width=2)
        pages.append(c)
    if not pages:
        raise RuntimeError("المخزن فارغ، احفظ منتجات أول")
    pages[0].save(path, save_all=True, append_images=pages[1:], resolution=150)

def models():
    try:
        local = [m["name"] for m in requests.get(OLLAMA + "/api/tags", timeout=3).json()["models"]]
    except Exception:
        local = []
    return local + cloud_models()

def caption(product, brand, specs, model=""):
    foot = f"شركة جنة الحارث\n{SLOGAN}\n📍 {ADDRESS}\n📍 {BRANCH}\n📞 {PHONE}\nواتساب: {WHATSAPP}\n#جنة_الحارث #{product.replace(' ', '_')} #بغداد"
    name = product + (f" ماركة {brand}" if brand else "")
    plain = f"متوفر عدنا {name}\n{specs}\n\n{foot}"
    if not model:
        return plain
    try:   # local AI through Ollama
        prompt = (f"اكتب سطرين إعلان باللهجة العراقية عن {name}. المواصفات: {specs}. "
                  "لا تخترع سعر أو ضمان أو مواصفات. رجع النص فقط.")
        return ask(model, prompt) + f"\n\n{specs}\n\n{foot}"
    except Exception:
        return plain

def next_slot(after=None):
    d = (after or dt.datetime.now()) + dt.timedelta(days=1)
    while d.weekday() not in (5, 0, 3):
        d += dt.timedelta(days=1)
    return d.replace(hour=20, minute=0, second=0, microsecond=0)

def fb_error(r):
    if not r.ok:
        try:
            msg = r.json()["error"]["message"]
        except (ValueError, KeyError):
            msg = r.text
        raise RuntimeError(msg)
    return r.json()

def fb_schedule(cfg, path, cap, when):
    if when and not 600 <= when.timestamp() - dt.datetime.now().timestamp() <= 30 * 86400:
        raise RuntimeError("الموعد لازم بين 10 دقايق و30 يوم من هسه")
    video = path.endswith(".mp4")
    data = {"access_token": cfg["token"], "description" if video else "caption": cap}
    if when:
        data.update(published="false", scheduled_publish_time=int(when.timestamp()))
    host = API.replace("graph.facebook", "graph-video.facebook") if video else API
    with open(path, "rb") as fh:
        r = requests.post(f"{host}/{cfg['page']}/{'videos' if video else 'photos'}",
                          data=data, files={"source": fh}, timeout=600)
    return fb_error(r)["id"]

def fb_comments(cfg):
    """Unanswered comments on the last 25 posts."""
    r = requests.get(f"{API}/{cfg['page']}/published_posts", timeout=60, params={"access_token": cfg["token"], "limit": 25,
                     "fields": "comments.limit(50){id,message,from,comments.limit(25){from}}"})
    found = []
    for post in fb_error(r)["data"]:
        for c in post.get("comments", {}).get("data", []):
            answered = any(x.get("from", {}).get("id") == cfg["page"] for x in c.get("comments", {}).get("data", []))
            if not answered and c.get("from", {}).get("id") != cfg["page"]:
                found.append((c["id"], c.get("message", "")))
    return found

def rule_reply(message):
    """Fixed, safe answers for common questions; None means a person should answer."""
    m = message.lower()
    if any(w in m for w in ("سعر", "بيش", "بكم", "شكد", "price")):
        return f"هلا بيك، للسعر دزلنا المواصفات المطلوبة على الواتساب {PHONE}"
    if any(w in m for w in ("وين", "مكان", "عنوان", "موقع", "where")):
        return f"هلا بيك، {ADDRESS}، و{BRANCH}. للاستفسار {PHONE}"
    if any(w in m for w in ("رقم", "تلفون", "هاتف", "واتس", "phone")):
        return f"هلا بيك، رقمنا {PHONE}"
    return None

def fb_reply(cfg, comment_id, message):
    fb_error(requests.post(f"{API}/{comment_id}/comments", timeout=60, data={"access_token": cfg["token"], "message": message}))

def redact(text):
    """Remove tokens and keys from error messages (they can sit inside URLs)."""
    try:
        cfg = json.load(open(CFG))
    except (OSError, ValueError):
        return text
    for secret in [cfg.get("token"), *cfg.get("keys", {}).values()]:
        if secret and len(secret) > 8 and not secret.startswith("@"):
            text = text.replace(secret, "***")
    return text

def diagnose():
    """One line per check, so problems on a real PC can be copied and sent."""
    def voice():
        path = os.path.join(OUT, "test.mp3")
        speak("تجربة", path, "ar-IQ-BasselNeural")
        return "OK"
    def facebook():
        cfg = json.load(open(CFG))
        return fb_error(requests.get(f"{API}/{cfg['page']}", timeout=30, params={"fields": "name", "access_token": cfg["token"]}))["name"]
    def background():
        from rembg import new_session
        new_session("u2net")
        return "OK"
    def video():
        png = os.path.join(OUT, "test.png")
        compose(Image.new("RGBA", (400, 300), "gray"), PRODUCTS[0], "", "").save(png)
        make_video(png, png[:-4] + ".mp4")
        return "OK"
    def ollama():
        return ", ".join(m for m in models() if "|" not in m) or "لا يوجد موديل محلي"
    lines = []
    for title, check in (("الصور والفيديو", video), ("إزالة الخلفية", background), ("Ollama", ollama),
                         ("الصوت العراقي", voice), ("فيسبوك", facebook)):
        try:
            lines.append(f"✅ {title}: {check()}")
        except Exception as e:
            lines.append(f"❌ {title}: {redact(f'{type(e).__name__}: {e}')[:200]}")
    return "\n".join(lines)

def photo_check(path):
    """Rough local quality test: light, focus and size."""
    from PIL import ImageStat
    img = ImageOps.exif_transpose(Image.open(path))
    small = img.convert("L"); small.thumbnail((800, 800))
    light = ImageStat.Stat(small).mean[0]
    edges = ImageStat.Stat(small.filter(ImageFilter.FIND_EDGES).crop((2, 2, small.width - 2, small.height - 2))).stddev[0]
    notes = []
    if light < 70: notes.append("معتمة، زيد الإضاءة")
    if light > 235: notes.append("فاتحة زايد أو محروقة")
    if edges < 9: notes.append("ممكن مهزوزة، ثبت الموبايل")
    if min(img.size) < 900: notes.append("دقتها قليلة")
    return "، ".join(notes) or "زينة للنشر"

def enhance(path):
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    img = ImageOps.autocontrast(img, cutoff=1, preserve_tone=True)
    img = ImageEnhance.Sharpness(img).enhance(1.3)
    out = os.path.join(OUT, "enhanced_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".jpg")
    img.save(out, quality=95)
    return out

def fb_scheduled(cfg):
    """What is really waiting on the Facebook page."""
    r = requests.get(f"{API}/{cfg['page']}/scheduled_posts", timeout=60, params={
        "access_token": cfg["token"], "limit": 50, "fields": "id,message,scheduled_publish_time"})
    return [(p["id"], f"{dt.datetime.fromtimestamp(int(p.get('scheduled_publish_time', 0))):%Y-%m-%d %H:%M} | {p.get('message', '')[:60]}")
            for p in fb_error(r)["data"]]

def fb_cancel(cfg, post_id):
    fb_error(requests.delete(f"{API}/{post_id}", timeout=60, params={"access_token": cfg["token"]}))

def contact_card(size):
    """Closing frame for reels."""
    w, h = size
    c = Image.new("RGB", (w, h), "white"); d = ImageDraw.Draw(c)
    paste(c, Image.open(os.path.join(BASE, "logos", "company.jpg")), (240, h // 2 - 420, 600, 480))
    for offset, value, px, color in ((150, "راسلنا على الواتساب", 58, GREEN), (240, PHONE, 72, BLUE), (330, ADDRESS, 38, "#222222"), (390, BRANCH, 38, "#222222")):
        text(d, h // 2 + offset, value, px, color)
    path = os.path.join(OUT, "card.jpg"); c.save(path)
    return path

def backup(path):
    """Work files and logos. config.json (tokens and keys) is deliberately left out."""
    import zipfile
    names = ["customers.csv", "products.csv", "quotes.csv", "sales.csv", "schedule_log.txt", "prefs.json"]
    for folder in ("output", "logos"):
        full = os.path.join(BASE, folder)
        names += [os.path.join(folder, f) for f in os.listdir(full)]
    count = 0
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in names:
            if os.path.isfile(os.path.join(BASE, name)):
                z.write(os.path.join(BASE, name), name); count += 1
    return count

def next_list_number(rows):
    used = [int(r[0]) for r in rows if r and r[0].isdigit()]
    return max(used, default=0) + 1

def quote_filename(number, customer, ext):
    safe = "".join(ch for ch in customer if ch.isalnum() or ch in " -_").strip()[:40] or "زبون"
    return f"قائمة_{number}_{safe}.{ext}"

def export_table(path, title, headers, rows):
    """One sheet to Excel (right-to-left) or CSV, chosen by the file extension."""
    if path.lower().endswith(".csv"):
        import csv
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            csv.writer(f).writerows([headers] + rows)
        return len(rows)
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    book = Workbook(); sheet = book.active; sheet.title = title[:30]; sheet.sheet_view.rightToLeft = True
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
        for cell in sheet[sheet.max_row]:   # a typed name must never run as a formula
            if isinstance(cell.value, str):
                cell.data_type = "s"
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF"); cell.fill = PatternFill("solid", fgColor="254396")
    for column in sheet.columns:
        sheet.column_dimensions[column[0].column_letter].width = 22
    book.save(path)
    return len(rows)

def sales_totals(rows):
    totals = {"IQD": 0.0, "USD": 0.0}
    for r in rows:
        totals[r[5]] += float(r[4])
    return totals
