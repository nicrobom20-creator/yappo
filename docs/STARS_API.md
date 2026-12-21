# Telegram Stars

Карта и СБП по-прежнему идут через RollyPay (`POST /api/billing/checkout`). Stars их не заменяют.

Цены читаются из одного места: `STARS_PRICE_MONTH` (по умолчанию 150) и `STARS_PRICE_YEAR` (по умолчанию 1500). Те же числа уходят в `createInvoiceLink` и в оба ответа ниже.

## Цены

`GET /api/payments/stars/prices`

```json
{"month": 150, "year": 1500}
```

Без авторизации. Те же числа есть в `GET /api/public` в поле `stars`. Поле `prices` там по-прежнему рубли RollyPay.

## Счёт

`POST /api/payments/stars/invoice`

Нужен Bearer-токен ученика из Telegram. Гость без Telegram получит 400.

```json
{"plan": "month"}
```

`plan` — только `month` или `year`.

Ответ ровно:

```json
{"invoice_link": "https://t.me/$..."}
```

Бот вызывает `createInvoiceLink`: валюта `XTR`, `provider_token` пустой, в `prices` одна позиция с суммой из конфига. Месяц передаёт `subscription_period` `2592000` (подписка на 30 дней, продлевается сама). Год — разовый платёж, без `subscription_period`.

Этот запрос **не** включает Premium. Он только создаёт ожидающий счёт.

## Когда включается Premium

Только обработчик `successful_payment` в боте. Он записывает срок и делает `commit` до возврата, чтобы следующий `GET /api/me` уже видел флаг.

`GET /api/me` → поле `premium` (boolean). Пока оплаты не было, `false`.

`pre_checkout_query` проверяет, что это наш счёт Stars, валюта `XTR`, сумма совпадает с выставленной, тариф `month` или `year`, и платит тот Telegram, которому выставили счёт. Иначе бот отвечает отказом с короткой русской причиной. Подтверждение pre-checkout само по себе Premium не даёт.

Повтор того же `telegram_payment_charge_id` срок не продлевает. Новое списание по месячной подписке (`is_recurring`, новое `telegram_payment_charge_id`, `subscription_expiration_date`) двигает срок до этой даты и не короче уже оплаченного RollyPay. Отмена подписки в настройках Telegram новых списаний не присылает: доступ живёт до уже записанной даты. `refunded_payment` и команда админ-бота `/refund <telegram_payment_charge_id>` вызывают `refundStarPayment` и снимают дни этого списания один раз.

В чате `/premium` и `/pricing` показывают Stars и «Карта или СБП». Под вариантами строка: «💡 Удобнее всего оплатить по СБП: быстро и без комиссии Telegram». `/terms` и `/paysupport` описывают подписку, разовый год и возврат.
