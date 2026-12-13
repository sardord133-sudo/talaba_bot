# Talaba AI — 2-versiya qo'llanmasi

## Nimalar yangi

- 📚 **Referat va kurs ishi.** Reja, boblar va paragraflar bilan yoziladi. Kurs ishi 15–30 sahifa bo'ladi. Natija Word fayl ko'rinishida chatga keladi.
- 🧮 **Masala yechish.** Masalani rasmga olib yuklash yoki matn bilan yozish mumkin. Yechim bosqichma-bosqich ko'rsatiladi.
- 🎨 **Yangi dizayn.** Logotip qo'shildi va **Talaba AI** nomi berildi. Tungi rejim Telegram qorong'i bo'lsa o'zi yoqiladi. Pastki menyuda uchta bo'lim bor: Asosiy, Tarix va Profil.
- 🛠 **Admin panel.** Statistika, hammaga xabar yuborish, majburiy obuna va premium limit qo'shildi.

---

## 1. Fayllarni GitHub'ga yuklash

1. Arxivni oching (o'ng tugma → **Извлечь всё**).
2. GitHub'da `talaba_bot` repongizni oching, so'ng **Add file** → **Upload files** ni bosing.
3. Papka ichidagi **hamma fayllarni** sudrab tashlang. Eski fayllar o'z-o'zidan yangilariga almashadi.
4. **Commit changes** ni bosing.

Render yangi kodni o'zi oladi va 2–5 daqiqada qayta ishga tushadi.

## 2. Ma'lumotlar bazasini ulash (statistika o'chib ketmasligi uchun)

Render'ning bepul serveri qayta ishga tushganda ichidagi fayllarni o'chirib yuboradi. Shuning uchun foydalanuvchilar ro'yxati va statistikani bepul **Neon** bazasida saqlaymiz.

1. **https://neon.tech** saytiga kiring va GitHub orqali ro'yxatdan o'ting.
2. **Create project** ni bosing. Nom bering (masalan `talaba`), region sifatida **Europe (Frankfurt)** ni tanlang.
3. **Connection string** qatoridagi `postgresql://...` bilan boshlanadigan manzilni nusxalang.
4. Render → **Environment** → **+ Add variable** ni bosing:
   - KEY: `DATABASE_URL`
   - VALUE: nusxalangan manzil
5. **Save, rebuild, and deploy** ni bosing.

> Baza ulanmasa ham bot ishlayveradi, faqat server qayta ishga tushganda statistika nolga tushadi.

## 3. Render'dagi Environment qatorlari

| KEY | VALUE | Majburiy |
|---|---|---|
| `BOT_TOKEN` | BotFather bergan token | ✅ |
| `GEMINI_API_KEY` | Google AI Studio kaliti | ✅ |
| `GEMINI_MODEL` | `gemini-3.1-flash-lite` | ✅ |
| `BASE_URL` | `https://talaba-bot-1-yqxj.onrender.com` | ✅ |
| `PYTHON_VERSION` | `3.12.7` | ✅ |
| `DATABASE_URL` | Neon manzili | tavsiya |
| `ADMIN_IDS` | `7989726085` (bir nechta bo'lsa vergul bilan) | ixtiyoriy |
| `APP_NAME` | `Talaba AI` (boshqa nom qo'ysangiz, ilovada o'sha chiqadi) | ixtiyoriy |

## 4. Admin buyruqlari (botda yoziladi)

| Buyruq | Nima qiladi |
|---|---|
| `/admin` | Buyruqlar ro'yxati |
| `/stat` | Statistika: foydalanuvchilar, faollar, so'rovlar, mashhur bo'limlar |
| `/xabar` | Hammaga xabar yuborish (matn, rasm yoki video). Yuborishdan oldin tasdiq so'raladi |
| `/kanal @username` | Majburiy obunani yoqish |
| `/kanal off` | Majburiy obunani o'chirish |
| `/limit 30` | Hamma uchun kunlik limit |
| `/premium ID 100` | Bitta foydalanuvchiga shaxsiy limit berish (Premium) |
| `/premium ID 0` | Premium'ni olib tashlash |
| `/user ID` | Foydalanuvchi haqida ma'lumot |

Statistikani Mini App'dagi **Profil** bo'limida ham ko'rasiz, u faqat adminga ko'rinadi.

### Majburiy obunani yoqish

1. Kanalingiz sozlamalarida **Administratorlar** → **Admin qo'shish** ni tanlang va botingizni (`@talababot_ai`) **admin** qilib qo'shing.
2. Botga `/kanal @kanalingiz` deb yozing.
3. Endi kanalga a'zo bo'lmagan talabaga "Kanalga a'zo bo'ling" oynasi chiqadi.

Bot kanalda admin bo'lmasa, uni a'zolikni tekshira olmaydi. Shunday holatda bot hammani o'tkazib yuboradi, ya'ni ishlashdan to'xtamaydi.
