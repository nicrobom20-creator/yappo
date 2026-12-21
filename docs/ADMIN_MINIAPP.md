# Админ Mini App

@Yappoadmin_bot открывает `WEBAPP_URL/admin` кнопкой меню и кнопкой «Открыть панель» в `/start`. Экран — `AdminScreen`: вкладки «Статистика», «Люди», «Деньги», «Канал».

Вход: `POST /api/auth/admin` с `init_data`. Подпись проверяется сначала `ADMIN_BOT_TOKEN`, затем `BOT_TOKEN`. Дальше те же правила, что у админ-бота: `OWNER_TELEGRAM_ID` или строка в таблице администраторов. Чужой получает `403` и текст «Нет доступа».

`GET /api/admin/stats/days` — семь дней, `{"days": [{"date": "2026-12-07", "count": 1}], "channel": "@yappolang"}`.

`POST /api/admin/channel/preview` и `POST /api/admin/channel/publish` принимают форму `text` и необязательное `photo`. Предпросмотр уходит администратору в личку админ-бота. Публикация — `sendMessage` или `sendPhoto` в `YAPPO_CHANNEL` (по умолчанию `@yappolang`). Каждая отправка пишется в `channel_posts` и в лог.

На Render нужны `ADMIN_BOT_TOKEN`, `OWNER_TELEGRAM_ID`, `WEBAPP_URL` с `https` (иначе кнопку Mini App Telegram не примет) и, если канал другой, `YAPPO_CHANNEL`. Админ-бот должен быть администратором канала, иначе публикация не уйдёт.
