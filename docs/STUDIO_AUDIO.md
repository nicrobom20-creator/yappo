# Графика и музыка Yappo

## Как устроен звук

Оригинальная тема «Night Walk» длится 80 секунд. Электропиано, колокольчики, бас и перкуссия синтезируются в скрипте, сторонних семплов нет. В приложении используется один локальный стереофайл MP3 с частотой 32 кГц и битрейтом 96 кбит/с.

Кнопка с нотой находится на карте. В настройках можно выбрать громкость. По умолчанию музыка включена на 35% шкалы. Значения `yappo_music` и `yappo_music_level` сохраняются на устройстве. Общий выключатель звука `yappo_muted` имеет приоритет.

- `frontend/src/lib/music.ts` загружает файл после нажатия кнопки или касания на разрешённых экранах, когда пользователь завершил знакомство с приложением. Вызов Web Audio не блокирует уроки.
- На время озвучки и захвата микрофона каждый вызов получает собственную паузу в `speech.ts`. При переходе в урок или звонок, сворачивании Telegram и скрытии страницы воспроизведение также приостанавливается.
- Короткая пауза сохраняет позицию. Через 45 секунд контекст освобождается, при возврате мелодия начинается заново. Выключение музыки сразу освобождает память. Ошибка загрузки даёт задержку в 15 секунд перед следующей попыткой по действию пользователя.

## Как устроена графика

На телефоне не требуется 3D-движок. Blender рендерит сцены заранее. Компонент `StudioCharacter` выбирает строку в текстуре 3072 × 1280 по состоянию спутника. В каждой строке 12 кадров размером 256 × 256. В порядке сверху вниз идут приветствие, речь, ожидание, слушание и радость. В списках и при сокращённом движении загружается одиночная поза. Если WebP недоступен, используется SVG.

В `studioAnchors.ts` хранятся координаты глаз, угол наклона головы и точка крепления воротника в каждом кадре. Яппо и кролик используют свои пропорции, остальные четыре модели имеют общую основу. Одежда привязана к этим точкам. Таблица `wardrobePieces.json` определяет порядок 29 предметов и общей основы для городских значков в одной текстуре. При изменении камеры или анимации обновляйте координаты и изображения вместе.

В `frontend/public/art` находятся 26 панорам городов и два общих фона. Основная лондонская сцена сохраняет прежнюю иллюстрацию `journey/street.webp`. Новая лондонская панорама используется как запасная на карте. Файлы сундука, замка и монеты расположены в `frontend/public/journey`.

## Повторная сборка

Готовые WebP, MP3 и таблицы входят в репозиторий. Для обычной сборки фронтенда достаточно Node.js и npm. Для замены графики понадобятся Blender 4.3 с Cycles и FFmpeg с libwebp, а для музыки также Python с NumPy и SciPy и FFmpeg с libmp3lame. Команды выполняются из корня репозитория в Bash. Используйте пустую временную папку, поскольку скрипты не перезаписывают исходные .blend.

```bash
set -eu
stage=$(mktemp -d)
export THREADS=4
blender -b -t "$THREADS" --python-exit-code 1 -P frontend/scripts/model-yappo.py -- "$stage/yappo.blend"
for id in cat bear fox bunny lumi; do
  blender -b -t "$THREADS" --python-exit-code 1 -P frontend/scripts/model-friends.py -- "$id" "$stage/$id.blend"
done
for id in yappo cat bear fox bunny lumi; do
  bash frontend/scripts/render-yappo.sh "$stage/$id.blend" "$stage/$id" "$id"
  cp "$stage/$id/"*.webp frontend/public/mascots/
done
blender -b -t "$THREADS" --python-exit-code 1 -P frontend/scripts/studio-anchors.py -- "$stage"
(cd frontend && bash scripts/render-wardrobe.sh "$stage/wearable")
blender -b -t "$THREADS" --python-exit-code 1 -P frontend/scripts/model-cities.py -- "$stage/cities"
blender -b -t "$THREADS" --python-exit-code 1 -P frontend/scripts/model-treasures.py -- "$stage/props"
bash frontend/scripts/pack-world.sh "$stage" frontend/public
python frontend/scripts/night-walk.py
(cd frontend && npm run build)
```

## Проверки

Запустите локальный демосервер с отдельной тестовой БД и собранным `frontend/dist` на порту 3033, как в CI. Тесты Playwright используют Chromium. Для отдельных проверок выполните следующие команды.

```bash
python qa/run_mobile.py studio_assets
python qa/run_mobile.py companions
python qa/run_mobile.py cities
python qa/run_mobile.py music
python qa/run_mobile.py voice
```

Перед публикацией стоит проверить в Telegram на реальных iPhone и Android первое касание, переключение на Bluetooth, выдачу разрешения на микрофон, возврат из звонка, сворачивание и восстановление звука после прерывания. Эмуляция в Chromium не воспроизводит все особенности аудиосессий этих устройств.
