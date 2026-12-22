"""Italian starter path. Each district revisits eight useful expressions in context."""
from app.course_util import build, chapter, choice, lesson, line, listen, match, speak, story, vocab

UNITS = (
    ("Утро в Риме", "Закажи завтрак и попроси счёт", "Buongiorno! Che cosa desidera?",
     "Вежливый вопрос «Что вы желаете?». Начни ответ с Vorrei — «Я бы хотел».", [
        ("Buongiorno|a tutti!", "Всем добрый день!", "Так приветствуют сразу нескольких человек."),
        ("Vorrei|un tè.", "Я хотел бы чай.", "Vorrei выражает вежливую просьбу."),
        ("Un bicchiere|d’acqua, per favore.", "Стакан воды, пожалуйста.", "Перед acqua предлог di сокращается до d’."),
        ("Avete|del pane?", "У вас есть хлеб?", "Del здесь обозначает неопределённое количество."),
        ("Senza zucchero,|grazie.", "Без сахара, спасибо.", "Senza вводит то, что нужно исключить."),
        ("Quanto|costa?", "Сколько это стоит?", "Для одного предмета используй costa, для нескольких — costano."),
        ("Il conto,|per favore.", "Счёт, пожалуйста.", "В кафе il conto — счёт за заказ."),
        ("A|domani!", "До завтра!", "A указывает на время следующей встречи."),
    ]),
    ("Дорога к форуму", "Спроси дорогу и пойми маршрут", "Dove vuole andare?",
     "Dove значит «куда» или «где». Отвечая, назови место.", [
        ("Cerco|la stazione.", "Я ищу вокзал.", "После cercare предлог не нужен."),
        ("È lontano|da qui?", "Это далеко отсюда?", "Da qui значит «отсюда»."),
        ("Vada|sempre dritto.", "Идите всё время прямо.", "Vada — вежливая форма указания."),
        ("Giri|a sinistra.", "Поверните налево.", "A sinistra — налево, a destra — направо."),
        ("Attraversi|il ponte.", "Перейдите мост.", "Назови объект сразу после attraversi."),
        ("Quale autobus|devo prendere?", "На какой автобус мне сесть?", "После devo нужен инфинитив prendere."),
        ("Scendo|alla prossima fermata.", "Я выхожу на следующей остановке.", "Alla объединяет предлог a и артикль la."),
        ("Grazie|per l’aiuto.", "Спасибо за помощь.", "После grazie причину вводит per."),
    ]),
    ("Вечер в Трастевере", "Предложи встречу и уточни время", "Ti va di uscire stasera?",
     "Ti va di — дружеское предложение. Stasera значит «сегодня вечером».", [
        ("Sei libero|domani?", "Ты свободен завтра?", "Обращаясь к девушке, скажи libera."),
        ("Ci vediamo|alle sei?", "Увидимся в шесть?", "Перед часом во множественном числе используй alle."),
        ("Preferisco|le sette.", "Я предпочитаю семь часов.", "При выборе времени после preferisco ставят артикль le."),
        ("Va bene|anche per me.", "Мне тоже подходит.", "Anche значит «тоже»."),
        ("Dove|ci incontriamo?", "Где мы встречаемся?", "Ci перед глаголом передаёт взаимное действие."),
        ("Davanti|al cinema.", "Перед кинотеатром.", "Davanti a с артиклем il даёт davanti al."),
        ("Arrivo|fra dieci minuti.", "Буду через десять минут.", "Fra с промежутком времени означает «через»."),
        ("A|più tardi!", "До скорого!", "Так прощаются до встречи позже в тот же день."),
    ]),
)


def chapters():
    result = []
    for number, (title, goal, opening, note, rows) in enumerate(UNITS, 1):
        cid = f"it-{number}"
        words = [(parts.replace("|", " "), ru) for parts, ru, _ in rows]
        nodes = [story(f"{cid}-story", cid, title, [
            line("mascot", "Мы в Риме! Давай закажем чай к завтраку." if number == 1 else goal),
            line("npc", opening, name="София"), line("mascot", note)])]
        tasks = [
            ("vocab", "Фразы в контексте", "vocabulary", [
                vocab(text, ru, rows[i][2], ru) for i, (text, ru) in enumerate(words[:4])]),
            ("choice", "Скажи по-итальянски", "choice", [
                choice(f"Как сказать «{ru}»?", [w[0] for w in words[:4]], i, rows[i][2])
                for i, (_, ru) in enumerate(words[:4])]),
            ("match", "Найди пару", "match", [match("Соедини фразы и перевод", words[:4])]),
            ("listen", "Узнай на слух", "listen", [
                listen(text, [w[1] for w in words[4:]], i, rows[4 + i][2])
                for i, (text, _) in enumerate(words[4:])]),
            ("build", "Порядок слов", "build", [
                build(ru, parts.split("|"), [rows[(i + 1) % 4][0].split("|")[1]]) for i, (parts, ru, _) in enumerate(rows[4:])]),
            ("speak", "Скажи вслух", "speak", [
                speak(words[i][0], words[i][1], rows[i][2]) for i in (1, 4, 6)]),
        ]
        nodes.extend(lesson(f"{cid}-{suffix}", cid, label, skill, steps)
                     for suffix, label, skill, steps in tasks)
        nodes.append(story(f"{cid}-final", cid, "Последняя реплика", [
            line("mascot", "Прислушайся к последней фразе."), line("npc", words[-1][0], name="София"),
            line("mascot", words[-1][1] + " " + rows[-1][2])]))
        result.append(chapter(cid, number, title, goal, goal, note, nodes, city="rome", city_name="Рим"))
    return result


def scenes():
    topics = [
        ("cafe", "Кафе", "Che cosa desidera?", [
            ("Vorrei un tè.", "Попроси чай", "Con zucchero?"),
            ("Senza zucchero, grazie.", "Попроси без сахара", "Ecco il tè. Altro?"),
            ("Il conto, per favore.", "Попроси счёт", "Sono tre euro.")]),
        ("airport", "Аэропорт", "Ha il biglietto?", [
            ("Ecco il biglietto.", "Покажи билет", "Ha una valigia?"),
            ("Solo uno zaino.", "Скажи, что у тебя только рюкзак", "Ha altre domande?"),
            ("Dov’è il gate?", "Спроси, где выход", "A destra. Buon viaggio!")]),
        ("interview", "Собеседование", "Che cosa studia?", [
            ("Studio informatica.", "Расскажи, что изучаешь информатику", "Le piace lavorare in gruppo?"),
            ("Sì, molto.", "Ответь утвердительно", "Quando può iniziare?"),
            ("Posso iniziare lunedì.", "Предложи понедельник", "Perfetto, grazie!")]),
    ]
    return {key: dict(title=title, blurb=turns[0][1], npc="София", opening=opening,
                      beats=[dict(expect=[model], model=model, hint=hint, note=hint, ok=reply,
                                  nudge="Può ripetere?") for model, hint, reply in turns])
            for key, title, opening, turns in topics}
