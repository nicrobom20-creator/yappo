"""One exchange at each stop. The three intents line up with SITUATIONS bands."""

from app.course_util import exchange, listen

# Opening and (learner's objective, speaker's answer, meaning of that answer).
ENCOUNTERS = {
    "en-life-1": ("What can I get you?",
        ("Закажи кофе.", "One coffee. Anything else?", "Предлагают добавить что-нибудь к заказу."),
        ("Твой поезд через пять минут. Возьми заказ с собой.", "Sure, here's a lid.", "Тебе дают крышку для стакана."),
        ("Уже вечер. Попроси кофе без кофеина.", "Of course. Decaf it is.", "Тебе приготовят кофе без кофеина.")),
    "en-life-2": ("Do you need directions?",
        ("Найди парк.", "It's next to the library.", "Парк рядом с библиотекой."),
        ("Уточни, налево ли тебе у светофора.", "No, turn right there.", "У светофора нужно направо."),
        ("Найди короткий путь подальше от машин.", "Cut through the courtyard.", "Можно срезать путь через двор.")),
    "en-life-3": ("Can I help you with that shirt?",
        ("На рубашке нет ценника. Узнай цену.", "It's twelve pounds.", "Рубашка стоит двенадцать фунтов."),
        ("Рукава длинные. Попроси размер поменьше.", "Here's a smaller one.", "Тебе принесли размер поменьше."),
        ("Покупаешь подарок. Уточни условия обмена.", "Only if you keep the receipt.", "Для обмена нужно сохранить чек.")),
    "en-life-4": ("Where to?",
        ("Тебе нужно успеть на поезд. Назови место.", "The station? OK!", "Водитель повезёт тебя на вокзал."),
        ("У тебя тяжёлый чемодан. Выйди у самого входа.", "I'll stop by the door.", "Машина остановится у двери."),
        ("В центре пробки. Сравни время в пути.", "The ring road saves ten minutes.", "По кольцевой на десять минут быстрее.")),
    "en-life-5": ("What would you like?",
        ("Купи два яблока.", "Two apples. One pound, please.", "Два яблока стоят один фунт."),
        ("Сравни цены. Узнай стоимость килограмма груш.", "Three pounds a kilo.", "Килограмм стоит три фунта."),
        ("В пятницу гости. Попроси подобрать персики к этому дню.", "These will be ready by then.", "Эти персики созреют вовремя.")),
    "en-life-6": ("Welcome! How can I help?",
        ("Скажи, что номер уже забронирован.", "What's your name?", "Тебя просят назвать имя."),
        ("Номер ещё не готов. Оставь чемоданы до заселения.", "Of course. Keep this tag.", "Багаж приняли. Сохрани этот номерок."),
        ("Хочешь выехать после обеда. Узнай про доплату.", "It's free until one.", "До часу дня доплачивать не нужно.")),
    "en-life-7": ("Can I help?",
        ("Найди паспортный контроль.", "Upstairs, on the left.", "Наверху слева."),
        ("Уточни, можно ли взять сумку в салон.", "Yes, under the seat.", "Сумку можно положить под кресло."),
        ("Предстоит пересадка. Узнай, куда оформят багаж.", "You'll need to collect it in Paris.", "Багаж придётся забрать в Париже.")),
    "en-life-8": ("Did you enjoy the meal?",
        ("Поблагодари за ужин.", "You're welcome!", "Друг отвечает на благодарность."),
        ("На столе осталась посуда. Предложи помощь.", "Yes, take the plates, please.", "Тебя просят отнести тарелки."),
        ("Завтра рано вставать. Вежливо объясни, почему уходишь.", "I understand. Get some rest.", "Друг советует отдохнуть.")),
    "en-life-9": ("Hello? Are you there?",
        ("Проверь, слышно ли тебя.", "Yes, loud and clear.", "Тебя отлично слышно."),
        ("Тебя отвлекли. Договорись о звонке через десять минут.", "Sure, I'll call you then.", "Тебе перезвонят в условленное время."),
        ("Связь прерывается. Предложи перейти на сообщения.", "I'll text you now.", "Тебе сейчас напишут.")),
    "en-life-10": ("How's the project going?",
        ("Попроси помощи.", "Let's do it together.", "Тебе предлагают поработать вместе."),
        ("У тебя старый документ. Запроси свежий черновик.", "Check your inbox.", "Проверь входящие сообщения."),
        ("Не успеваешь. Попроси сдвинуть срок на пару дней.", "Friday is the latest I can offer.", "Крайний срок — пятница.")),
    "en-life-11": ("The show's over. What now?",
        ("Предложи пойти домой.", "OK, let's go.", "Твоё предложение приняли."),
        ("Уточни расписание последнего автобуса.", "It leaves at eleven.", "Автобус отправляется в одиннадцать."),
        ("Пожалей, что заранее не заказал такси.", "We can still get a cab outside.", "На улице ещё можно поймать такси.")),
}


def encounter(node_id, index, phrases):
    opening, *turns = ENCOUNTERS[node_id]
    goal, reply, meaning = turns[index]
    # The adjacent intention is plausible, but leads to a different outcome.
    other = 1 if index != 1 else int(node_id.split("-")[-1]) % 2 * 2
    _, response, consequence = turns[other]
    turn = exchange(opening, goal, (phrases[index], reply, meaning),
                    (phrases[other], response, f"{consequence} {goal}"))
    heard = listen(reply, [item[2] for item in turns], index, f"{reply} — {meaning}",
                   "Как понять ответ собеседника?")
    return turn, heard
