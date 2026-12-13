# Talaba Yordamchi — ishga tushirish qo'llanmasi

Bu bot Telegram ichida **Mini App** ko'rinishida ochiladi va talabalarga quyidagilarda yordam beradi:

| Bo'lim | Nima qiladi |
|---|---|
| 📝 Mustaqil ish | Reja, kirish, asosiy qism, xulosa va adabiyotlar bilan **Word fayl** yozib beradi (muqova sahifasi bilan) |
| 📊 Slayd tayyorlash | Mavzu bo'yicha **PowerPoint** taqdimot (3 xil ko'k rang uslubi) |
| 🔎 Ma'lumot topish | Istalgan savolga batafsil javob |
| 📒 Konspekt | Uzun matnni qisqa konspektga aylantiradi |
| ✅ Test sinovi | Mavzu bo'yicha interaktiv test, natija va izohlar bilan |
| 🌐 Tarjimon | O'zbek, rus va ingliz tillari orasida tarjima |

Hammasi **bepul** xizmatlarda ishlaydi. Taxminan 20–30 daqiqa vaqt ketadi.

---

## 1-qadam. Bot ochish (Telegram)

1. Telegram'da **@BotFather** ga kiring.
2. `/newbot` deb yozing.
3. Botga nom bering (masalan: `Talaba Yordamchi`).
4. Username bering, u `bot` bilan tugashi kerak (masalan: `talaba_yordamchi_uz_bot`).
5. BotFather sizga **token** beradi (`1234567890:AAH...` ko'rinishida). Uni saqlab qo'ying.

> ⚠️ Tokenni hech kimga bermang va hech qayerga (chatlar, guruhlar) yubormang. Kimda token bo'lsa, bot o'shaniki bo'ladi.

## 2-qadam. AI kalitini olish (Google Gemini, bepul)

1. **https://aistudio.google.com/apikey** saytiga Google akkauntingiz bilan kiring.
2. **Create API key** tugmasini bosing.
3. Chiqqan kalitni (`AIza...` bilan boshlanadi) saqlab qo'ying.

> Bepul tarifda kunlik so'rovlar soni cheklangan. Bot har bir talabaga kuniga 20 ta so'rov beradi (`DAILY_LIMIT` orqali o'zgartirsa bo'ladi).

## 3-qadam. Kodni GitHub'ga joylash

1. **https://github.com** da ro'yxatdan o'ting.
2. Yuqori o'ng burchakdagi **+** → **New repository** ni bosing. Nom bering (masalan: `talaba-bot`), so'ng **Create repository**.
3. **uploading an existing file** havolasini bosing.
4. Arxivdan chiqargan papkadagi **hamma fayllarni** (`app.py`, `ai.py`, `files.py`, `requirements.txt`, `render.yaml`, `webapp` papkasi) sudrab tashlang.
5. **Commit changes** ni bosing.

> `.env` faylini GitHub'ga **yuklamang**, chunki unda token bo'ladi.

## 4-qadam. Serverga joylash (Render, bepul)

1. **https://render.com** ga GitHub akkauntingiz bilan kiring.
2. **New +** → **Web Service** → GitHub'dagi `talaba-bot` reponi tanlang.
3. Sozlamalarni quyidagicha qiling:
   - **Runtime:** Python
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `python app.py`
   - **Instance Type:** Free
4. **Environment Variables** bo'limiga quyidagilarni qo'shing:

   | Nomi | Qiymati |
   |---|---|
   | `BOT_TOKEN` | BotFather bergan token |
   | `GEMINI_API_KEY` | Google AI Studio kaliti |
   | `PYTHON_VERSION` | `3.12.7` |
   | `BASE_URL` | hozircha bo'sh qoldiring |

5. **Create Web Service** ni bosing. Bir necha daqiqada sayt manzili paydo bo'ladi, masalan: `https://talaba-bot-ab12.onrender.com`
6. Shu manzilni nusxalang va **Environment** bo'limiga qaytib `BASE_URL` ga yozing (oxirida `/` belgisisiz).
7. **Save Changes** ni bosing, server o'zi qayta ishga tushadi.

## 5-qadam. Tekshirish

1. Telegram'da botingizni oching va `/start` yozing.
2. **📚 Ilovani ochish** tugmasini bosing. Ko'k rangli ilova ochiladi.
3. Masalan, «Slayd tayyorlash» bo'limiga mavzu yozing → **PowerPoint faylni olish** tugmasini bosing. Fayl shu chatga keladi.

Pastki chap burchakda **Ochish** tugmasi ham paydo bo'ladi. U ham ilovani ochadi.

---

## Ko'p uchraydigan muammolar

**Bot javob bermayapti.** Render'ning bepul serveri 15 daqiqa ishlatilmasa «uxlab qoladi». Birinchi xabarga javob 30–60 soniyada keladi, keyin tez ishlaydi. Server doim yoniq turishi uchun Render'da pullik tarifni ($7/oy) tanlash yoki **https://uptimerobot.com** da `BASE_URL/health` manzilini har 5 daqiqada tekshiradigan bepul monitor qo'yish mumkin.

**Ilovada «Ilovani Telegram bot orqali oching» yozuvi chiqyapti.** Ilovani brauzerda emas, bot ichidagi tugma orqali oching.

**«AI bilan bog'lanib bo'lmadi».** Render → **Logs** bo'limiga qarang. Ko'pincha `GEMINI_API_KEY` noto'g'ri bo'ladi. Agar logda model topilmadi degan xato chiqsa, `GEMINI_MODEL` o'zgaruvchisiga AI Studio'da ko'rsatilgan yangi model nomini yozing.

**«Bugungi limit tugadi».** `DAILY_LIMIT` qiymatini oshiring. Hisob server qayta ishga tushganda nolga qaytadi.

## Kompyuterda sinash (ixtiyoriy)

```bash
pip install -r requirements.txt
cp .env.example .env      # keyin .env ichini to'ldiring, MODE=polling qiling
python app.py
```

Telegram Mini App faqat `https://` manzilda ochiladi. Shuning uchun kompyuterda sinaganda ilovani ochish uchun `ngrok` kabi dastur kerak bo'ladi. Oddiyroq yo'li esa darhol Render'ga joylash.

## Fayllar tuzilishi

```
app.py          — bot va server (Telegram + API)
ai.py           — AI bilan ishlash va har bir bo'lim uchun ko'rsatmalar
files.py        — Word va PowerPoint fayllarini yasash
webapp/index.html — Mini App (dizayn va hamma oynalar)
requirements.txt, render.yaml, .env.example
```

Ranglarni o'zgartirish: `webapp/index.html` faylining boshidagi `--blue` qiymatlarini, slayd ranglari uchun esa `files.py` dagi `THEMES` qismini tahrirlang.
