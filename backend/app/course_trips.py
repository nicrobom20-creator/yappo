"""Optional city trips. Each row is a request and the local reply, in conversational order."""
from app.course_util import build, chapter, choice, gap, lesson, line, listen, match, speak, story, vocab

# City key, name, starting scene, then title, request chunks, meaning, reply, meaning, note.
TRIPS = {
    "en": ("edinburgh", "Эдинбург", "От вокзала Уэверли поднимемся в Старый город. Сначала найдём выход.",
           [
        ("На вокзале", "Which exit|leads to Princes Street?", "Какой выход ведёт на Принсес-стрит?",
         "Take the second exit.", "Выйди через второй выход.", "Which помогает выбрать один выход из нескольких."),
        ("Подъём к замку", "Is it|uphill all the way?", "Весь путь идёт в гору?",
         "It levels out near the top.", "Ближе к вершине дорога становится ровной.", "Uphill означает движение в гору. All the way — на всём пути."),
        ("У кассы", "Do I need|to book in advance?", "Нужно бронировать заранее?",
         "You can book online.", "Можно забронировать онлайн.", "После need ставим to и глагол. In advance значит «заранее»."),
        ("На фестивале", "Are there|any seats left?", "Остались свободные места?",
         "Only in the front row.", "Только в первом ряду.", "Seats left — оставшиеся места. Для множественного числа вопрос начинается с are there."),
    ]),
    "es": ("seville", "Севилья", "На площади Испании жарко. Найдём тень, а к вечеру отправимся на фламенко.",
           [
        ("Площадь Испании", "¿Hay un banco|a la sombra?", "Есть скамейка в тени?",
         "Sí, junto a la fuente.", "Да, у фонтана.", "Hay спрашивает о наличии. В парке banco может означать скамейку."),
        ("Прогулка по реке", "¿De dónde|sale el barco?", "Откуда отправляется кораблик?",
         "Sale de aquel muelle.", "Он отправляется от того причала.", "De dónde спрашивает об исходной точке, adónde — о направлении."),
        ("На рынке", "¿Me pone|medio kilo de naranjas?", "Можно мне полкило апельсинов?",
         "¿Algo más?", "Что-нибудь ещё?", "В Испании ¿Me pone…? — обычная вежливая просьба к продавцу."),
        ("Фламенко", "¿Cuánto dura|el espectáculo?", "Сколько длится представление?",
         "Dura una hora.", "Оно длится час.", "Cuánto dura — вопрос о длительности. Для вопроса о цене используй cuánto cuesta."),
    ]),
    "fr": ("lyon", "Лион", "На холме Фурвьер хорошая смотровая площадка. Выясним, как туда подняться.",
           [
        ("Фуникулёр", "Où puis-je prendre|le funiculaire ?", "Где можно сесть на фуникулёр?",
         "La station est en face.", "Станция напротив.", "Puis-je — вежливая вопросительная форма от pouvoir."),
        ("На холме", "On peut voir|la ville d’ici ?", "Отсюда видно город?",
         "Oui, depuis la terrasse.", "Да, с террасы.", "D’ici означает «отсюда». В разговоре вопрос часто передают одной интонацией."),
        ("Старый Лион", "Ce passage|est ouvert au public ?", "Этот проход открыт для посетителей?",
         "Seulement le matin.", "Только утром.", "Ce ставим перед существительным мужского рода, начинающимся с согласного."),
        ("У кондитера", "Je voudrais|une part de tarte aux pralines.", "Я хотел бы кусок пирога с пралине.",
         "Sur place ou à emporter ?", "Здесь или с собой?", "Une part de — порция или кусок. Je voudrais смягчает просьбу."),
    ]),
    "de": ("hamburg", "Гамбург", "В порту Гамбурга много причалов. Уточним, где останавливается наш паром.",
           [
        ("Порт", "An welcher Brücke|hält die Fähre?", "У какого причала останавливается паром?",
         "An Brücke drei.", "У третьего причала.", "В порту Brücke может обозначать причал. Вопрос о месте требует дательного падежа."),
        ("На палубе", "Darf ich|mein Fahrrad mitnehmen?", "Можно взять с собой велосипед?",
         "Ja, stellen Sie es hier ab.", "Да, оставьте его здесь.", "После darf инфинитив mitnehmen стоит в конце и сохраняет приставку."),
        ("Шпайхерштадт", "Wie weit ist es|bis zum Museum?", "Далеко ли до музея?",
         "Nur fünf Minuten zu Fuß.", "Всего пять минут пешком.", "Wie weit — вопрос о расстоянии. Zum объединяет zu и dem."),
        ("На концерте", "Wo ist|die Garderobe?", "Где гардероб?",
         "Gleich hinter der Treppe.", "Сразу за лестницей.", "Hinter с дательным падежом указывает место. Die Treppe становится der Treppe."),
    ]),
    "it": ("venice", "Венеция", "В Венеции по воде ходит городской транспорт. Купим билет на вапоретто и доберёмся до Риальто.",
           [
        ("У канала", "Dove si compra|il biglietto per il vaporetto?", "Где купить билет на вапоретто?",
         "All’edicola.", "В газетном киоске.", "Si compra позволяет спросить, где что-то покупают, без указания покупателя."),
        ("На остановке", "Questa linea|ferma a Rialto?", "Этот маршрут останавливается у Риальто?",
         "Sì, è la prossima fermata.", "Да, это следующая остановка.", "Linea — маршрут, fermata — остановка. Questa согласуется с linea."),
        ("Мост Риальто", "Mi può fare|una foto?", "Можете меня сфотографировать?",
         "Certo, si metta qui.", "Конечно, встаньте здесь.", "Mi указывает, кого фотографируют. Può — вежливое обращение к одному человеку."),
        ("Мастерская", "È fatto|a mano?", "Это сделано вручную?",
         "Sì, è vetro di Murano.", "Да, это муранское стекло.", "A mano означает «вручную». Для предмета женского рода скажи è fatta a mano."),
    ]),
    "zh": ("xian", "Сиань", "Пройдём по городской стене Сианя, а потом заглянем в лапшичную.",
           [
        ("Южные ворота", "从哪里|可以上城墙？", "Где можно подняться на городскую стену?",
         "从南门上去。", "Поднимись со стороны Южных ворот.", "从 указывает исходную точку. 上 здесь означает «подниматься»."),
        ("Велопрокат", "租自行车|一小时多少钱？", "Сколько стоит час проката велосипеда?",
         "一小时二十元。", "Двадцать юаней в час.", "租 значит «брать напрокат». 一小时 задаёт продолжительность."),
        ("В лапшичной", "可以|少放一点辣椒吗？", "Можно положить чуть меньше острого перца?",
         "可以，没问题。", "Да, без проблем.", "少放一点 — положить немного меньше. Вопрос с 吗 звучит как просьба."),
        ("К Колокольной башне", "去钟楼|在哪一站下车？", "На какой остановке выйти, чтобы попасть к Колокольной башне?",
         "在下一站下车。", "Выйди на следующей остановке.", "下车 значит «выйти из транспорта». 哪一站 — «какая остановка»."),
    ]),
}

