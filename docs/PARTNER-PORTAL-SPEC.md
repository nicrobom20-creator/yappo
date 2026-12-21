# Partner portal spec

## Original approved spec (mockups approved by owner)
# Партнёрский кабинет Yappo — как это будет работать

1. **Ссылки.** Партнёрская ссылка имеет вид `https://t.me/YappoLang_Bot?start=p_<код>`, у партнёра может быть несколько ссылок (пост, закреп, сторис). Префикс `p_` не пересекается с существующими реферальными ссылками друзей `ref_<код>`. Короткое имя Mini App не зарегистрировано, поэтому ссылка ведёт в бота, а параметр приходит и через `/start`, и через `start_param` Mini App.
2. **Атрибуция.** Партнёр записывается только новому пользователю при первом запуске (как сейчас `referred_by_id` ставится только при создании). Это first-touch: уже существующего ученика чужая ссылка не перепривязывает, более поздняя ссылка тоже ничего не меняет.
3. **Срок.** Предлагаю закрепление навсегда: партнёр получает 50% со всех покупок и продлений приведённого ученика. Альтернатива — 365 дней с регистрации, если владелец хочет ограничить выплаты.
4. **Друзья и партнёры.** Если человек пришёл по ссылке друга `ref_`, работают обычные бонусы (XP и дни Premium). Если по партнёрской `p_`, начисляются деньги партнёру. Один пользователь относится только к одному источнику.
5. **Что считается прибылью.** 50% от чистой выручки: сумма платежа минус комиссия платёжной системы. Для RollyPay (карта/СБП, 199 ₽ в месяц и 1 999 ₽ в год) берём фактическую комиссию из платежа. Для Telegram Stars (150 и 1 500 звёзд) покупку считаем по рублёвой цене тарифа и вычитаем комиссию Telegram и потери при выводе звёзд.
6. **Подарок Premium.** Покупку подарка засчитываем партнёру покупателя, а не того, кто подарок активировал.
7. **Тестовые платежи** (`is_test`) и платежи самого партнёра не учитываются.
8. **Начисление.** При статусе paid создаётся запись начисления: платёж, партнёр, ссылка, сумма, дата окончания удержания. Повторный вебхук не создаёт дубль (по order_id).
9. **Удержание.** 14 дней начисление в статусе «на удержании». Если за это время пришёл возврат или chargeback (RollyPay уже присылает `payment.refunded` и `payment.chargeback`, для Stars есть `apply_stars_refund`), начисление отменяется. Если возврат пришёл после выплаты, сумма вычитается из следующих начислений.
10. **Выплаты.** Партнёр запрашивает выплату от 1 000 ₽, выплаты 1-го и 15-го числа. Способы: карта или СБП в рублях, либо USDT в сети TON по курсу на день выплаты. Перевод делает владелец вручную и отмечает выплату в админке.
11. **Админка.** Новая вкладка «Партнёры» в админском Mini App (@Yappoadmin_bot): заявки партнёров, их выручка и долг, кнопки «Одобрить выплату» и «Отклонить». Доступ как сейчас: только владелец и администраторы.
12. **Защита от накрутки.** Партнёр не может быть сам себе привлечённым; самопокупки и покупки с его платёжных реквизитов не оплачиваются. Подозрительные всплески регистраций с одного устройства или IP и аномальная доля возвратов помечаются, выплаты по ним замораживаются до проверки.
13. **Переходы.** Клик по ссылке считается один раз на пользователя, повторные запуски не накручивают статистику.
14. **Данные.** Новые таблицы: партнёры, партнёрские ссылки, привязки пользователей, начисления, заявки на выплату. У пользователя добавляется поле партнёра рядом с `referred_by_id`.
15. **Цифры на макетах** (суммы, партнёры, каналы) — пример, комиссии платёжных систем взяты условно около 10%, их нужно уточнить у RollyPay и Telegram.


## Owner's approved changes (override the above where they conflict)
1. **Auth: email OR phone number + password.** No Telegram login widget for partners. Password: min 12 chars, strength check, rejected if found in breached-password lists (HIBP k-anonymity range API), hashed with argon2id or bcrypt (bcrypt already in requirements). Rate limiting + lockout after repeated failures. Email confirmed by a 6-digit code sent via SMTP (SMTP_* env vars to be added). Phone confirmed via @YappoLang_Bot contact share (no SMS). Password reset flow.
2. **Admin notifications in @Yappoadmin_bot**: new partner applications (buttons Одобрить / Отклонить) and payout requests (Одобрить / Отклонить / Отмечено оплаченным). Also the «Партнёры» tab in the admin Mini App.
3. **Payout methods**: bank card, СБП, USDT (TON).
4. **Bot**: `/partner` command and a line «Стать партнёром и получать 50%» with the portal link in the bot description; link also in @yappolang description.
5. Terms: 50% of net revenue, lifetime first-touch, `t.me/YappoLang_Bot?start=p_<code>`, 14-day hold, min payout 1 000 ₽, payouts on 1st and 15th manually, owner approves applications, fraud protection.

## Implementation status
- **Done in `39b534c`**: partner ledger — models partners, partner_links, partner_clicks, partner_accruals, partner_payouts; first-touch attribution, net revenue, hold, payouts (`backend/app/partners.py`, `tests/test_partners.py`).
- **Done in `4db550a`**: partner cabinet frontend and admin «Партнёры» tab; endpoints `/api/partners/offer, /auth/widget, /auth/link, /me, /apply, /links, /requisites, /payouts`.
- **Still to do**: replace widget/link auth with email/phone + password (above), partner_logins hardening, admin-bot notifications with buttons, USDT TON requisites if missing, `/partner` command + bot description, tests, deploy.
