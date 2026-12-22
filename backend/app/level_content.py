"""Level tracks for English. Beginner, intermediate, and advanced do not share the same lines."""

from app.course_util import exchange, gap, listen


def _v(word, translation, example, example_ru):
    return {"type": "vocab", "word": word, "reading": "", "translation": translation, "example": example, "example_ru": example_ru, "tts": word, "band": "mid"}


def _c(prompt, options, answer, explain):
    return {"type": "choice", "prompt": prompt, "sub": "Выбери живой вариант", "options": list(options), "answer": answer, "explain": explain}


def _b(ru, answer, extra):
    return {"type": "build", "prompt": "Собери фразу", "ru": ru, "answer": list(answer), "extra": list(extra)}


def _s(phrase, translation, hint):
    return {"type": "speak", "prompt": "Скажи вслух", "phrase": phrase, "translation": translation, "tts": phrase, "hint": hint}


def _d(phrase, translation):
    return {"type": "dictate", "prompt": "Напиши, что слышишь", "phrase": phrase, "translation": translation, "tts": phrase}


def _t(prompt, beats):
    return {"type": "talk", "prompt": prompt, "beats": beats}


def _talk(text, note, best=False):
    return {"text": text, "note": note, "best": best}


EXTRA = {
    "en-1-vocab": {
        "mid": [
            _v("Could I have the bill?", "Можно счёт?", "Could I have the bill, please?", "Можно счёт, пожалуйста?"),
            _v("Is this seat taken?", "Это место занято?", "Is this seat taken?", "Это место занято?"),
            _v("I'll have the same.", "Мне то же самое.", "I'll have the same, please.", "Мне то же самое, пожалуйста."),
            _v("Keep the change.", "Сдачи не надо.", "Keep the change.", "Сдачи не надо."),
            _c("Как вежливо попросить счёт?", ["Could I have the bill?", "Give me money.", "I am a tea.", "Where is hello?"], 0, "Could I have the bill? — можно счёт?"),
            _d("Is this seat taken?", "Это место занято?"),
        ],
        "advanced": [
            _v("I'm easy either way.", "Мне всё равно, как удобнее.", "Tea or coffee? I'm easy either way.", "Чай или кофе? Мне всё равно."),
            _v("That hits the spot.", "Вот это то, что нужно.", "This tea hits the spot.", "Этот чай — то, что нужно."),
            _v("Could you say that another way?", "Можете сказать иначе?", "Could you say that another way?", "Можете сказать иначе?"),
            _v("I don't want to hold you up.", "Не хочу вас задерживать.", "I don't want to hold you up.", "Не хочу вас задерживать."),
            _t("The barista asks what you'd like.", [
                _talk("I'm easy either way — surprise me.", "Бариста улыбается и предлагает фирменный чай.", True),
                _talk("Give tea now.", "Фраза резкая. Он переспрашивает холоднее.", False),
            ]),
            _s("Could you say that another way?", "Можете сказать иначе?", "Another way — «другими словами»."),
        ],
    },
    "en-1-choice": {
        "mid": [
            exchange("A latte for Sam. And for you?", "Закажи такой же напиток, как у Сэма.",
                     ("I'll have the same.", "Two lattes, coming up!", "The same — то же самое. Бариста готовит два латте."),
                     ("I'll just have water.", "Still or sparkling?", "Ты заказал воду. Бариста уточняет, с газом или без.")),
            gap("Is this seat ____?", ["taken", "taking", "take"], 0,
                "Taken здесь значит «занято».", ru="Это место занято?"),
            listen("Keep the change.", ["Оставить сдачу себе", "Разменять деньги", "Вернуть сдачу"], 0,
                   "Keep — оставить себе. Здесь change означает сдачу.", "Что клиент предлагает сделать со сдачей?"),
            _d("I'll have the same, please.", "Мне то же самое, пожалуйста."),
        ],
        "advanced": [
            exchange("Inside or out on the terrace?", "Тебе подходят оба варианта. Дай другу выбрать.",
                     ("I'm easy either way.", "Let's sit outside, then.", "Either way — оба варианта подходят."),
                     ("I'd rather stay inside.", "OK, let's find a table inside.", "I'd rather — я бы предпочёл. Так ты выбрал столик внутри.")),
            _c("После долгой прогулки чай пришёлся очень кстати. Как это выразить?",
               ["That hits the spot.", "I'll save it for later.", "That's not my cup of tea."], 0,
               "Hits the spot говорят о чём-то, что пришлось в самый раз."),
            exchange("Shall I top you up?", "Выражение незнакомое. Попроси объяснить другими словами.",
                     ("Could you say that another way?", "Would you like more tea?", "Top you up здесь означает долить чаю."),
                     ("Could I have another cup?", "Of course. Here's a clean one.", "Another cup — ещё одна чашка. Чтобы уточнить смысл, попроси сказать иначе.")),
        ],
    },
    "en-1-build": {
        "mid": [
            _b("Можно счёт, пожалуйста?", ["Could I have", "the bill,", "please?"], ["the seat", "hello"]),
            _b("Это место занято?", ["Is this seat", "taken?"], ["the bill", "change"]),
            _b("Мне то же самое.", ["I'll have", "the same."], ["keep", "hello"]),
        ],
        "advanced": [
            _b("Мне всё равно, как удобнее.", ["I'm easy", "either way."], ["the bill", "station"]),
            _b("Можете сказать иначе?", ["Could you say", "that another", "way?"], ["hits", "spot"]),
            _b("Не хочу вас задерживать.", ["I don't want", "to hold you", "up."], ["the tea", "please"]),
        ],
    },
    "en-1-listen": {
        "mid": [
            {"type": "listen", "prompt": "Что ты слышишь?", "tts": "Could I have the bill, please?", "options": ["Можно счёт?", "Можно место?", "Где вокзал?", "Сдачи не надо"], "answer": 0, "explain": "Could I have the bill — можно счёт?"},
            {"type": "listen", "prompt": "Что ты слышишь?", "tts": "Is this seat taken?", "options": ["Это место занято?", "Это чай?", "Где счёт?", "Мне то же"], "answer": 0, "explain": "Is this seat taken?"},
            _d("Keep the change.", "Сдачи не надо."),
        ],
        "advanced": [
            {"type": "listen", "prompt": "Что ты слышишь?", "tts": "That hits the spot.", "options": ["Вот это то, что нужно", "Это место занято", "Можно счёт", "Где фонтан"], "answer": 0, "explain": "That hits the spot — идиома."},
            {"type": "listen", "prompt": "Что ты слышишь?", "tts": "I'm easy either way.", "options": ["Мне всё равно", "Я лёгкий человек", "Чай закрыт", "Держи сдачу"], "answer": 0, "explain": "I'm easy either way — оба варианта подходят."},
            _s("That hits the spot.", "Вот это то, что нужно.", "Spot здесь не «пятно», а «самое то»."),
        ],
    },
    "en-1-speak": {
        "mid": [
            _s("Could I have the bill, please?", "Можно счёт?", "Bill — счёт, не купюра в этом разговоре."),
            _s("Is this seat taken?", "Это место занято?", "Taken — занято."),
            _s("I'll have the same.", "Мне то же самое.", "The same — то же самое."),
        ],
        "advanced": [
            _s("I'm easy either way.", "Мне всё равно.", "Either way — как угодно."),
            _s("Could you say that another way?", "Скажите иначе?", "Another way — другими словами."),
            _s("I don't want to hold you up.", "Не хочу задерживать.", "Hold you up — задерживать человека."),
        ],
    },
    "en-2-vocab": {
        "mid": [
            _v("Do you take cards?", "Вы принимаете карты?", "Do you take cards?", "Вы принимаете карты?"),
            _v("I'm just looking.", "Я просто смотрю.", "I'm just looking, thanks.", "Я просто смотрю, спасибо."),
            _v("Have you got this in a smaller size?", "Есть размер меньше?", "Have you got this in a smaller size?", "Есть поменьше?"),
            _c("Как сказать «я просто смотрю»?", ["I'm just looking.", "I am a map.", "Look the ticket.", "Smaller hello."], 0, "I'm just looking — я просто смотрю, без покупки."),
        ],
        "advanced": [
            _v("That's a bit steep.", "Дороговато.", "That's a bit steep for a scarf.", "Для шарфа дороговато."),
            _v("Can you do any better on the price?", "Можно дешевле?", "Can you do any better on the price?", "Можно уступить?"),
            _v("I'll take it.", "Беру.", "I'll take it.", "Беру."),
            _t("The price feels high.", [
                _talk("That's a bit steep. Can you do any better?", "Продавец предлагает небольшую скидку.", True),
                _talk("Too money. Bad shop.", "Разговор закрывается.", False),
            ]),
        ],
    },
    "en-2-choice": {
        "mid": [
            exchange("Can I help you find something?", "Ты пока присматриваешься. Вежливо откажись от помощи.",
                     ("I'm just looking, thanks.", "Of course. Take your time.", "Just looking — пока только смотрю."),
                     ("I'm looking for a jacket.", "What size do you need?", "Ты попросил помочь найти куртку. Продавец уточняет размер.")),
            _c("Наличных нет. Как узнать, можно ли заплатить картой?",
               ["Do you take cards?", "Can I pay in cash?", "Could I have a receipt?"], 0,
               "Take cards — принимать карты. Cash — наличные, a receipt — чек."),
            _d("Do you take cards?", "Вы принимаете карты?"),
        ],
        "advanced": [
            exchange("It's eighty pounds for the pair.", "Цена выше, чем ты ожидал. Дай это понять без резкого отказа.",
                     ("That's a bit steep.", "What's your budget?", "Steep о цене значит «завышенная». A bit смягчает замечание."),
                     ("That's a bargain.", "I know, it's a great deal!", "A bargain — выгодная покупка. Продавец решил, что цена устраивает.")),
            _c("Продавец предложил скидку. Подтверди покупку.", ["I'll take it.", "I'll think it over.", "I'll pass."], 0,
               "I'll take it — беру. I'll pass — пожалуй, откажусь."),
            _s("Can you do any better on the price?", "Можно уступить?", "Do any better on the price — предложить цену пониже."),
        ],
    },
    "en-3-choice": {
        "mid": [
            exchange("We meet at six by the pier.", "Из-за шума ты не расслышал время. Переспроси.",
                     ("Sorry, I didn't quite catch that.", "At six. Six o'clock.", "Didn't quite catch that — не совсем расслышал."),
                     ("Sorry, I can't make it.", "Would tomorrow work?", "Can't make it значит «не смогу прийти». Тебе предложили другой день.")),
            _c("Хочешь продолжить общение после поездки. Что предложишь?",
               ["Let's stay in touch.", "Let's stay here.", "Let's get going."], 0, "Stay in touch — оставаться на связи."),
            _d("Sorry, I didn't quite catch that.", "Простите, я не совсем расслышал."),
        ],
        "advanced": [
            exchange("You need to double back at the fork.", "Маршрут всё ещё непонятен. Как об этом сказать?",
                     ("I'm not quite with you.", "Go back to the crossroads.", "Not quite with you — не до конца понимаю мысль собеседника."),
                     ("I'm right behind you.", "Great, follow me.", "Right behind you означает, что ты идёшь следом.")),
            _c("Подсказка очень выручила. Как это выразить?", ["That was a lifesaver.", "That was a close call.", "That was a long shot."],
               0, "A lifesaver — то, что очень помогло. A close call — ситуация, где едва удалось избежать неприятностей."),
            _s("That was a lifesaver. Thanks so much.", "Это меня очень выручило. Большое спасибо.", "Ударение в lifesaver падает на life."),
        ],
    },
    "en-4-vocab": {
        "mid": [
            _v("It's grown on me.", "Мне стало нравиться.", "Rome has grown on me.", "Рим мне стал нравиться."),
            _v("I could get used to this.", "Я бы к этому привык.", "I could get used to this view.", "Я бы привык к такому виду."),
            _c("«Мне стало нравиться».", ["It's grown on me.", "It grew the station.", "Grown is bread.", "On me is the bill."], 0, "It's grown on me — не про рост растения."),
        ],
        "advanced": [
            _v("It's a bit of a hidden gem.", "Это тихая находка.", "This square is a hidden gem.", "Эта площадь — тихая находка."),
            _v("I wouldn't miss it for the world.", "Ни за что не пропустил бы.", "I wouldn't miss it for the world.", "Ни за что бы не пропустил."),
            _s("It's a bit of a hidden gem.", "Тихая находка.", "Hidden gem — место, которое не все знают."),
            _t("A local asks if you like the square.", [
                _talk("It's a hidden gem. I could get used to this.", "Он советует ещё одну тихую улицу.", True),
                _talk("Square bad.", "Разговор заканчивается сразу.", False),
            ]),
        ],
    },
}
