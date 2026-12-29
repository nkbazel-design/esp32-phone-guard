# Phone Guard: ESP32 + AI

A desk robot that catches you with your phone. An ESP32-CAM sends pictures to the laptop, a ready-made AI model (YOLOX-S) finds the phone in your hand, and an ESP32-C3 lifts a paper sign and tells you off. It gets angrier every time.

```
ESP32-CAM --USB--> laptop (YOLOX-S) --USB--> ESP32-C3 --> servo (sign) + MAX98357A (speaker)
```

**Parts:** ESP32-CAM with USB base (CH340), ESP32-C3 SuperMini, SG90 servo, MAX98357A amplifier, small speaker (4 or 8 ohm), two USB data cables, a laptop.

**Wiring (ESP32-C3)**

| Part | Pin | ESP32-C3 |
|---|---|---|
| Servo | signal / + / - | GPIO3 / 5V / GND |
| MAX98357A | BCLK / LRC / DIN | GPIO4 / GPIO5 / GPIO6 |
| MAX98357A | VIN / GND | 5V / GND |
| Speaker | + / - | the two amplifier outputs |

**Quick start**
1. Arduino IDE: install the `esp32` boards (3.x). No other library is needed.
2. Upload `Cam_Color` to an **AI Thinker ESP32-CAM**.
3. Upload `Guard_C3` to an **ESP32C3 Dev Module** with **USB CDC On Boot: Enabled**.
4. `pip install -r requirements.txt`, then run `START.bat`. The first run downloads the AI model (36 MB).
5. Take the paper off the servo. Open the servo page, move to the closed position and save it as start, then the open position and save it as end.
6. Put the paper back and press Space to begin.

**Your own voice:** replace the files in `sound/`. They must be WAV, 16 kHz, 16 bit, mono, named `01.wav`, `02.wav` and so on, calm to angry. The four included lines are AI-generated, in Arabic, and the first one says "Nasser".

**Limits:** Tested on Windows 11 with one phone. It needs about four seconds if the phone is only half in the picture. Pictures stay on your laptop: there is no Wi-Fi and no upload. The 60 second test button saves its pictures in `data/test`.

**Credits:** phone detection by [YOLOX](https://github.com/Megvii-BaseDetection/YOLOX) (Apache 2.0, license in `models/LICENSE`).

---

# حارس التلفون (ESP32 + AI)
من [@nasserbazil](https://www.instagram.com/nasserbazil/) على إنستغرام. كل ما تمسك تلفونك وأنت تشتغل، يرفع ورقة ويعصّب عليك أكثر.

## القطع
- ESP32-CAM مع قاعدة USB (CH340)
- ESP32-C3 SuperMini
- سيرفو SG90
- أمبليفاير MAX98357A وسبيكر صغير (4 أو 8 أوم)
- كيبلين USB data ولابتوب

## التوصيل على الـ ESP32-C3
- **السيرفو:** الإشارة على GPIO3، والموجب على 5V، والسالب على GND
- **الأمبليفاير:** BCLK على GPIO4، و LRC على GPIO5، و DIN على GPIO6، و VIN على 5V، و GND على GND
- **السبيكر:** على مخرجين الأمبليفاير

## الخطوات
1. من Arduino IDE نزّل boards `esp32` (3.x). ما في داعي لأي مكتبة ثانية.
2. ارفع `Cam_Color` على لوحة **AI Thinker ESP32-CAM**.
3. ارفع `Guard_C3` على لوحة **ESP32C3 Dev Module**، وفعّل **USB CDC On Boot**.
4. بمجلد المشروع: `pip install -r requirements.txt`، وبعدها شغّل `START.bat`. أول مرة بينزّل موديل الـ AI لحاله (36 ميجا).
5. شيل الورقة عن السيرفو، وافتح «السيرفو والسماعة»، وثبّت مكان الورقة وهي مسكّرة (ستارت) ومفتوحة (إند).
6. رجّع الورقة، واكبس Space عشان يبدأ.

## حط صوتك
بدّل الملفات بمجلد `sound` بأسماء `01.wav` و `02.wav` وهكذا، من الهادي للمعصّب. لازم تكون WAV، 16 kHz، 16 bit، mono. الجمل الموجودة صوت AI، والأولى فيها اسم «ناصر».

## ملاحظات
- مجرّب على Windows 11 وبتلفون واحد. إذا نص التلفون برّا الصورة، ممكن ياخذ حوالي 4 ثواني.
- الصور بتضل على لابتوبك، بدون Wi-Fi وبدون رفع. زر «اختبار 60 ثانية» بيحفظ صوره بمجلد `data/test`.
- كشف التلفون بموديل YOLOX-S الجاهز (Apache 2.0)، والرخصة مرفقة.
