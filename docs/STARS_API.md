# Telegram Stars

Для цифрового Premium в боте и Mini App используются [Telegram Stars](https://core.telegram.org/bots/payments-stars). На самостоятельном сайте основная кнопка предлагает СБП через RollyPay.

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

`plan` принимает `month`, `year` или `gift`. Подарок разовый и стоит как месяц.

Ответ ровно:

```json
{"invoice_link": "https://t.me/$...", "order_id": "yp_..."}
```

Бот вызывает `createInvoiceLink`: валюта `XTR`, `provider_token` пустой, в `prices` одна позиция с суммой из конфига. Месяц передаёт `subscription_period` `2592000` (подписка на 30 дней, продлевается сама). Год — разовый платёж, без `subscription_period`.

Этот запрос **не** включает Premium. Он только создаёт ожидающий счёт.

## Когда включается Premium

Только обработчик `successful_payment` в боте. Он записывает срок и делает `commit` до возврата, чтобы следующий `GET /api/me` уже видел флаг.

`GET /api/me` → поле `premium` (boolean). Пока оплаты не было, `false`.

`pre_checkout_query` проверяет, что это наш счёт Stars, валюта `XTR`, сумма совпадает с выставленной, тариф `month`, `year` или `gift`, и платит тот Telegram, которому выставили счёт. Иначе бот отвечает отказом с короткой русской причиной. Подтверждение pre-checkout само по себе Premium не даёт.

Повтор того же `telegram_payment_charge_id` срок не продлевает. Новое списание по месячной подписке (`is_recurring`, новое `telegram_payment_charge_id`, `subscription_expiration_date`) двигает срок до этой даты и не короче уже оплаченного RollyPay. Отмена подписки в настройках Telegram новых списаний не присылает: доступ живёт до уже записанной даты. `refunded_payment` и команда админ-бота `/refund <telegram_payment_charge_id>` вызывают `refundStarPayment` и снимают дни этого списания один раз.

В чате команды `/premium` и `/pricing` предлагают Stars. По вопросам оплаты работает `/paysupport`.

## Сайт и RollyPay

После входа на сайте `/premium` и `/gift` отправляют `POST /api/billing/checkout` с полями `plan` и `return_to: "web"`. Без второго поля сохраняется прежний возврат в бот. Сумму, валюту и адрес возврата определяет сервер. В настройках основного Telegram-аккаунта можно привязать почту для доступа с других устройств.

Касса открывается в этой же вкладке по HTTPS-ссылке `pay_url`. Покупатель выбирает СБП или карту в RollyPay. Доступность СБП для магазина надо проверить в кабинете провайдера и на его тестовом счёте. Принудительный выбор метода через API не используется.

Значение `paid` в адресе не подтверждает оплату. Клиент проверяет конкретный `order_id` через `POST /api/billing/sync`. Учитываются только заказы вошедшего покупателя. Для подарка `GET /api/gifts?order_id=…` возвращает ссылку после подтверждения. Срок подписки дарителя не меняется. Ручная проверка не создаёт новый счёт.

Проверки без реальных платежей выполняют `backend/tests/test_premium_flow.py`, `backend/tests/test_payments.py`, `backend/tests/test_stars.py` и `qa/checkout.py`.
