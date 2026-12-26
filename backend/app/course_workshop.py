"""Optional practice in the existing Живые ситуации city. | marks a phrase boundary."""
from app.course_util import build, chapter, exchange, lesson, line, listen, speak, story, vocab

# Situation, communicative goal, two meanings. The turns are shared with roleplay.
TOPICS = [
    ("gate", "Аэропорт", "Уточни выход и время посадки", "Где выход номер пять?", "Когда начинается посадка?"),
    ("room", "Отель", "Узнай условия проживания", "Завтрак включён?", "До скольких можно позавтракать?"),
    ("menu", "Ресторан", "Попроси блюдо без лука", "Можно без лука?", "Тогда я возьму суп."),
    ("train", "Поездка", "Купи билет и проверь маршрут", "Мне нужен билет до центра.", "Нужно делать пересадку?"),
    ("class", "На занятии", "Уточни задание и срок", "Какую главу нужно прочитать?", "Нужно закончить к пятнице?"),
    ("meeting", "Деловая встреча", "Согласуй перенос встречи", "Можем перенести встречу?", "Как насчёт четверга утром?"),
    ("job", "Собеседование", "Расскажи о своих навыках", "Мне нравится работать в команде.", "Я умею объяснять сложные вещи."),
    ("weekend", "Выходной", "Предложи прогулку и договорись о месте", "Хочешь прогуляться?", "Встретимся у парка?"),
]


def daily_topic_index(day) -> int:
    """The practice and its Telegram invitation use the same local calendar day."""
    return day.toordinal() % len(TOPICS)


