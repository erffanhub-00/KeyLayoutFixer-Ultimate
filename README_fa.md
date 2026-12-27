![Keylayoutfixer](assets/banner-jellykit.svg)

# KeyLayoutFixer

> [English](README.md)

ابزار تبدیل چیدمان کیبورد فارسی و انگلیسی — ترمینال‌محور و کراس‌پلتفرم (ویندوز، مک، لینوکس). اگر با چیدمان اشتباه تایپ کردی، متن را برمی‌گرداند: `sghl` می‌شود `سلام` و برعکس. اول یه ابزار ترمیناله، با یه اپ کوچیک تری برای تبدیل متن همه‌جا.

[![CI](https://github.com/erffanhub-00/KeyLayoutFixer-Ultimate/actions/workflows/ci.yml/badge.svg)](https://github.com/erffanhub-00/KeyLayoutFixer-Ultimate/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

`sghl` رو تایپ کردی در حالی که چیدمان انگلیسی فعال بود؟ اون `سلام` بود. متن رو هر جایی انتخاب کن، `Ctrl+Shift+K` رو بزن، درست می‌شه. روی ویندوز، مک و لینوکس کار می‌کنه.

## دانلود

باینری‌های مستقل ویندوز، مک و لینوکس توی صفحه [Releases](https://github.com/erffanhub-00/KeyLayoutFixer-Ultimate/releases) هستن — بدون نیاز به پایتون. یا از سورس نصب کن (پایین).

## امکانات

- **تبدیل دوطرفه** — از چیدمان انگلیسی به فارسی و برعکس، با تشخیص خودکار جهت (هر اسکریپتی که غالب باشه برنده‌ست)
- **ابزار ترمینال** — حالت تعاملی، حالت پایپ/ورودی استاندارد (`echo sghl | klf`)، و تک‌ضربه‌ای `--text`
- **حالت تری** — `klf tray` یه آیکون کوچیک توی تسک‌بار/منو بار می‌ذاره؛ هات‌کی سراسری متن انتخاب‌شده رو توی هر برنامه‌ای تبدیل می‌کنه، و `Ctrl+Shift+Z` برش می‌گردونه
- **تاریخچه (اختیاری)** — به‌صورت پیش‌فرض خاموشه؛ اگه فعالش کنی، تبدیل‌ها به‌صورت JSON ذخیره می‌شن، با جست‌وجو و خروجی CSV (`klf history`)
- **نگاشت تاییدشده** — جدول کلید فارسی/انگلیسی با استاندارد ملی ایران ISIRI 9147 بررسی شده، و تبدیل دو بار متن اصلی رو برمی‌گردونه
- **بدون وابستگی برای ابزار ترمینال** — حالت تری به `pystray`، `pynput` و `pyperclip` نیاز داره (`pip install "keylayoutfixer[tray]"`)

## شروع سریع

به پایتون ۳٫۱۰ یا جدیدتر نیاز داره.

```bash
git clone https://github.com/erffanhub-00/KeyLayoutFixer-Ultimate.git
cd KeyLayoutFixer-Ultimate
pip install -e .

klf --text sghl
# سلام

klf --text سلام
# sghl
```

حالت تری (هات‌کی سراسری توی هر برنامه):

```bash
pip install -e ".[tray]"
klf tray
```

## استفاده

### ترمینال

```bash
klf                          # تعاملی: متن رو تایپ کن، Enter تبدیلش می‌کنه
echo sghl | klf              # حالت پایپ: سلام
cat notes.txt | klf > fixed.txt
klf --text sghl              # تک‌ضربه‌ای: سلام
klf sghl                     # همون، به‌عنوان آرگومان
klf --text سلام --to en      # تحمیل جهت: sghl
klf --text sghl --reverse    # تبدیل در جهت مخالف تشخیص خودکار
klf --text sghl --no-history # این تبدیل رو ثبت نکن
```

### تاریخچه

```bash
klf history                  # ۲۰ تبدیل آخر، جدیدترین اول
klf history --limit 0        # همه‌شون
klf history --search سلام    # جست‌وجو در متن اصلی و تبدیل‌شده
klf history --export history.csv
klf history --clear          # اول تایید می‌خواد؛ --yes ردش می‌کنه
```

تاریخچه **به‌صورت پیش‌فرض خاموشه** — هیچی ثبت نمی‌شه تا وقتی خودت صریحاً توی `config.json` مقدار `"keep_history": true` رو بذاری. وقتی فعال باشه، تاریخچه به‌صورت **JSON متن ساده (plaintext)** ذخیره می‌شه (هرکی فایل رو بتونه بخونه، تبدیل‌هات رو می‌بینه؛ روی POSIX پوشه با مجوز `0700` و فایل با `0600` ساخته می‌شه)، پس اگه رمز عبور یا اطلاعات حساس تبدیل می‌کنی فعالش نکن. `"max_history"` تعداد ورودی‌های نگه‌داشته‌شده رو محدود می‌کنه (پیش‌فرض ۲۰۰، حداکثر ۱۰۰۰؛ `0` یعنی هیچی ثبت نشه). تاریخچه توی پوشه داده پلتفرم زندگی می‌کنه (`~/.local/share/keylayoutfixer/history.json` روی لینوکس، `%APPDATA%/KeyLayoutFixer` روی ویندوز، `~/Library/Application Support/KeyLayoutFixer` روی مک). تنظیمات (`config.json`: هات‌کی‌ها، تاریخچه روشن/خاموش، اندازه تاریخچه) توی پوشه کانفیگ متناظرن. هر دو رو می‌شه با `KEYLAYOUTFIXER_DATA_DIR` و `KEYLAYOUTFIXER_CONFIG_DIR` عوض کرد.

### تری

```bash
klf tray
```

متن رو توی هر برنامه‌ای انتخاب کن و `Ctrl+Shift+K` رو بزن (توی `config.json` قابل تنظیمه؛ قالب قدیمی AHK یعنی `^+k` هم قبول می‌شه). `Ctrl+Shift+Z` رو بزن تا برگرده. روی آیکون تری راست‌کلیک کن برای Convert، Undo، Pause و Quit.

### نیازمندی‌ها و محدودیت‌های صادقانه

- پایتون ۳٫۱۰ به بالا روی ویندوز، مک یا لینوکس.
- حالت تری به `pystray`، `pynput`، `pyperclip` و Pillow نیاز داره. روی لینوکس، `pyperclip` به `xclip`، `xsel` یا `wl-copy` نیاز داره، و آیکون تری به سینی سیستم (AppIndicator) نیاز داره؛ توی محیط‌های بدون سینی ممکنه آیکون ظاهر نشه، ولی هات‌کی‌ها باز هم کار می‌کنن.
- تری فقط متن رو مدیریت می‌کنه. اگه کلیپ‌بورد موقع تبدیل عکس یا فایل داشته باشه، اون محتوای غیرمتنی جایگزین می‌شه و برگرداندن فقط متن قبلی رو برمی‌گردونه.
- هات‌کی سراسری و آیکون تری اینجا تست نشدن (توی این محیط نشست دسکتاپ نیست) — روی یه دسکتاپ واقعی ویندوز/مک/لینوکس باید تایید بشن. ابزار ترمینال و جدول نگاشت کاملاً تست شدن (بخش توسعه رو ببین).

## ساختار پروژه

```text
KeyLayoutFixer-Ultimate/
├── keylayoutfixer/
│   ├── __init__.py      # نسخه، API عمومی
│   ├── __main__.py      # python -m keylayoutfixer
│   ├── mapping.py       # جدول کلید ISIRI 9147، هر دو جهت
│   ├── convert.py       # تشخیص جهت + تبدیل
│   ├── cli.py           # ترمینال: تعاملی، پایپ، --text، تاریخچه
│   ├── tray.py          # آیکون تری + هات‌کی سراسری (وابستگی‌های تنبل)
│   ├── config.py        # فایل تنظیمات، نرمال‌سازی هات‌کی
│   └── history.py       # تاریخچه JSON، جست‌وجو، خروجی CSV
├── tests/
│   ├── test_mapping.py  # رفت‌وبرگشت برای هر کاراکتر قابل نگاشت
│   ├── test_convert.py  # تشخیص + تبدیل
│   ├── test_cli.py      # حالت پایپ، --text، دستورهای تاریخچه
│   ├── test_config.py   # تنظیمات + نرمال‌سازی هات‌کی
│   ├── test_history.py  # ذخیره‌سازی، جست‌وجو، خروجی، خرابی
│   └── test_tray.py     # امنیت ایمپورت تری + آیکون (بدون نیاز به دسکتاپ)
├── pyproject.toml
├── CHANGELOG.md
├── CONTRIBUTING.md
├── LICENSE
└── README.md
```

## توسعه

```bash
pip install -e ".[dev]"
python -m pytest -q
```

جدول نگاشت دارایی اصلیه: `tests/test_mapping.py` بررسی می‌کنه که تبدیل دو بار متن اصلی رو برای هر کاراکتر قابل نگاشت برگردونه. هر تغییری به `mapping.py` باید به ISIRI 9147 استناد کنه و اون تست‌ها رو سبز نگه داره. تست‌های تری بدون دسکتاپ با ملایمت رد می‌شن؛ هات‌کی و آیکون تری به تست دستی روی یه ماشین واقعی نیاز دارن.

### باینری مستقل

`klf.py` نقطه ورود PyInstallerـه (پکیج `__main__.py` رو نمی‌شه مستقیم استفاده کرد — ایمپورت نسبی داره):

```bash
pip install -e ".[tray]" pyinstaller
pyinstaller --onefile --name klf --collect-all pystray --collect-all pynput klf.py
```

این یه باینری تک‌فایل `klf` (با حالت تری) توی `dist/` می‌سازه. همون دستور روی رانر ویندوز توی `.github/workflows/release.yml` اجرا می‌شه تا فایل `.exe` ویندوز رو برای ریلیز بسازه.

## لایسنس

MIT — فایل [LICENSE](LICENSE) را ببینید.

---

## Me
[![Telegram](https://img.shields.io/badge/Telegram-erffan__hub-blue?style=for-the-badge&logo=telegram)](https://t.me/erffan_hub)
[![Twitter](https://img.shields.io/badge/Twitter-@Erffanhub__00-000000?style=for-the-badge&logo=x&logoColor=white)](https://x.com/Erffanhub_00)
[![Gist](https://img.shields.io/badge/Gist-Profile-000000?style=for-the-badge&logo=github)](https://gist.github.com/erffanhub-00)
[![Github](https://img.shields.io/badge/Github-Profile-000000?style=for-the-badge&logo=github)](https://github.com/erffanhub-00)
