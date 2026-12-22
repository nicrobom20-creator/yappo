"""Unique English phrase bank for the adaptive lesson engine.

Every English line appears once. Steps are built from these items so the
assembler can tag skill, CEFR, difficulty, format, and a short explanation.
"""

from __future__ import annotations

CEFR_LEVELS = ("A1", "A2", "B1", "B2", "C1")
SKILLS = ("vocab", "grammar", "listening", "speaking")
FORMATS = ("build", "listen", "fix", "dialogue", "cloze", "blitz")
TOPICS = (
    "travel",
    "cafe",
    "work",
    "dating",
    "airport",
    "slang",
    "tech",
    "emergency",
    "smalltalk",
)

# Compact rows: id, en, ru, cefr, topic, skill, difficulty, explain, wrong, gap
# wrong/gap may be empty; the assembler fills safe defaults.
_ROWS: list[tuple] = [
    # --- A1 ---
    ("a1-hello", "Hello", "Здравствуйте", "A1", "smalltalk", "vocab", 40, "Hello — обычное приветствие.", "", ""),
    ("a1-thanks", "Thank you", "Спасибо", "A1", "smalltalk", "vocab", 45, "Thank you — спасибо.", "", ""),
    ("a1-please", "Please", "Пожалуйста", "A1", "smalltalk", "vocab", 42, "Please смягчает просьбу.", "", ""),
    ("a1-sorry", "Sorry", "Извините", "A1", "smalltalk", "vocab", 48, "Sorry — короткое извинение.", "", ""),
    ("a1-yes", "Yes, please", "Да, пожалуйста", "A1", "cafe", "speaking", 55, "Yes, please — вежливое согласие.", "", ""),
    ("a1-no-thanks", "No, thank you", "Нет, спасибо", "A1", "cafe", "speaking", 58, "No, thank you — вежливый отказ.", "", ""),
    ("a1-coffee", "A coffee, please", "Кофе, пожалуйста", "A1", "cafe", "speaking", 70, "A coffee, please — заказ в кафе.", "A coffee please now", "A ____, please"),
    ("a1-tea", "A tea, please", "Чай, пожалуйста", "A1", "cafe", "speaking", 68, "A tea, please — чай, пожалуйста.", "A tea please now", "A ____, please"),
    ("a1-water", "Water, please", "Воду, пожалуйста", "A1", "cafe", "vocab", 62, "Water, please — воду, пожалуйста.", "", "____, please"),
    ("a1-bill", "The bill, please", "Счёт, пожалуйста", "A1", "cafe", "speaking", 80, "The bill — счёт в кафе.", "The bill please now", "The ____, please"),
    ("a1-menu", "Can I see the menu?", "Можно меню?", "A1", "cafe", "speaking", 95, "Can I see the menu? — просьба показать меню.", "Can I see menu?", "Can I see the ____?"),
    ("a1-name", "My name is Anna", "Меня зовут Анна", "A1", "smalltalk", "grammar", 75, "My name is … — представление.", "My name Anna", "My name is ____"),
    ("a1-how", "How are you?", "Как дела?", "A1", "smalltalk", "speaking", 72, "How are you? — как дела?", "How you are?", ""),
    ("a1-fine", "I am fine, thanks", "Хорошо, спасибо", "A1", "smalltalk", "speaking", 78, "I am fine — короткий ответ на How are you?", "I fine thanks", ""),
    ("a1-where-station", "Where is the station?", "Где вокзал?", "A1", "travel", "grammar", 100, "Where is …? — где находится?", "Where the station is?", "Where is the ____?"),
    ("a1-where-toilet", "Where is the toilet?", "Где туалет?", "A1", "travel", "speaking", 98, "Where is the toilet? — базовая просьба в городе.", "Where the toilet?", "Where is the ____?"),
    ("a1-ticket", "One ticket, please", "Один билет, пожалуйста", "A1", "travel", "speaking", 90, "One ticket, please — покупка билета.", "", "One ____, please"),
    ("a1-how-much", "How much is it?", "Сколько это стоит?", "A1", "travel", "speaking", 105, "How much is it? — вопрос о цене.", "How many is it?", ""),
    ("a1-left", "Turn left", "Поверните налево", "A1", "travel", "vocab", 85, "Turn left — налево.", "", ""),
    ("a1-right", "Turn right", "Поверните направо", "A1", "travel", "vocab", 85, "Turn right — направо.", "", ""),
    ("a1-straight", "Go straight", "Идите прямо", "A1", "travel", "vocab", 88, "Go straight — прямо.", "", ""),
    ("a1-help", "Help me, please", "Помогите, пожалуйста", "A1", "emergency", "speaking", 92, "Help me, please — просьба о помощи.", "", ""),
    ("a1-lost", "I am lost", "Я заблудился", "A1", "travel", "speaking", 110, "I am lost — я заблудился.", "I lost", ""),
    ("a1-passport", "Here is my passport", "Вот мой паспорт", "A1", "airport", "speaking", 115, "Here is my passport — на контроле.", "Here my passport", ""),
    ("a1-gate", "Where is gate five?", "Где выход пять?", "A1", "airport", "listening", 120, "Gate — выход на посадку.", "Where gate five?", "Where is gate ____?"),
    ("a1-bag", "This is my bag", "Это моя сумка", "A1", "airport", "grammar", 108, "This is my … — это моё.", "This my bag", ""),
    ("a1-wifi", "What is the wifi password?", "Какой пароль от вайфая?", "A1", "tech", "speaking", 125, "Wifi password — пароль сети.", "What wifi password?", "What is the wifi ____?"),
    ("a1-charge", "Can I charge my phone?", "Можно зарядить телефон?", "A1", "tech", "speaking", 130, "Charge my phone — зарядить телефон.", "Can I charge phone?", ""),
    ("a1-friend", "This is my friend", "Это мой друг", "A1", "dating", "grammar", 100, "This is my friend — знакомство.", "This my friend", ""),
    ("a1-nice", "Nice to meet you", "Приятно познакомиться", "A1", "dating", "speaking", 112, "Nice to meet you — при знакомстве.", "Nice meet you", ""),
    ("a1-work", "I work here", "Я здесь работаю", "A1", "work", "grammar", 118, "I work here — я здесь работаю.", "I working here", ""),
    ("a1-meeting", "I have a meeting", "У меня встреча", "A1", "work", "vocab", 122, "Meeting — встреча.", "I have meeting", "I have a ____"),
    ("a1-open", "What time do you open?", "Во сколько вы открываетесь?", "A1", "cafe", "listening", 128, "What time do you open?", "What time you open?", ""),
    ("a1-close", "What time do you close?", "Во сколько вы закрываетесь?", "A1", "cafe", "listening", 128, "What time do you close?", "What time you close?", ""),
    ("a1-repeat", "Can you repeat, please?", "Повторите, пожалуйста", "A1", "smalltalk", "listening", 115, "Can you repeat — попросите повторить.", "Can you repeat please now?", ""),
    ("a1-slow", "Please speak slowly", "Говорите медленнее", "A1", "smalltalk", "listening", 118, "Speak slowly — говорите медленнее.", "Please speak slow", ""),
    ("a1-understand", "I do not understand", "Я не понимаю", "A1", "smalltalk", "speaking", 110, "I do not understand — я не понимаю.", "I not understand", ""),
    ("a1-english", "Do you speak English?", "Вы говорите по-английски?", "A1", "travel", "speaking", 120, "Do you speak English?", "You speak English?", ""),
    ("a1-hungry", "I am hungry", "Я голоден", "A1", "cafe", "vocab", 80, "Hungry — голоден.", "I hungry", ""),
    ("a1-thirsty", "I am thirsty", "Я хочу пить", "A1", "cafe", "vocab", 82, "Thirsty — хочется пить.", "I thirsty", ""),
    ("a1-hotel", "Where is my hotel?", "Где мой отель?", "A1", "travel", "speaking", 125, "Where is my hotel?", "Where my hotel?", "Where is my ____?"),
    ("a1-room", "I have a reservation", "У меня бронь", "A1", "travel", "speaking", 135, "Reservation — бронь.", "I have reservation", "I have a ____"),
    ("a1-key", "The key, please", "Ключ, пожалуйста", "A1", "travel", "vocab", 90, "Key — ключ.", "", "The ____, please"),
    ("a1-doctor", "I need a doctor", "Мне нужен врач", "A1", "emergency", "speaking", 140, "I need a doctor — срочная помощь.", "I need doctor", "I need a ____"),
    ("a1-pharmacy", "Where is the pharmacy?", "Где аптека?", "A1", "emergency", "speaking", 132, "Pharmacy — аптека.", "Where the pharmacy?", "Where is the ____?"),
    ("a1-stop", "Stop, please", "Остановитесь, пожалуйста", "A1", "emergency", "speaking", 100, "Stop, please — попросите остановиться.", "", ""),
    ("a1-today", "See you today", "Увидимся сегодня", "A1", "dating", "speaking", 95, "See you today — увидимся сегодня.", "", ""),
    ("a1-bye", "Goodbye", "До свидания", "A1", "smalltalk", "vocab", 40, "Goodbye — до свидания.", "", ""),
    # --- A2 ---
    ("a2-bill-could", "Could I have the bill?", "Можно счёт?", "A2", "cafe", "speaking", 260, "Could I have …? — вежливая просьба.", "Could I have bill?", "Could I have the ____?"),
    ("a2-seat", "Is this seat taken?", "Это место занято?", "A2", "cafe", "speaking", 270, "Is this seat taken?", "Is this seat take?", ""),
    ("a2-same", "I'll have the same", "Мне то же самое", "A2", "cafe", "speaking", 275, "I'll have the same — тот же заказ.", "I have the same", ""),
    ("a2-change", "Keep the change", "Сдачи не надо", "A2", "cafe", "vocab", 265, "Keep the change — сдачи не нужно.", "Keep change", ""),
    ("a2-recommend", "What do you recommend?", "Что посоветуете?", "A2", "cafe", "speaking", 280, "Recommend — посоветовать.", "What you recommend?", ""),
    ("a2-allergic", "I am allergic to nuts", "У меня аллергия на орехи", "A2", "cafe", "speaking", 300, "Allergic to — аллергия на.", "I allergic to nuts", "I am allergic to ____"),
    ("a2-sparkling", "Still or sparkling water?", "Без газа или с газом?", "A2", "cafe", "listening", 290, "Still — без газа, sparkling — с газом.", "", ""),
    ("a2-takeaway", "Can I get this to go?", "Можно с собой?", "A2", "cafe", "speaking", 285, "To go — с собой.", "Can I get this go?", ""),
    ("a2-directions", "How do I get to the museum?", "Как пройти к музею?", "A2", "travel", "speaking", 295, "How do I get to …?", "How I get to the museum?", "How do I get to the ____?"),
    ("a2-far", "Is it far from here?", "Это далеко отсюда?", "A2", "travel", "speaking", 270, "Far from here — далеко отсюда.", "Is it far here?", ""),
    ("a2-map", "Could you show me on the map?", "Покажете на карте?", "A2", "travel", "speaking", 310, "Show me on the map.", "Could you show me the map on?", ""),
    ("a2-bus", "Which bus goes downtown?", "Какой автобус идёт в центр?", "A2", "travel", "listening", 305, "Downtown — центр города.", "Which bus go downtown?", ""),
    ("a2-delay", "The train is delayed", "Поезд задерживается", "A2", "travel", "listening", 315, "Delayed — задерживается.", "The train delayed", ""),
    ("a2-platform", "Which platform is it?", "Какая платформа?", "A2", "travel", "listening", 300, "Platform — платформа.", "Which platform it is?", ""),
    ("a2-checkin", "Where is check-in?", "Где регистрация?", "A2", "airport", "speaking", 290, "Check-in — регистрация на рейс.", "Where check-in is?", ""),
    ("a2-boarding", "When does boarding start?", "Когда начинается посадка?", "A2", "airport", "listening", 320, "Boarding — посадка.", "When boarding start?", ""),
    ("a2-luggage", "My luggage is missing", "Мой багаж пропал", "A2", "airport", "speaking", 330, "Luggage — багаж.", "My luggage missing", ""),
    ("a2-window", "Can I have a window seat?", "Можно место у окна?", "A2", "airport", "speaking", 325, "Window seat — место у окна.", "Can I window seat?", "Can I have a ____ seat?"),
    ("a2-customs", "I have nothing to declare", "Мне нечего декларировать", "A2", "airport", "speaking", 340, "Nothing to declare — нечего декларировать.", "I have nothing declare", ""),
    ("a2-weekend", "What are you doing this weekend?", "Что делаешь на выходных?", "A2", "dating", "speaking", 310, "This weekend — на этих выходных.", "What you doing this weekend?", ""),
    ("a2-coffee-date", "Would you like to get coffee?", "Не хочешь выпить кофе?", "A2", "dating", "speaking", 320, "Would you like to …? — приглашение.", "You like get coffee?", ""),
    ("a2-text", "I'll text you later", "Напишу позже", "A2", "dating", "speaking", 300, "Text — написать сообщение.", "I text you later", ""),
    ("a2-sorry-late", "Sorry I'm late", "Извини, я опоздал", "A2", "dating", "speaking", 280, "Sorry I'm late.", "Sorry I late", ""),
    ("a2-plans", "Do you have plans tonight?", "Есть планы на вечер?", "A2", "dating", "speaking", 315, "Plans tonight — планы на вечер.", "You have plans tonight?", ""),
    ("a2-email", "I'll send you an email", "Я пришлю письмо", "A2", "work", "speaking", 305, "Send an email — отправить письмо.", "I send you email", "I'll send you an ____"),
    ("a2-deadline", "The deadline is Friday", "Срок — пятница", "A2", "work", "vocab", 310, "Deadline — крайний срок.", "Deadline is Friday", "The deadline is ____"),
    ("a2-call", "Can we hop on a call?", "Можем созвониться?", "A2", "work", "speaking", 330, "Hop on a call — быстро созвониться.", "Can we hop a call?", ""),
    ("a2-file", "Could you share the file?", "Можете прислать файл?", "A2", "work", "speaking", 300, "Share the file — прислать файл.", "Could you share file?", ""),
    ("a2-office", "I work from home on Mondays", "По понедельникам я работаю из дома", "A2", "work", "grammar", 335, "Work from home — удалёнка.", "I work from home Monday", ""),
    ("a2-password", "I forgot my password", "Я забыл пароль", "A2", "tech", "speaking", 290, "Forgot my password.", "I forget my password yesterday now", ""),
    ("a2-update", "The app needs an update", "Приложению нужно обновление", "A2", "tech", "listening", 320, "Needs an update.", "The app need update", "The app needs an ____"),
    ("a2-battery", "My battery is almost dead", "Батарея почти села", "A2", "tech", "speaking", 310, "Battery is dead — села батарея.", "My battery almost dead", ""),
    ("a2-signal", "There is no signal here", "Здесь нет сети", "A2", "tech", "listening", 300, "No signal — нет сети.", "There no signal here", ""),
    ("a2-headache", "I have a headache", "У меня болит голова", "A2", "emergency", "speaking", 285, "Headache — головная боль.", "I have headache", "I have a ____"),
    ("a2-hurt", "It hurts here", "Здесь болит", "A2", "emergency", "speaking", 275, "It hurts — болит.", "It hurt here", ""),
    ("a2-ambulance", "Please call an ambulance", "Вызовите скорую", "A2", "emergency", "speaking", 340, "Call an ambulance.", "Please call ambulance", ""),
    ("a2-weather", "It's colder than yesterday", "Сегодня холоднее, чем вчера", "A2", "smalltalk", "grammar", 295, "Colder than — сравнительная степень.", "It's more cold than yesterday", ""),
    ("a2-weekend-nice", "Did you have a good weekend?", "Хорошо прошли выходные?", "A2", "smalltalk", "speaking", 300, "Did you have a good weekend?", "You had a good weekend?", ""),
    ("a2-busy", "I've been busy this week", "На этой неделе я был занят", "A2", "smalltalk", "grammar", 345, "I've been busy — Present Perfect.", "I been busy this week", ""),
    ("a2-looking", "I'm just looking, thanks", "Я просто смотрю, спасибо", "A2", "travel", "speaking", 280, "Just looking — просто смотрю.", "I just looking thanks", ""),
    ("a2-cards", "Do you take cards?", "Вы принимаете карты?", "A2", "travel", "speaking", 275, "Take cards — принимать карты.", "You take cards?", ""),
    ("a2-size", "Do you have this in a larger size?", "Есть размер побольше?", "A2", "travel", "speaking", 325, "Larger size — размер побольше.", "You have this larger size?", ""),
    ("a2-try", "Can I try this on?", "Можно примерить?", "A2", "travel", "speaking", 300, "Try on — примерить.", "Can I try this?", ""),
    ("a2-receipt", "Can I have a receipt?", "Можно чек?", "A2", "travel", "speaking", 285, "Receipt — чек.", "Can I receipt?", "Can I have a ____?"),
    ("a2-queue", "Is this the queue?", "Это очередь?", "A2", "airport", "speaking", 290, "Queue — очередь.", "Is this queue?", ""),
    ("a2-catch", "Sorry, I didn't catch that", "Извините, я не расслышал", "A2", "smalltalk", "listening", 320, "Didn't catch that — не расслышал.", "Sorry I didn't catch", ""),
    ("a2-slower", "Could you say that a bit slower?", "Можно чуть медленнее?", "A2", "smalltalk", "listening", 325, "A bit slower — чуть медленнее.", "Could you say that slower a bit?", ""),
    # --- B1 ---
    ("b1-refuse-coffee", "I could really go for a coffee", "Я бы не отказался от кофе", "B1", "cafe", "speaking", 470, "Could really go for — очень хочется.", "I could really go for coffee a", ""),
    ("b1-spot", "That hits the spot", "Вот это то, что нужно", "B1", "cafe", "vocab", 490, "Hits the spot — идиома, не про удар.", "That hit the spot now", ""),
    ("b1-easy", "I'm easy either way", "Мне всё равно, как удобнее", "B1", "cafe", "speaking", 500, "I'm easy either way — оба варианта ок.", "I'm easy either ways", ""),
    ("b1-steep", "That's a bit steep", "Дороговато", "B1", "cafe", "vocab", 485, "A bit steep — дороговато.", "That's a bit steeply", ""),
    ("b1-used", "I could get used to this", "Я бы к этому привык", "B1", "cafe", "grammar", 510, "Get used to — привыкнуть.", "I could get use to this", ""),
    ("b1-bill-split", "Shall we split the bill?", "Разделим счёт?", "B1", "cafe", "speaking", 480, "Split the bill — разделить счёт.", "Shall we split bill?", ""),
    ("b1-table", "We'd like a table for two", "Нам столик на двоих", "B1", "cafe", "speaking", 460, "A table for two.", "We like a table for two", ""),
    ("b1-wait", "How long is the wait?", "Сколько ждать?", "B1", "cafe", "listening", 455, "How long is the wait?", "How long the wait is?", ""),
    ("b1-layover", "I have a long layover in Doha", "У меня долгая пересадка в Дохе", "B1", "airport", "listening", 530, "Layover — пересадка.", "I have long layover in Doha", "I have a long ____ in Doha"),
    ("b1-queues", "She don't like waiting in long queues at the airport", "Она не любит долгие очереди в аэропорту", "B1", "airport", "grammar", 540, "С she нужна форма doesn't, не don't.", "She don't like waiting in long queues at the airport.", ""),
    ("b1-connection", "I missed my connecting flight", "Я опоздал на стыковочный рейс", "B1", "airport", "speaking", 545, "Connecting flight — стыковка.", "I miss my connecting flight yesterday", ""),
    ("b1-security", "Do I need to take my laptop out?", "Нужно доставать ноутбук?", "B1", "airport", "speaking", 520, "На досмотре часто просят достать ноутбук.", "Do I need take my laptop out?", ""),
    ("b1-upgrade", "Is an upgrade available?", "Есть повышение класса?", "B1", "airport", "speaking", 535, "Upgrade — повышение класса.", "Is upgrade available?", ""),
    ("b1-commute", "My commute takes almost an hour", "Дорога на работу занимает почти час", "B1", "work", "speaking", 500, "Commute — дорога на работу.", "My commute take almost an hour", ""),
    ("b1-standup", "Let's keep the standup short", "Давайте коротко на стендапе", "B1", "work", "speaking", 515, "Standup — короткая планёрка.", "Let's keep standup short", ""),
    ("b1-blocker", "I'm blocked on the API change", "Я застрял на изменении API", "B1", "work", "speaking", 550, "Blocked on — не могу двигаться дальше.", "I'm block on the API change", ""),
    ("b1-review", "Could you review my pull request?", "Посмотришь мой пулл-реквест?", "B1", "tech", "speaking", 540, "Pull request — запрос на слияние кода.", "Could you review my pull request now please extra", ""),
    ("b1-deploy", "We should deploy after the tests pass", "Выкатим после зелёных тестов", "B1", "tech", "grammar", 555, "Deploy — выкатить.", "We should deploying after the tests pass", ""),
    ("b1-outage", "The service is down again", "Сервис снова лежит", "B1", "tech", "listening", 525, "Service is down — сервис недоступен.", "The service down again", ""),
    ("b1-catch-up", "Let's catch up this week", "Давай пересечёмся на этой неделе", "B1", "dating", "speaking", 490, "Catch up — повидаться и поболтать.", "Let's catch this week up", ""),
    ("b1-raincheck", "Can I take a rain check?", "Можно перенести?", "B1", "dating", "vocab", 560, "Rain check — перенести встречу.", "Can I take rain check?", ""),
    ("b1-vibe", "I like the vibe of this place", "Мне нравится атмосфера этого места", "B1", "dating", "speaking", 505, "Vibe — атмосфера.", "I like vibe of this place", ""),
    ("b1-awkward", "That came out wrong", "Я не то хотел сказать", "B1", "dating", "speaking", 520, "Came out wrong — прозвучало не так.", "That came wrong out", ""),
    ("b1-touch", "Let's stay in touch", "Давайте на связи", "B1", "dating", "speaking", 470, "Stay in touch — быть на связи.", "Let's stay on touch", ""),
    ("b1-lifesaver", "That was a lifesaver", "Ты меня выручил", "B1", "slang", "vocab", 510, "Lifesaver — выручило, не спасатель.", "That was lifesaver", ""),
    ("b1-with-you", "I'm not quite with you", "Я не до конца понял", "B1", "slang", "listening", 530, "Not quite with you — не уловил мысль.", "I'm not quite with your", ""),
    ("b1-another", "Could you say that another way?", "Можете сказать иначе?", "B1", "slang", "listening", 500, "Another way — другими словами.", "Could you say that other way?", ""),
    ("b1-hold", "I don't want to hold you up", "Не хочу вас задерживать", "B1", "slang", "speaking", 525, "Hold you up — задерживать.", "I don't want hold you up", ""),
    ("b1-grown", "It's grown on me", "Мне стало нравиться", "B1", "slang", "vocab", 545, "Grown on me — стало нравиться.", "It's grow on me", ""),
    ("b1-world", "I wouldn't miss it for the world", "Ни за что не пропустил бы", "B1", "slang", "speaking", 560, "For the world — ни за что.", "I wouldn't miss it for world", ""),
    ("b1-lost-bit", "I'm a bit lost", "Я немного заблудился", "B1", "travel", "speaking", 455, "A bit lost — немного заблудился.", "I'm bit lost", ""),
    ("b1-point", "Could you point me the right way?", "Подскажете, куда идти?", "B1", "travel", "speaking", 490, "Point me the right way.", "Could you point me right way?", ""),
    ("b1-jetlag", "I'm still fighting jet lag", "Я ещё борюсь с джетлагом", "B1", "travel", "speaking", 535, "Jet lag — сбой режима после перелёта.", "I'm still fight jet lag", ""),
    ("b1-sim", "Where can I buy a local SIM?", "Где купить местную симку?", "B1", "travel", "speaking", 510, "Local SIM — местная сим-карта.", "Where I can buy a local SIM?", ""),
    ("b1-pharmacy-night", "Is there a 24-hour pharmacy nearby?", "Есть круглосуточная аптека рядом?", "B1", "emergency", "speaking", 540, "24-hour pharmacy.", "Is there 24-hour pharmacy nearby?", ""),
    ("b1-allergic-react", "I'm having an allergic reaction", "У меня аллергическая реакция", "B1", "emergency", "speaking", 550, "Allergic reaction.", "I'm having allergic reaction", ""),
    ("b1-wallet", "Someone took my wallet", "У меня украли кошелёк", "B1", "emergency", "speaking", 530, "Took my wallet — украли кошелёк.", "Someone take my wallet", ""),
    ("b1-police", "I need to report a theft", "Мне нужно заявить о краже", "B1", "emergency", "speaking", 555, "Report a theft.", "I need report a theft", ""),
    ("b1-weather-small", "Looks like rain later", "Похоже, позже будет дождь", "B1", "smalltalk", "listening", 470, "Looks like — похоже.", "Look like rain later", ""),
    ("b1-how-been", "How have you been?", "Как ты был всё это время?", "B1", "smalltalk", "speaking", 465, "How have you been? — Present Perfect.", "How you have been?", ""),
    ("b1-long-time", "Long time no see", "Давно не виделись", "B1", "smalltalk", "vocab", 450, "Long time no see — устойчивая фраза.", "", ""),
    ("b1-anyway", "Anyway, I should get going", "Ладно, мне пора", "B1", "smalltalk", "speaking", 480, "Get going — пора идти.", "Anyway I should get go", ""),
    ("b1-wifi-drop", "The wifi keeps dropping", "Вайфай постоянно отваливается", "B1", "tech", "listening", 520, "Keeps dropping — постоянно пропадает.", "The wifi keep dropping", ""),
    ("b1-mute", "You're on mute", "У тебя выключен микрофон", "B1", "tech", "speaking", 475, "On mute — микрофон выключен.", "You're in mute", ""),
    ("b1-screen", "Can you share your screen?", "Можешь показать экран?", "B1", "tech", "speaking", 490, "Share your screen.", "Can you share screen?", ""),
    ("b1-follow", "I'll follow up by email", "Напишу итог письмом", "B1", "work", "speaking", 500, "Follow up — вернуться с ответом.", "I'll follow up email", ""),
    ("b1-priority", "This is our top priority", "Это наш главный приоритет", "B1", "work", "vocab", 495, "Top priority.", "This is our top priorities", ""),
    ("b1-capacity", "I don't have the capacity this week", "На этой неделе у меня нет ресурса", "B1", "work", "speaking", 540, "Capacity — свободный ресурс.", "I don't have capacity this week the", ""),
    # --- B2 ---
    ("b2-queues-fix", "She doesn't like waiting in long queues at the airport", "Она не любит ждать в длинных очередях в аэропорту", "B2", "airport", "grammar", 680, "После she — doesn't, не don't.", "She don't like waiting in long queues at the airport", ""),
    ("b2-rather", "I'd rather take the earlier flight", "Я бы лучше взял более ранний рейс", "B2", "airport", "grammar", 670, "I'd rather — предпочтение.", "I'd rather taking the earlier flight", ""),
    ("b2-tight", "The connection is too tight", "Стыковка слишком короткая", "B2", "airport", "listening", 690, "Tight connection — мало времени на пересадку.", "The connection too tight", ""),
    ("b2-rebook", "Can you rebook me on the next flight?", "Переоформите меня на следующий рейс?", "B2", "airport", "speaking", 700, "Rebook — переоформить билет.", "Can you rebook me the next flight?", ""),
    ("b2-overhead", "Is there room in the overhead locker?", "Есть место на верхней полке?", "B2", "airport", "speaking", 675, "Overhead locker — багажная полка.", "Is there room on overhead locker?", ""),
    ("b2-hedge", "I'm not entirely convinced that's the bottleneck", "Я не до конца уверен, что узкое место именно там", "B2", "work", "speaking", 720, "Bottleneck — узкое место.", "I'm not entirely convince that's the bottleneck", ""),
    ("b2-scope", "Let's park that and stay in scope", "Давайте отложим это и не выходить за рамки", "B2", "work", "speaking", 710, "Park that — отложить; in scope — в рамках задачи.", "Let's park that and stay on scope", ""),
    ("b2-tradeoff", "There's a trade-off between speed and safety", "Есть компромисс между скоростью и безопасностью", "B2", "work", "vocab", 705, "Trade-off — компромисс.", "There's a trade-off between speed and safely", ""),
    ("b2-align", "We need to align on the rollout plan", "Нам нужно согласовать план выката", "B2", "work", "speaking", 695, "Align on — договориться.", "We need align on the rollout plan", ""),
    ("b2-pushback", "I got some pushback on the estimate", "Оценку встретили сопротивлением", "B2", "work", "vocab", 715, "Pushback — возражение.", "I got some pushback the estimate", ""),
    ("b2-workaround", "We shipped a temporary workaround", "Мы выкатили временный обходной путь", "B2", "tech", "vocab", 700, "Workaround — обходное решение.", "We shipped a temporary work around", ""),
    ("b2-regression", "This looks like a regression from last week", "Похоже на регрессию с прошлой недели", "B2", "tech", "listening", 725, "Regression — снова сломалось то, что работало.", "This looks a regression from last week", ""),
    ("b2-rate-limit", "We're hitting the rate limit", "Мы упираемся в лимит запросов", "B2", "tech", "listening", 690, "Rate limit — ограничение частоты запросов.", "We're hitting rate limit", ""),
    ("b2-rollback", "If it fails, we roll back immediately", "Если упадёт — сразу откатываем", "B2", "tech", "grammar", 710, "Roll back — откатить.", "If it fails, we rolling back immediately", ""),
    ("b2-edge", "That's an edge case we missed", "Это крайний случай, который мы упустили", "B2", "tech", "vocab", 685, "Edge case — редкий крайний сценарий.", "That's a edge case we missed", ""),
    ("b2-lowkey", "I'm low-key excited about Friday", "Я тихо радуюсь пятнице", "B2", "slang", "vocab", 670, "Low-key — слегка, без шума.", "I'm low-key excite about Friday", ""),
    ("b2-no-shade", "No shade, but that plan feels rushed", "Без претензий, но план кажется спешным", "B2", "slang", "speaking", 720, "No shade — без желания обидеть.", "No shade but that plan feel rushed", ""),
    ("b2-ghost", "He kind of ghosted the group chat", "Он как будто пропал из общего чата", "B2", "slang", "vocab", 700, "Ghosted — перестал отвечать.", "He kind of ghost the group chat", ""),
    ("b2-down", "I'm down if you are", "Я за, если ты тоже", "B2", "slang", "speaking", 660, "I'm down — я согласен.", "I'm down if you is", ""),
    ("b2-spill", "Spill the tea, what happened?", "Выкладывай, что случилось?", "B2", "slang", "speaking", 690, "Spill the tea — расскажи сплетню/новость.", "Spill tea, what happened?", ""),
    ("b2-chemistry", "We just didn't click", "У нас просто не сложилось", "B2", "dating", "speaking", 675, "Didn't click — не сошлись.", "We just didn't click it", ""),
    ("b2-space", "I think we both need some space", "Думаю, нам обоим нужно пространство", "B2", "dating", "speaking", 680, "Need some space.", "I think we both need some spaces", ""),
    ("b2-serious", "I'm not looking for anything serious", "Я не ищу ничего серьёзного", "B2", "dating", "speaking", 670, "Anything serious.", "I'm not look for anything serious", ""),
    ("b2-boundary", "I'd like to keep that boundary", "Я хочу сохранить эту границу", "B2", "dating", "speaking", 705, "Boundary — личная граница.", "I'd like keep that boundary", ""),
    ("b2-plus-one", "Mind if I bring a plus-one?", "Можно я приду с кем-то?", "B2", "dating", "speaking", 665, "Plus-one — сопровождающий.", "Mind if I bring plus-one?", ""),
    ("b2-offbeat", "The old town is a bit off the beaten path", "Старый город чуть в стороне от туристических троп", "B2", "travel", "vocab", 730, "Off the beaten path — не туристическое место.", "The old town is a bit off beaten path", ""),
    ("b2-overrated", "The viewpoint is a bit overrated", "Смотровая немного переоценена", "B2", "travel", "speaking", 690, "Overrated — переоценено.", "The viewpoint is bit overrated", ""),
    ("b2-hidden", "Ask a local for a hidden gem", "Спроси местного про скрытую жемчужину", "B2", "travel", "speaking", 700, "Hidden gem — недооценённое место.", "Ask a local a hidden gem", ""),
    ("b2-peak", "Avoid the peak season if you can", "Если можешь, избегай высокого сезона", "B2", "travel", "listening", 680, "Peak season — высокий сезон.", "Avoid peak season if you can the", ""),
    ("b2-hostel", "The hostel has a lockout in the afternoon", "В хостеле днём закрывают комнаты", "B2", "travel", "listening", 710, "Lockout — днём нельзя в комнату.", "The hostel have a lockout in the afternoon", ""),
    ("b2-mild", "It's a mild reaction, but I'd still get it checked", "Реакция лёгкая, но я бы всё равно показался врачу", "B2", "emergency", "speaking", 720, "Get it checked — показаться врачу.", "It's a mild reaction but I still get it checked", ""),
    ("b2-insurance", "Does my insurance cover this clinic?", "Моя страховка покрывает эту клинику?", "B2", "emergency", "speaking", 700, "Cover — покрывать страховкой.", "Does my insurance cover this clinic", ""),
    ("b2-statement", "I need a statement for the police report", "Мне нужна справка для заявления в полицию", "B2", "emergency", "speaking", 715, "Police report — заявление.", "I need statement for the police report", ""),
    ("b2-conscious", "He's conscious and breathing", "Он в сознании и дышит", "B2", "emergency", "listening", 690, "Conscious — в сознании.", "He's conscious and breathe", ""),
    ("b2-small-take", "I didn't take you for a morning person", "Не думал, что ты жаворонок", "B2", "smalltalk", "speaking", 705, "Take someone for — считать кем-то.", "I didn't take you a morning person", ""),
    ("b2-ring", "Does Thursday ring a bell?", "Четверг тебе о чём-то говорит?", "B2", "smalltalk", "listening", 695, "Ring a bell — что-то напоминает.", "Does Thursday rings a bell?", ""),
    ("b2-fill", "Fill me in when you have a minute", "Расскажи, когда будет минутка", "B2", "smalltalk", "speaking", 670, "Fill me in — введи в курс.", "Fill me when you have a minute", ""),
    ("b2-touch-base", "Let's touch base after lunch", "Давай свяжемся после обеда", "B2", "work", "speaking", 660, "Touch base — коротко связаться.", "Let's touch base lunch after", ""),
    ("b2-bandwidth", "I don't have the bandwidth today", "Сегодня у меня нет ресурса", "B2", "work", "vocab", 680, "Bandwidth здесь — свободное время и силы.", "I don't have bandwidth today the", ""),
    ("b2-circle", "I'll circle back once legal replies", "Вернусь к этому, когда ответит юрист", "B2", "work", "speaking", 710, "Circle back — вернуться к теме.", "I'll circle back legal replies once", ""),
    ("b2-cafe-oat", "Could I get that with oat milk instead?", "Можно на овсяном молоке?", "B2", "cafe", "speaking", 650, "Instead — вместо обычного.", "Could I get that oat milk instead?", ""),
    ("b2-comp", "The dessert is on the house", "Десерт за счёт заведения", "B2", "cafe", "listening", 665, "On the house — бесплатно от заведения.", "The dessert is in the house", ""),
    ("b2-tab", "Can we start a tab?", "Можно открыть счёт?", "B2", "cafe", "speaking", 655, "Start a tab — открыть счёт на компанию.", "Can we start tab?", ""),
    ("b2-last-call", "It's last call, are you still serving food?", "Уже last call, кухня ещё работает?", "B2", "cafe", "listening", 700, "Last call — последний заказ перед закрытием.", "It's last call, you still serving food?", ""),
    ("b2-dietary", "Do you cater to dietary restrictions?", "Вы учитываете ограничения в еде?", "B2", "cafe", "speaking", 690, "Dietary restrictions.", "Do you cater dietary restrictions?", ""),
    ("b2-auth", "The token expired, please sign in again", "Токен истёк, войдите снова", "B2", "tech", "listening", 675, "Token expired.", "The token expire, please sign in again", ""),
    ("b2-2fa", "Turn on two-factor if you haven't already", "Включи двухфакторку, если ещё не включил", "B2", "tech", "speaking", 685, "Two-factor — двухфакторная защита.", "Turn on two-factor you haven't already", ""),
    ("b2-cache", "Try a hard refresh to clear the cache", "Сделай жёсткое обновление, чтобы сбросить кэш", "B2", "tech", "speaking", 670, "Hard refresh — обновить без кэша.", "Try a hard refresh clear the cache", ""),
    # --- C1 ---
    ("c1-queues-long", "She doesn't mind waiting if the lounge is quiet", "Она не против подождать, если в лаунже тихо", "C1", "airport", "grammar", 840, "Don't/doesn't: с she только doesn't.", "She don't mind waiting if the lounge is quiet", ""),
    ("c1-contingent", "Our departure is contingent on the inbound aircraft", "Вылет зависит от прибытия борта", "C1", "airport", "listening", 880, "Contingent on — зависит от.", "Our departure is contingent the inbound aircraft", ""),
    ("c1-discretion", "Boarding may be refused at the crew's discretion", "В посадке могут отказать по решению экипажа", "C1", "airport", "listening", 890, "At someone's discretion — на усмотрение.", "Boarding may refused at the crew's discretion", ""),
    ("c1-mitigate", "They're trying to mitigate the knock-on delays", "Они пытаются смягчить цепочку задержек", "C1", "airport", "vocab", 870, "Knock-on — цепной эффект.", "They're trying mitigate the knock-on delays", ""),
    ("c1-slot", "We lost our slot and now we're on standby", "Мы потеряли слот и теперь в листе ожидания", "C1", "airport", "speaking", 860, "On standby — в листе ожидания.", "We lost slot and now we're on standby", ""),
    ("c1-nuance", "The estimate glosses over a few operational risks", "Оценка замалчивает несколько операционных рисков", "C1", "work", "speaking", 885, "Gloss over — сгладить, обойти.", "The estimate gloss a few operational risks", ""),
    ("c1-caveat", "I'd sign off, with the caveat that QA still owns the rollback", "Я бы согласовал с оговоркой, что откат остаётся на QA", "C1", "work", "speaking", 900, "Caveat — оговорка; sign off — согласовать.", "I'd sign off with caveat that QA still owns the rollback", ""),
    ("c1-headcount", "We're not hiring, we're reallocating headcount", "Мы не нанимаем, мы перераспределяем ставки", "C1", "work", "vocab", 875, "Headcount — штатные единицы.", "We're not hiring we're reallocating headcount now extra", ""),
    ("c1-buyin", "Without stakeholder buy-in this will stall", "Без поддержки стейкхолдеров это застрянет", "C1", "work", "speaking", 880, "Buy-in — согласие и поддержка.", "Without stakeholder buy-in this stall", ""),
    ("c1-postmortem", "The postmortem should stay blameless", "Разбор инцидента должен быть без поиска виноватых", "C1", "work", "vocab", 865, "Blameless postmortem.", "The postmortem should stay blame", ""),
    ("c1-idempotent", "The retry path has to stay idempotent", "Повтор должен оставаться идемпотентным", "C1", "tech", "vocab", 910, "Idempotent — повтор не меняет результат.", "The retry path have to stay idempotent", ""),
    ("c1-backpressure", "We're applying backpressure so the queue doesn't melt", "Мы включаем обратное давление, чтобы очередь не развалилась", "C1", "tech", "listening", 905, "Backpressure — замедлить входящий поток.", "We're applying backpressure the queue doesn't melt", ""),
    ("c1-footgun", "That default is a footgun in production", "Этот дефолт опасен в проде", "C1", "tech", "vocab", 890, "Footgun — легко выстрелить себе в ногу.", "That default is footgun in production", ""),
    ("c1-observability", "We lack observability, not just logs", "Нам не хватает наблюдаемости, а не только логов", "C1", "tech", "speaking", 885, "Observability — метрики, логи, трейсы вместе.", "We lack observability not logs just", ""),
    ("c1-drift", "Config drift is how Friday incidents start", "Расхождение конфигов — так начинаются пятничные инциденты", "C1", "tech", "listening", 870, "Config drift — конфиги разъехались.", "Config drift how Friday incidents start", ""),
    ("c1-read-room", "I misread the room and doubled down", "Я неверно считал атмосферу и ещё усилил тон", "C1", "slang", "speaking", 860, "Read the room — понять настроение; double down — усилить.", "I misread the room and double down", ""),
    ("c1-touch-grass", "After that thread I need to touch grass", "После той переписки мне надо выдохнуть в реале", "C1", "slang", "vocab", 850, "Touch grass — вернуться в офлайн.", "After that thread I need touch grass", ""),
    ("c1-move-needle", "That tweak won't move the needle", "Эта правка ничего существенно не изменит", "C1", "slang", "vocab", 845, "Move the needle — заметно повлиять.", "That tweak won't move needle", ""),
    ("c1-hot-take", "Hot take: the sequel is tighter than the original", "Смелое мнение: сиквел плотнее оригинала", "C1", "slang", "speaking", 855, "Hot take — резкое мнение.", "Hot take the sequel is tighter than original", ""),
    ("c1-cope", "That's a cope, and you know it", "Это самоуспокоение, и ты это знаешь", "C1", "slang", "speaking", 840, "Cope — слабое оправдание.", "That's cope and you know it", ""),
    ("c1-chemistry-c1", "The chemistry was there, the timing wasn't", "Химия была, времени не было", "C1", "dating", "speaking", 850, "Chemistry — взаимное притяжение.", "The chemistry was there the timing wasn't there extra", ""),
    ("c1-breadcrumb", "I don't want to breadcrumb anyone", "Я не хочу держать человека на крошках внимания", "C1", "dating", "vocab", 880, "Breadcrumb — давать минимум внимания.", "I don't want breadcrumb anyone", ""),
    ("c1-exclusive", "Are we exclusive, or are we still figuring it out?", "Мы вместе официально или ещё разбираемся?", "C1", "dating", "speaking", 845, "Exclusive — только друг с другом.", "Are we exclusive or we still figuring it out?", ""),
    ("c1-repair", "I'd rather repair this than pretend it's fine", "Лучше починить это, чем делать вид, что всё ок", "C1", "dating", "speaking", 860, "Repair — восстановить отношения.", "I'd rather repair this than pretend it fine", ""),
    ("c1-lovebomb", "Love-bombing isn't intimacy, it's pressure", "Лавбомбинг — это давление, а не близость", "C1", "dating", "vocab", 890, "Love-bombing — завалить вниманием.", "Love-bombing isn't intimacy it's pressure extra", ""),
    ("c1-overtourism", "The old quarter is buckling under overtourism", "Старый квартал не выдерживает наплыва туристов", "C1", "travel", "listening", 875, "Overtourism — чрезмерный туризм.", "The old quarter is buckle under overtourism", ""),
    ("c1-slow-travel", "I'd rather slow-travel one region than tick boxes", "Лучше медленно пройти один регион, чем ставить галочки", "C1", "travel", "speaking", 870, "Slow travel; tick boxes — формально отметиться.", "I'd rather slow-travel one region than tick box", ""),
    ("c1-shakedown", "That taxi fare felt like a shakedown", "Та цена такси ощущалась как развод", "C1", "travel", "vocab", 865, "Shakedown — вымогательство/развод.", "That taxi fare felt a shakedown", ""),
    ("c1-off-grid", "We went off-grid for four days", "Мы на четыре дня пропали без связи", "C1", "travel", "speaking", 840, "Off-grid — без сети и привычной инфраструктуры.", "We went off-grid four days", ""),
    ("c1-red-eye", "The red-eye was cheaper and I paid for it the next day", "Ночной рейс был дешевле, и на следующий день я за это заплатил", "C1", "travel", "speaking", 855, "Red-eye — ночной рейс.", "The red-eye was cheaper and I pay for it the next day", ""),
    ("c1-triage", "They triaged him before anyone asked for papers", "Его сначала отсортировали по срочности, потом спросили документы", "C1", "emergency", "listening", 880, "Triage — сортировка по срочности.", "They triage him before anyone asked for papers", ""),
    ("c1-contraindicated", "That painkiller is contraindicated with his meds", "Это обезболивающее нельзя сочетать с его лекарствами", "C1", "emergency", "vocab", 900, "Contraindicated — противопоказано.", "That painkiller is contraindicate with his meds", ""),
    ("c1-informed", "She asked for informed consent in plain language", "Она попросила понятное информированное согласие", "C1", "emergency", "speaking", 870, "Informed consent.", "She asked informed consent in plain language", ""),
    ("c1-cpr", "A bystander started CPR while we waited", "Прохожий начал СЛР, пока мы ждали", "C1", "emergency", "listening", 850, "CPR — сердечно-лёгочная реанимация.", "A bystander start CPR while we waited", ""),
    ("c1-understatement", "Calling it a delay is an understatement", "Назвать это задержкой — ещё мягко сказано", "C1", "smalltalk", "speaking", 845, "Understatement — преуменьшение.", "Calling it delay is an understatement", ""),
    ("c1-small-world", "Small world — I didn't expect to run into you here", "Мир тесен — не ждал встретить тебя здесь", "C1", "smalltalk", "speaking", 830, "Small world; run into — случайно встретить.", "Small world I didn't expect run into you here", ""),
    ("c1-catch-drift", "If you catch my drift, I'd leave it there", "Если ты понимаешь намёк, я бы на этом остановился", "C1", "smalltalk", "listening", 860, "Catch my drift — понять намёк.", "If you catch my drift I'd leave there", ""),
    ("c1-read-between", "You have to read between the lines with him", "С ним нужно читать между строк", "C1", "smalltalk", "vocab", 850, "Read between the lines.", "You have read between the lines with him", ""),
    ("c1-on-the-fence", "I'm still on the fence about Saturday", "Я всё ещё не решил насчёт субботы", "C1", "smalltalk", "speaking", 835, "On the fence — ещё не решил.", "I'm still on fence about Saturday", ""),
    ("c1-oat-c1", "If the oat milk is off, I'll take it black", "Если овсяное скисло, возьму чёрный", "C1", "cafe", "speaking", 840, "Off — испортилось; black — без молока.", "If the oat milk is off I'll take black", ""),
    ("c1-comp-c1", "They comped the round after the mix-up", "После путаницы они угостили компанию за счёт заведения", "C1", "cafe", "listening", 855, "Comp — угостить бесплатно.", "They comp the round after the mix-up", ""),
    ("c1- palate", "The tasting menu was ambitious, if uneven", "Дегустационное меню было амбициозным, хоть и неровным", "C1", "cafe", "speaking", 870, "Uneven — неровное по качеству.", "The tasting menu was ambitious if unevenly", ""),
    ("c1-service", "Service recovered once they owned the mistake", "Сервис выправился, когда они признали ошибку", "C1", "cafe", "speaking", 850, "Owned the mistake — признали ошибку.", "Service recovered once they own the mistake", ""),
    ("c1-no-show", "The no-show left us with a dead table", "Неявка оставила нам пустой стол", "C1", "cafe", "listening", 845, "No-show — гость не пришёл.", "The no-show left us a dead table", ""),
    ("c1-slo", "We're burning the error budget faster than the SLO allows", "Мы сжигаем бюджет ошибок быстрее, чем позволяет SLO", "C1", "tech", "listening", 920, "SLO и error budget — целевой уровень сервиса.", "We're burning error budget faster than the SLO allows", ""),
    ("c1-canary", "Ship it as a canary before the full rollout", "Сначала канарейка, потом полный выкат", "C1", "tech", "speaking", 880, "Canary — выкат на малую долю трафика.", "Ship it as canary before the full rollout", ""),
    ("c1-toil", "If it pages twice, automate the toil", "Если пейджит дважды — автоматизируй рутину", "C1", "tech", "speaking", 890, "Toil — ручная повторяющаяся работа.", "If it pages twice automate toil", ""),
    ("c1-blast", "Keep the blast radius small", "Держи радиус поражения маленьким", "C1", "tech", "vocab", 875, "Blast radius — масштаб последствий сбоя.", "Keep blast radius small the", ""),
]


