"""A short, optional story. Each stop has a listening, writing and dialogue goal."""

STOPS = (
    ("У выхода", "Найди выход на посадку и уточни время вылета.", "passport", "practice-gate"),
    ("В город", "Найди автобус до центра и узнай, где выходить.", "bus", "practice-train"),
    ("В отеле", "Заселись и договорись о завтраке.", "badge", "practice-room"),
)
SKILLS = ("listen", "write", "dialogue")
LABELS = ("На слух", "Письмо", "Диалог")
BANDS = ("Короткие фразы", "Обычная речь", "Свободная речь")

# Audio, Russian question, correct meaning, two alternatives, explanation.
LISTEN = (
    (
        ("Gate five, please.", "К какому выходу идти?", "К пятому", "К девятому", "К третьему", "Gate — выход на посадку. Five — пять."),
        ("Your gate has changed from five to nine.", "Какой выход нужен теперь?", "Девятый", "Пятый", "Номер ещё неизвестен", "From указывает на прежний выход, to — на новый."),
        ("Despite the delay, boarding will still take place at gate thirteen.", "Что осталось без изменений?", "Выход на посадку", "Время вылета", "Номер рейса", "Despite значит «несмотря на». Still подчёркивает, что выход остался прежним."),
    ), (
        ("Take the red bus.", "На какой автобус сесть?", "На красный", "На зелёный", "На синий", "Take the bus значит «поехать на автобусе». Red — красный."),
        ("Get off at the second stop after the bridge.", "Где выходить?", "На второй остановке после моста", "Сразу перед мостом", "На первой после моста", "Get off — выйти из транспорта. Считай остановки только после моста — after the bridge."),
        ("This service is running short of its usual destination. Change at Victoria for the city centre.", "Что нужно сделать по дороге в центр?", "Пересесть на Виктории", "Ехать без пересадок", "Сесть на обратный автобус", "Running short здесь означает, что маршрут укорочен. Change at — сделать пересадку на указанной остановке."),
    ), (
        ("Your room is on the third floor.", "На какой этаж подняться?", "На третий", "На второй", "На первый", "Third — третий. Floor здесь означает этаж."),
        ("Breakfast is served from seven until half past ten.", "До скольких можно позавтракать?", "До 10:30", "До 07:30", "До 09:30", "Until указывает конец периода. Half past ten — половина одиннадцатого."),
        ("Breakfast is included on weekdays, but there's a small surcharge at weekends.", "Когда за завтрак придётся доплатить?", "По выходным", "Только по пятницам", "Каждый день", "A surcharge — дополнительная плата. At weekends — по выходным."),
    )
)

# One specified word. Permit common variants without accepting unrelated guesses.
WRITE = (
    (
        ("Where is ___ five?", "Где выход номер пять? Впиши «выход на посадку».", "gate", "Gate ставим перед номером выхода."),
        ("When ___ boarding start?", "Когда начинается посадка? Нужен вспомогательный глагол в Present Simple.", "does", "Boarding — единственное число. После does глагол start остаётся без окончания."),
        ("Has the flight been ___ due to fog?", "Рейс задержан из-за тумана? Поставь delay в нужную форму.", "delayed", "После has been в пассивном залоге нужна третья форма. У delay это delayed."),
    ), (
        ("One ___, please.", "Один билет, пожалуйста. Впиши «билет».", "ticket", "После one ставим ticket в единственном числе."),
        ("Where should I get ___?", "Где мне выйти из автобуса? Дополни get.", "off", "Get on — сесть в автобус, get off — выйти из него."),
        ("I'd rather ___ than take a taxi.", "Я лучше пройдусь пешком, чем возьму такси. Используй walk.", "walk", "После would rather идёт глагол без to. Второй вариант вводим через than."),
    ), (
        ("My room ___, please.", "Ключ от номера, пожалуйста. Впиши «ключ».", "key", "В room key первое слово уточняет, от чего ключ."),
        ("Is breakfast ___?", "Завтрак включён? Используй include.", "included", "Is included — «включён в стоимость». Вопрос начинается с is."),
        ("Would you mind ___ my luggage until six?", "Вы не могли бы оставить у себя мой багаж до шести? Используй keep.", "keeping", "После would you mind нужна форма с -ing. Keep превращается в keeping."),
    )
)

# Prompt, intent, appropriate turn, distractors, reason.
DIALOGUE = (
    (
        ("Can I help you?", "Уточни, где выход номер пять.", "Where is gate five?", "What time is it?", "Here is my ticket.", "Где — where. What time спрашивает о времени."),
        ("Your flight is delayed.", "Узнай новое время вылета.", "When will it leave now?", "Where is my seat?", "Is that my bag?", "When спрашивает о времени, leave — отправляться."),
        ("The connection is very tight.", "Уточни, можно ли перебронировать билет, если опоздаешь.", "Could I rebook if I missed it?", "Is there a seat by the window?", "Would you mind closing the door?", "A tight connection — короткая пересадка. Rebook значит «перебронировать»."),
    ), (
        ("Where are you going?", "Попроси отвезти тебя в центр.", "To the city centre, please.", "At six, please.", "A small one, please.", "To указывает направление. At six отвечает на вопрос о времени."),
        ("This is the last bus.", "Проверь, идёт ли он до вокзала.", "Does it stop at the station?", "How much is a return ticket?", "Is this seat taken?", "Stop at — остановиться в конкретном месте. Station — вокзал или станция."),
        ("The road ahead is closed.", "Узнай, придётся ли ехать в объезд.", "Will we have to take a detour?", "Could I have a receipt?", "How long have you lived here?", "Take a detour — поехать в объезд. Have to говорит о необходимости."),
    ), (
        ("Do you have a reservation?", "Подтверди бронь на имя Ли.", "Yes, under Lee.", "No, thank you.", "Two coffees, please.", "Under Lee — короткий способ сказать, на чьё имя оформлена бронь."),
        ("Breakfast starts at seven.", "Спроси, можно ли взять завтрак с собой.", "Could I get it to go?", "Is there a lift?", "Can I pay by card?", "To go — с собой. It заменяет уже упомянутый завтрак."),
        ("Check-out is at eleven.", "Вежливо попроси выехать позже.", "Would a late check-out be possible?", "May I check in early?", "Could you wake me at eleven?", "Check out — выехать, check in — заселиться. Would … be possible смягчает просьбу."),
    )
)


def exercise(index: int, level: int):
    stop, skill = divmod(index, 3)
    raw = (LISTEN, WRITE, DIALOGUE)[skill][stop][level]
    cue, prompt, answer, *other, note = raw
    return dict(cue=cue, prompt=prompt, answer=answer, options=[answer, *other] if other else [], note=note)