# Opening, learner turn, reply, follow-up, closing, teaching note.
DIALOGUES = {
    "it": [
        ("Posso aiutarla?", "Dov’è|il gate cinque?", "A sinistra.", "Quando inizia|l’imbarco?", "Fra venti minuti.", "Dov’è объединяет dove и è. Quando вводит вопрос о времени."),
        ("Ha domande?", "La colazione|è inclusa?", "Sì.", "Fino a che ora|si può fare colazione?", "Fino alle dieci.", "Inclusa согласуется с colazione. Fino a указывает предел."),
        ("Ha scelto?", "Si può avere|senza cipolla?", "Per la zuppa sì.", "Allora prendo|la zuppa.", "Va bene.", "Senza значит «без». Prendo употребляют при заказе."),
        ("Dove va?", "Mi serve un biglietto|per il centro.", "Prenda la linea blu.", "Devo|cambiare treno?", "No, è diretto.", "После devo нужен инфинитив cambiare."),
        ("Ci sono domande?", "Quale capitolo|dobbiamo leggere?", "Il terzo.", "Dobbiamo finire|entro venerdì?", "Sì.", "Entro указывает крайний срок."),
        ("Ci vediamo martedì.", "Possiamo|spostare la riunione?", "Certo. Quando?", "Che ne dice|di giovedì mattina?", "Perfetto.", "Che ne dice di — вежливый способ предложить вариант."),
        ("Che cosa le piace fare?", "Mi piace|lavorare in squadra.", "Qual è il suo punto forte?", "So spiegare|cose complesse.", "Per esempio?", "So с инфинитивом означает умение."),
        ("Hai programmi?", "Ti va|di fare una passeggiata?", "Sì, dove ci vediamo?", "Ci vediamo|vicino al parco?", "A dopo!", "Vicino a с il даёт vicino al."),
    ],
    "en": [
        ("Can I help you?", "Where is|gate five?", "It's on your left.", "When does|boarding start?", "In twenty minutes.", "После does смысловой глагол start остаётся без окончания -s."),
        ("Do you have any questions?", "Is breakfast|included?", "Yes, in the lobby café.", "How late do you|serve breakfast?", "Until ten.", "How late спрашивает о конечном времени, а не о начале."),
        ("Are you ready to order?", "Could I have it|without onions?", "We can make the soup without onions.", "Then I'll have|the soup.", "Of course.", "Without означает «без». В заказе I'll have значит «я возьму»."),
        ("Where are you going?", "I need a ticket|to the city centre.", "Take the blue line.", "Do I need|to change trains?", "No, it's direct.", "После need ставим to перед глаголом change."),
        ("Any questions about the reading?", "Which chapter|should we read?", "Chapter three.", "Do we need to finish|by Friday?", "Yes, please.", "By Friday задаёт крайний срок. Until Friday описывает длительность."),
        ("Let's meet on Tuesday.", "Could we|reschedule the meeting?", "Sure. When are you free?", "How about|Thursday morning?", "That works.", "How about вводит предложение. После него можно сразу назвать время."),
        ("What do you enjoy?", "I enjoy|working in a team.", "What are you good at?", "I can explain|complex things.", "Can you give an example?", "После enjoy нужна форма на -ing. После can нужен глагол без to."),
        ("Any plans for today?", "Do you want|to go for a walk?", "Sure! Where shall we meet?", "Shall we meet|by the park?", "See you there!", "Shall we предлагает общее действие. By здесь значит «рядом с»."),
    ],
    "es": [
        ("¿En qué puedo ayudarle?", "¿Dónde está|la puerta cinco?", "A la izquierda.", "¿Cuándo empieza|el embarque?", "En veinte minutos.", "Для местоположения выхода используй está. Cuándo спрашивает о времени."),
        ("¿Alguna pregunta?", "¿Está incluido|el desayuno?", "Sí, en la cafetería.", "¿Hasta qué hora|se puede desayunar?", "Hasta las diez.", "Hasta qué hora обозначает «до которого часа»."),
        ("¿Qué va a tomar?", "¿Puede ser|sin cebolla?", "La sopa puede ser sin cebolla.", "Entonces tomaré|la sopa.", "Muy bien.", "Sin указывает, какой ингредиент убрать. Tomaré подходит для заказа."),
        ("¿Adónde va?", "Necesito un billete|al centro.", "Tome la línea azul.", "¿Tengo que|hacer transbordo?", "No, es directo.", "Al объединяет a и el. Tener que перед глаголом означает необходимость."),
        ("¿Alguna duda?", "¿Qué capítulo|tenemos que leer?", "El tercero.", "¿Hay que terminar|para el viernes?", "Sí.", "Para el viernes указывает срок. Hay que не называет исполнителя."),
        ("Nos vemos el martes.", "¿Podemos|cambiar la fecha de la reunión?", "Claro. ¿Cuándo?", "¿Qué tal|el jueves por la mañana?", "Perfecto.", "Для части дня используй por la mañana. Дни недели пишутся со строчной буквы."),
        ("¿Qué te gusta hacer?", "Me gusta|trabajar en equipo.", "¿Qué sabes hacer bien?", "Sé explicar|cosas complicadas.", "¿Por ejemplo?", "Saber с инфинитивом означает умение. Sé — форма первого лица."),
        ("¿Tienes planes?", "¿Quieres|dar un paseo?", "Sí. ¿Dónde quedamos?", "¿Quedamos|junto al parque?", "¡Hasta luego!", "Quedar в вопросе о месте значит «договориться о встрече»."),
    ],
    "fr": [
        ("Je peux vous aider ?", "Où est|la porte cinq ?", "À gauche.", "Quand commence|l’embarquement ?", "Dans vingt minutes.", "Où спрашивает о месте, quand — о времени."),
        ("Vous avez des questions ?", "Le petit déjeuner|est inclus ?", "Oui, au café.", "Jusqu’à quelle heure|peut-on prendre le petit déjeuner ?", "Jusqu’à dix heures.", "Jusqu’à указывает границу времени. В вопросе peut-on нужен дефис."),
        ("Vous avez choisi ?", "C’est possible|sans oignons ?", "Oui, pour la soupe.", "Alors je vais prendre|la soupe.", "Très bien.", "Sans значит «без». Je vais prendre — обычная форма заказа."),
        ("Vous allez où ?", "Il me faut un billet|pour le centre-ville.", "Prenez la ligne bleue.", "Est-ce que je dois|changer de train ?", "Non, c’est direct.", "После dois следует инфинитив changer."),
        ("Des questions ?", "Quel chapitre|doit-on lire ?", "Le troisième.", "Il faut finir|pour vendredi ?", "Oui.", "Quel согласуется с chapitre. Pour vendredi обозначает срок."),
        ("On se voit mardi.", "Peut-on|déplacer la réunion ?", "Oui. Quand ?", "Pourquoi pas|jeudi matin ?", "Ça me va.", "Pourquoi pas здесь предлагает вариант. Для конкретного четверга артикль не нужен."),
        ("Qu’est-ce qui vous plaît ?", "J’aime|travailler en équipe.", "Quel est votre point fort ?", "Je sais expliquer|des choses complexes.", "Un exemple ?", "Savoir с инфинитивом передаёт умение что-то делать."),
        ("Tu fais quoi aujourd’hui ?", "Tu veux|te promener ?", "Oui, où ?", "On se retrouve|près du parc ?", "D’accord !", "Près de означает «рядом с». De и le вместе дают du."),
    ],
    "de": [
        ("Kann ich Ihnen helfen?", "Wo ist|Gate fünf?", "Links.", "Wann beginnt|das Boarding?", "In zwanzig Minuten.", "В вопросе с wo или wann личная форма глагола стоит на втором месте."),
        ("Haben Sie Fragen?", "Ist das Frühstück|inbegriffen?", "Ja, im Café.", "Bis wann|kann man frühstücken?", "Bis zehn Uhr.", "Bis wann спрашивает о конце периода. Инфинитив frühstücken стоит в конце."),
        ("Was möchten Sie?", "Geht das|ohne Zwiebeln?", "Bei der Suppe geht das.", "Dann nehme ich|die Suppe.", "Sehr gern.", "После dann сначала идёт глагол nehme, затем подлежащее ich."),
        ("Wohin fahren Sie?", "Ich brauche eine Fahrkarte|ins Zentrum.", "Nehmen Sie die blaue Linie.", "Muss ich|umsteigen?", "Nein, Sie fahren direkt.", "Ins объединяет in и das. После muss инфинитив остаётся в конце."),
        ("Gibt es Fragen?", "Welches Kapitel|sollen wir lesen?", "Kapitel drei.", "Müssen wir bis Freitag|fertig sein?", "Ja.", "Kapitel среднего рода, поэтому welches. Bis Freitag указывает срок."),
        ("Wir treffen uns am Dienstag.", "Können wir den Termin|verschieben?", "Gern. Wann?", "Wie wäre es|am Donnerstagvormittag?", "Das passt.", "Wie wäre es — вежливое предложение. Перед днём ставим am."),
        ("Was machen Sie gern?", "Ich arbeite gern|im Team.", "Was können Sie gut?", "Ich kann komplizierte Dinge|erklären.", "Zum Beispiel?", "Gern показывает, что действие нравится. Kann описывает умение."),
        ("Hast du heute schon etwas vor?", "Möchtest du|spazieren gehen?", "Ja. Wo treffen wir uns?", "Treffen wir uns|am Park?", "Bis gleich!", "Sich treffen требует возвратного местоимения. Для wir нужна форма uns."),
    ],
    "zh": [
        ("需要帮忙吗？", "五号登机口|在哪里？", "在左边。", "什么时候|开始登机？", "二十分钟后。", "在哪里 спрашивает о месте. 什么时候 перед глаголом спрашивает о времени."),
        ("还有什么问题吗？", "房费|含早餐吗？", "含早餐。", "早餐|供应到几点？", "到十点。", "到 обозначает конечную точку. 几点 — вопрос о времени на часах."),
        ("您想点什么？", "可以|不放洋葱吗？", "汤里可以不放。", "那我|要一份汤。", "好的。", "不放 значит «не добавлять». 份 — счётное слово для порции."),
        ("您去哪儿？", "我需要一张|去市中心的票。", "请坐蓝线。", "需要|换乘吗？", "不用，直达。", "张 используют для билетов. Описание маршрута с 的 ставят перед 票."),
        ("有问题吗？", "我们要读|哪一章？", "第三章。", "最晚要在周五|读完吗？", "对。", "完 после 读 показывает завершение чтения. 最晚 означает «самое позднее»."),
        ("我们周二开会吧。", "我们可以|改一下开会时间吗？", "可以。什么时候？", "周四上午|怎么样？", "没问题。", "一下 смягчает просьбу. 怎么样 в конце предлагает вариант."),
        ("你喜欢什么样的工作？", "我喜欢|团队合作。", "你擅长什么？", "我能把复杂的事情|解释清楚。", "能举个例子吗？", "把 выносит объект перед действием. 清楚 описывает результат объяснения."),
        ("今天有什么安排？", "你想|去散步吗？", "好啊！在哪儿见？", "我们在公园旁边|见面好吗？", "好，一会儿见！", "Место с 在 ставят перед глаголом. 好吗 в конце приглашает согласиться."),
    ],
}