def _item(row: tuple) -> dict:
    ident, en, ru, cefr, topic, skill, difficulty, explain, wrong, gap = row
    words = en.replace("?", "").replace(".", "").replace(",", "").split()
    mid = max(1, len(words) // 2)
    parts = [" ".join(words[:mid]), " ".join(words[mid:])] if len(words) > 1 else [en]
    gap_text = gap or (en.replace(words[-1], "____", 1) if words else "____")
    gap_answer = words[-1] if words else en
    if "____" in (gap or ""):
        missing = [word for word in words if word.lower() not in gap.lower().replace("____", "")]
        if missing:
            gap_answer = missing[0]
    return {
        "id": ident,
        "en": en,
        "ru": ru,
        "cefr": cefr,
        "topic": topic,
        "skill": skill,
        "difficulty": int(difficulty),
        "explain": explain,
        "wrong": wrong,
        "gap": gap_text,
        "gap_answer": gap_answer,
        "parts": parts,
        "phrase": en,
    }


BANK: list[dict] = [_item(row) for row in _ROWS]
BY_ID = {item["id"]: item for item in BANK}


def assert_unique() -> None:
    ids = [item["id"] for item in BANK]
    phrases = [item["en"].strip().lower() for item in BANK]
    if len(ids) != len(set(ids)):
        raise RuntimeError("duplicate item ids in the English bank")
    if len(phrases) != len(set(phrases)):
        dupes = sorted({text for text in phrases if phrases.count(text) > 1})
        raise RuntimeError(f"duplicate English phrases: {dupes}")
    for item in BANK:
        if item["cefr"] not in CEFR_LEVELS:
            raise RuntimeError(f"bad cefr on {item['id']}")
        if item["skill"] not in SKILLS:
            raise RuntimeError(f"bad skill on {item['id']}")
        if item["topic"] not in TOPICS:
            raise RuntimeError(f"bad topic on {item['id']}")


assert_unique()


def items_for(cefr: str | None = None, skill: str | None = None) -> list[dict]:
    rows = BANK
    if cefr:
        rows = [item for item in rows if item["cefr"] == cefr]
    if skill:
        rows = [item for item in rows if item["skill"] == skill]
    return rows


def bank_stats() -> dict:
    by_level = {level: 0 for level in CEFR_LEVELS}
    by_topic = {topic: 0 for topic in TOPICS}
    for item in BANK:
        by_level[item["cefr"]] += 1
        by_topic[item["topic"]] += 1
    return {"total": len(BANK), "by_level": by_level, "by_topic": by_topic}
