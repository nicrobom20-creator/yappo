# Проверка исправлений Yappo

В локальной сборке исправлены пункты 1–13 исходного аудита. Для пункта 14 добавлена вибрация при выборе вкладки. Проверка на устройстве ещё нужна.

## Перед публикацией

- В Telegram на iOS и Android проверить вибрацию, ввод с клавиатуры, запись голоса и отправку открытки в историю.
- Проверить первый урок с подключённой анимацией Rive. Локальная проверка использовала статические иллюстрации.
- Сверить заменённые изображения в `frontend/public/art` и `frontend/public/mascots` с оригиналами, когда они станут доступны. Часть городов использует стилизованные панорамы без конкретных достопримечательностей.
- Проверить доставку напоминания через бота. Сохранение времени и отключение проверены локально.

## Исходный аудит от 15 декабря 2026 года

1. `/pet` (Дом Яппо) — flat payload, screen stuck loading forever.
2. Onboarding (age/consent) not wrapped in `.night` — white text on cream, unreadable.
3. Old `<CityScene language="world"/>` light banner overlaps night screens; `/art/streets-720.webp` returns 404.
4. `.nw > * {position:relative}` breaks absolutely positioned `.nw-bg` / `.nw-shade` on the World screen; «Начать урок» button drifts down.
5. `mistakes_post` records correct answers as mistakes («Мои ошибки»).
6. Missing lesson shows the limit screen instead of a not-found state.
7. `/shop` (гардероб) still in light style.
8. First lesson screen — Rive parrot overlaps content.
9. Postcard caption cut off, poor contrast.
10. Call screen layout and chips.
11. Chest shows a placeholder glyph.
12. Empty states missing for Words and Грамота.
13. Settings: use 24h time and Russian timezone names.
14. Haptic feedback on buttons (Telegram HapticFeedback).