READINGS = [
    "Wǔ hào dēngjīkǒu zài nǎlǐ?", "Fángfèi hán zǎocān ma?",
    "Kěyǐ bú fàng yángcōng ma?", "Wǒ xūyào yì zhāng qù shìzhōngxīn de piào.",
    "Wǒmen yào dú nǎ yì zhāng?", "Wǒmen kěyǐ gǎi yíxià kāihuì shíjiān ma?",
    "Wǒ xǐhuan tuánduì hézuò.", "Nǐ xiǎng qù sànbù ma?",
]


PASSPORT = {
    "zh": ("请出示您的护照。", "这是我的护照。", "您来这里做什么？", "我来旅游。", "欢迎！"),
    "it": ("Il passaporto, per favore.", "Ecco il mio passaporto.", "Motivo del viaggio?", "Sono qui per turismo.", "Buon soggiorno!"),
    "es": ("Su pasaporte, por favor.", "Aquí tiene mi pasaporte.", "¿Cuál es el motivo de su viaje?", "Vengo de turismo.", "¡Buen viaje!"),
    "de": ("Ihren Reisepass, bitte.", "Hier ist mein Reisepass.", "Was ist der Grund Ihrer Reise?", "Ich mache hier Urlaub.", "Schönen Urlaub!"),
    "fr": ("Votre passeport, s’il vous plaît.", "Voici mon passeport.", "Quel est le but de votre voyage ?", "Je suis en vacances.", "Bon séjour !"),
}