PINYIN = (
    "Cóng nǎlǐ kěyǐ shàng chéngqiáng?", "Zū zìxíngchē yì xiǎoshí duōshao qián?",
    "Kěyǐ shǎo fàng yìdiǎn làjiāo ma?", "Qù Zhōnglóu zài nǎ yí zhàn xià chē?",
)


def city_trip(code, index):
    key, name, intro, rows = TRIPS[code]
    cid = f"{code}-{key}-workshop"
    joiner = "" if code == "zh" else " "
    requests = [q.replace("|", joiner) for _, q, *_ in rows]
    nodes = [story(f"{cid}-story", cid, f"Первый день · {name}", [
        line("mascot", intro), line("npc", requests[0]), line("mascot", rows[0][2]),
    ])]
    for i, (title, chunks, ru, reply, translation, note) in enumerate(rows):
        phrase = requests[i]
        card = vocab(phrase, ru, phrase + " — " + reply, ru + " — " + translation, PINYIN[i] if code == "zh" else "")
        hear = listen(reply, [row[4] for row in rows], i, reply + " — " + translation, "Что ответил собеседник?")
        arrange = build(ru, chunks.split("|"), [rows[(i + 1) % len(rows)][1].split("|")[0]])
        if i == 0:
            steps = [card, arrange, hear]
        elif i == 1:
            # Work backwards from the answer, then reconstruct the request.
            endings = list(dict.fromkeys(row[1].split("|")[-1] for row in rows))
            first, last = chunks.split("|")
            fill = gap(first + joiner + "____", endings, endings.index(last), note, ru=ru)
            steps = [hear, card, fill]
        elif i == 2:
            ask = choice(f"Выбери реплику со смыслом «{ru}»", requests, i, note, title)
            steps = [ask, hear, card, arrange]
        else:
            # Only the last stop asks about the three places already visited.
            recall = match(f"{name} · вспомни три предыдущие остановки",
                           [(requests[j], rows[j][2]) for j in range(i)])
            steps = [recall, card, hear, arrange]
        nodes.append(lesson(f"{cid}-{i+1}", cid, title, "conversation", [*steps, speak(phrase, ru, note)]))
    result = chapter(cid, index, name, intro, "Один день в городе", "Заверши четыре разговора.",
                     nodes, city=key, city_name=name)
    result["optional"] = True
    return result