# Use the actual replies from each language's script. These small decisions
# are also usable without audio in the server-graded comprehension check.
# Goals for both turns, line to read, decision, options, feedback.
DECISIONS = {
    "gate": ("Спроси, где выход № 5.", "Теперь уточни время посадки.", "closing",
             "Сейчас 14:10. Когда начнётся посадка?", ("В 14:30", "В 14:20", "В 14:50"),
             "Посадка через двадцать минут. Прибавь их к 14:10."),
    "room": ("Узнай, входит ли завтрак в цену.", "Уточни, до какого часа подают завтрак.", "closing",
             "В какое время ты ещё успеешь на завтрак?", ("В 9:45", "В 10:15", "В 11:00"),
             "Завтрак заканчивается в десять. Из трёх вариантов подходит только 9:45."),
    "menu": ("Уточни, можно ли убрать лук.", "Официант предложил блюдо без лука. Закажи его.", "reply",
             "Что на кухне согласились приготовить без лука?", ("Суп", "Салат", "Пасту"),
             "Официант подтвердил, что лук можно убрать из супа."),
    "train": ("Попроси билет до центра.", "Проверь, нужно ли менять поезд.", "closing",
              "Что делать после посадки?", ("Ехать без пересадок", "Сменить поезд", "Пересесть на автобус"),
              "Рейс прямой. Менять транспорт по пути не придётся."),
    "class": ("Узнай, какую главу читать.", "Проверь, нужно ли закончить к пятнице.", "reply",
              "Что открыть дома?", ("Третью главу", "Первую главу", "Пятую главу"),
              "В ответе указан номер главы — три."),
    "meeting": ("Вторник занят. Попроси перенести встречу.", "Предложи четверг до обеда.", "follow",
                "Куда поставить встречу в календаре?", ("Четверг, 10:00", "Четверг, 18:00", "Вторник, 10:00"),
                "В предложении изменились и день, и время. Встреча в четверг утром."),
    "job": ("Расскажи, как тебе нравится работать.", "Назови своё умение.", "closing",
            "Как лучше продолжить ответ?", ("Привести пример", "Назвать должность", "Уточнить время встречи"),
            "Собеседник просит пример. Расскажи, как ты объяснил сложную тему."),
    "weekend": ("Позови друга на прогулку.", "Договорись о встрече у парка.", "follow",
                "Где ждать друга?", ("У парка", "У вокзала", "У музея"),
                "Вы договорились встретиться рядом с парком."),
}


def outcome(code, slug):
    i = next(i for i, topic in enumerate(TOPICS) if topic[0] == slug)
    _, _, reply, follow, closing, _ = DIALOGUES[code][i]
    _, _, source, question, options, explanation = DECISIONS[slug]
    spoken = {"closing": closing, "reply": reply, "follow": follow.replace("|", "" if code == "zh" else " ")}
    return f"«{spoken[source]}» {question}", options, explanation


def workshop(code, index):
    cid = f"{code}-workshop"
    scripts = DIALOGUES[code]
    turns = [a.replace("|", "") if code == "zh" else a.replace("|", " ") for _, a, *_ in scripts]
    nodes = [story(f"{cid}-story", cid, "Второй вопрос", [
        line("mascot", "Уточним детали. Сначала спроси, где выход, затем узнай время посадки."),
        line("npc", turns[0]),
        line("mascot", "Так можно узнать, где выход номер пять. Попробуй сказать это вслух."),
    ])]
    scenes = {}
    for i, (slug, title, goal, ru, follow_ru) in enumerate(TOPICS):
        opening, parts, reply, follow, closing, note = scripts[i]
        first = turns[i]
        second = follow.replace("|", "" if code == "zh" else " ")
        others = [(i + offset) % len(TOPICS) for offset in (1, 3, 5)]
        start, clarify, *_ = DECISIONS[slug]
        card = vocab(first, ru, opening + " — " + first, goal, READINGS[i] if code == "zh" else "")
        ask = exchange(opening, start, (first, reply, ru), (second, closing, follow_ru + " " + start))
        respond = exchange(reply, clarify, (second, closing, note), (first, reply, ru + " " + clarify))
        hear = listen(second, [follow_ru, *(TOPICS[j][4] for j in others)], 0, note,
                      "Что уточняет гость?" if slug == "room" else "Что говорит собеседник?")
        arrange = build(follow_ru, follow.split("|"), [scripts[others[0]][3].split("|")[1]])
        opening_line = build(ru, parts.split("|"), [scripts[others[0]][1].split("|")[0]])
        # A booking starts from a question, a job interview from a reply.
        # Both turns stay available for recall in every language.
        steps = {
            "gate": [card, ask, arrange, respond],
            "room": [ask, card, hear, arrange],
            "menu": [card, opening_line, respond, hear],
            "train": [ask, card, arrange, respond],
            "class": [card, ask, hear, arrange],
            "meeting": [card, opening_line, hear, respond],
            "job": [ask, card, respond, arrange],
            "weekend": [card, ask, respond, arrange],
        }[slug]
        steps.append(speak(second, follow_ru, note))
        nodes.append(lesson(f"{cid}-{slug}", cid, title, "conversation", steps))
        scenes[f"practice-{slug}"] = {
            "title": title, "blurb": goal, "npc": "Собеседник", "opening": opening,
            "beats": [
                dict(expect=[first], model=first, hint=ru, note=ru, ok=reply, nudge=opening),
                dict(expect=[second], model=second, hint=follow_ru, note=note, ok=closing, nudge=reply),
            ],
        }
    if code in PASSPORT:
        opening, model, why, reply, end = PASSPORT[code]
        scenes["passport"] = dict(title="Паспортный контроль", blurb="Расскажи о цели поездки",
                                  npc="Сотрудник", opening=opening, beats=[
            dict(expect=[model], model=model, hint="Покажи паспорт", note="Вот мой паспорт.", ok=why, nudge=opening),
            dict(expect=[reply], model=reply, hint="Скажи, что приехал на отдых",
                 note="Объясни цель поездки короткой фразой.", ok=end, nudge=why),
        ])
    unit = chapter(cid, index, "Практика диалогов", "Восемь разговоров с продолжением",
                   "Задай второй вопрос", "Уточни детали в восьми ситуациях.", nodes,
                   city="streets", city_name="Живые ситуации")
    unit["optional"] = True
    return unit, scenes
