"""One communicative goal per line. The divider marks a natural speaking pause."""
from app.english_encounters import encounter
from app.course_util import build, match, speak, vocab

# In each situation the learner asks for a basic need, clarifies a detail or
# negotiates an exception. The other turns are meaningful, distinct distractors.
SITUATIONS = {
    "en-life-1": (
        ("A coffee,|please.", "Кофе, пожалуйста.", "В коротком заказе достаточно назвать напиток и добавить please."),
        ("Could I get|that to go?", "Можно мне это с собой?", "To go в кафе значит «с собой»."),
        ("Would you mind|making that a decaf?", "Не могли бы вы приготовить мне кофе без кофеина?", "После would you mind ставим глагол с окончанием -ing. Decaf — кофе без кофеина.")),
    "en-life-2": (
        ("Where is|the park?", "Где парк?", "Where спрашивает о месте."),
        ("Should I turn left|at the lights?", "Мне повернуть налево у светофора?", "At the lights указывает на место поворота."),
        ("Is there a shortcut|that avoids the main road?", "Есть ли короткий путь в обход главной дороги?", "Shortcut сокращает путь, а avoids уточняет, где идти не нужно.")),
    "en-life-3": (
        ("How much|is this shirt?", "Сколько стоит эта рубашка?", "How much здесь спрашивает о цене."),
        ("Could I try this on|in a smaller size?", "Можно примерить это в меньшем размере?", "Try on — примерить вещь. Местоимение this ставим между try и on."),
        ("Could I exchange it|if it turns out to be too small?", "Можно будет обменять вещь, если она окажется мала?", "Turn out to be значит «оказаться». После if здесь используем настоящее время.")),
    "en-life-4": (
        ("To the station,|please.", "На вокзал, пожалуйста.", "To указывает, куда ехать."),
        ("Can you drop me off|by the entrance?", "Можете высадить меня у входа?", "Drop me off значит «высадить меня», а by указывает на место рядом."),
        ("Would it be quicker|to take the ring road?", "Будет ли быстрее поехать по кольцевой дороге?", "Quicker сравнивает время двух маршрутов. Ring road — кольцевая дорога.")),
    "en-life-5": (
        ("Two apples,|please.", "Два яблока, пожалуйста.", "После two нужно множественное число apples."),
        ("How much are the pears|per kilo?", "Сколько стоит килограмм груш?", "Per kilo указывает цену за килограмм."),
        ("Could you pick out some peaches|that will be ripe by Friday?", "Вы могли бы выбрать персики, которые созреют к пятнице?", "Pick out значит «отобрать», by Friday задаёт крайний срок.")),
    "en-life-6": (
        ("I have|a reservation.", "У меня есть бронь.", "Reservation здесь значит «бронь»."),
        ("Can I leave my bags here|until check-in?", "Можно оставить здесь багаж до заселения?", "Until — вплоть до события. Check-in в отеле означает заселение."),
        ("Would there be an extra charge|if I checked out late?", "Придётся ли доплатить за поздний выезд?", "Extra charge — доплата. Форма checked после if передаёт условие.")),
    "en-life-7": (
        ("Where is|passport control?", "Где паспортный контроль?", "В названии службы passport control артикль обычно не нужен."),
        ("Can I take this bag|on board?", "Можно взять эту сумку на борт?", "On board здесь означает «на борт самолёта»."),
        ("Will my luggage be checked through|to my final destination?", "Мой багаж оформят до конечного пункта?", "Checked through означает, что багаж оформят на весь маршрут.")),
    "en-life-8": (
        ("Thanks|for dinner!", "Спасибо за ужин!", "После thanks причину благодарности вводит for."),
        ("Shall I help you|clear the table?", "Помочь тебе убрать со стола?", "Shall I предлагает помощь. Clear the table — убрать со стола."),
        ("I wish I could stay longer,|but I have an early start tomorrow.", "Жаль, что не могу остаться подольше, но завтра мне рано вставать.", "I wish I could передаёт сожаление о том, что сейчас невозможно.")),
    "en-life-9": (
        ("Can you|hear me?", "Вы меня слышите?", "Hear описывает, слышен ли звук."),
        ("Could you call me back|in ten minutes?", "Можете перезвонить мне через десять минут?", "Call back значит «перезвонить». In задаёт время от настоящего момента."),
        ("You're breaking up.|Could we switch to messages?", "Связь прерывается. Можем перейти на переписку?", "Во время звонка breaking up описывает прерывистый звук.")),
    "en-life-10": (
        ("I need|some help.", "Мне нужна помощь.", "Help в этом значении неисчисляемое, поэтому говорим some help."),
        ("Could you send me|the latest draft?", "Пришлёшь мне последний вариант черновика?", "Latest — самый свежий по времени. Draft — черновик."),
        ("Could we push the deadline back|by a couple of days?", "Можно сдвинуть срок сдачи на пару дней позже?", "Push back означает отложить, а by показывает, на сколько.")),
    "en-life-11": (
        ("Let's go|home.", "Пойдём домой.", "Перед home после go предлог не нужен."),
        ("What time does|the last bus leave?", "Во сколько отправляется последний автобус?", "После does используем leave без окончания -s."),
        ("Had I known the show would run late,|I would have booked a taxi.", "Если бы я знал, что представление затянется, я бы заказал такси.", "Had I known заменяет If I had known. Речь об упущенной возможности в прошлом.")),
    "en-workshop-gate": (
        ("Is the flight|on time?", "Рейс по расписанию?", "On time означает «без опоздания»."),
        ("Has the gate|changed?", "Выход на посадку изменился?", "Has changed спрашивает об изменении, которое важно сейчас."),
        ("If we miss our connection,|will you rebook us?", "Если мы не успеем на пересадку, вы перебронируете нам билеты?", "Miss a connection значит «не успеть на стыковочный рейс».")),
    "en-workshop-room": (
        ("Where is|the lift?", "Где лифт?", "Lift — британское название лифта."),
        ("Could I get|an extra towel?", "Можно ещё одно полотенце?", "Extra значит «дополнительный»."),
        ("Would it be possible|to move to a room facing the courtyard?", "Можно ли переселиться в номер с окнами во двор?", "Facing the courtyard описывает, куда выходят окна.")),
    "en-workshop-menu": (
        ("Water,|please.", "Воды, пожалуйста.", "Вода как вещество не требует неопределённого артикля."),
        ("Does this dish|contain nuts?", "В этом блюде есть орехи?", "Contain спрашивает о составе блюда."),
        ("Could I have the dressing|on the side instead?", "Можно вместо этого подать заправку отдельно?", "On the side значит «отдельно от основного блюда».")),
    "en-workshop-train": (
        ("One ticket|to York, please.", "Один билет до Йорка, пожалуйста.", "To обозначает направление."),
        ("Which platform|does it leave from?", "С какой платформы он отправляется?", "From в конце вопроса указывает на точку отправления."),
        ("Is this ticket valid|on earlier services as well?", "Этот билет действует и на более ранние рейсы?", "Valid означает «действительный». Services здесь обозначает рейсы.")),
    "en-workshop-class": (
        ("Which page|are we on?", "На какой мы странице?", "В английском говорят on page five, поэтому в вопросе остаётся on."),
        ("Could you give us|another example?", "Можете привести ещё один пример?", "Another перед существительным в единственном числе значит «ещё один»."),
        ("Could you walk us through|how you reached that conclusion?", "Можете пошагово объяснить, как вы пришли к такому выводу?", "Walk someone through значит «объяснить по шагам».")),
    "en-workshop-meeting": (
        ("Can we|start now?", "Мы можем начать сейчас?", "После can глагол идёт без to."),
        ("Who's taking notes|today?", "Кто сегодня ведёт записи?", "Take notes означает «делать записи»."),
        ("Before we wrap up,|could we agree on the next steps?", "Прежде чем закончить, можем согласовать дальнейшие шаги?", "Wrap up здесь значит «завершить встречу».")),
    "en-workshop-job": (
        ("I speak|two languages.", "Я говорю на двух языках.", "Для владения языком подходит speak."),
        ("I used to train|new staff.", "Раньше я обучал новых сотрудников.", "Used to описывает регулярное действие в прошлом."),
        ("What would success look like|in the first three months?", "Что вы считали бы успехом в первые три месяца?", "What would ... look like просит назвать конкретные критерии.")),
    "en-workshop-weekend": (
        ("Let's meet|at six.", "Встретимся в шесть.", "At ставим перед точным временем."),
        ("How about|going for a bike ride?", "Как насчёт велопрогулки?", "После how about подходит форма с -ing."),
        ("Unless the weather clears up,|we might have to stay in.", "Если погода не улучшится, нам, возможно, придётся остаться дома.", "Unless выражает отрицательное условие. Might указывает на возможность.")),
    "en-edinburgh-workshop-1": (
        ("Where is|the taxi rank?", "Где стоянка такси?", "Taxi rank — место, где такси ждут пассажиров."),
        ("Is there a lift|to street level?", "Есть ли лифт на уровень улицы?", "Street level — уровень улицы, куда нужно подняться с платформы."),
        ("Which way should I go|to avoid the steps with my suitcase?", "Куда мне идти, чтобы обойти ступеньки с чемоданом?", "To avoid объясняет цель выбора маршрута.")),
    "en-edinburgh-workshop-2": (
        ("Is the castle|near here?", "Замок близко отсюда?", "Near here означает «поблизости»."),
        ("How long does it take|to walk up there?", "Сколько времени нужно, чтобы подняться туда пешком?", "How long does it take спрашивает о длительности пути."),
        ("Is there a gentler slope|even if the route is longer?", "Есть ли более пологий подъём, пусть даже путь будет длиннее?", "Gentler slope — более пологий склон. Even if вводит уступку.")),
    "en-edinburgh-workshop-3": (
        ("Two tickets,|please.", "Два билета, пожалуйста.", "Для двух билетов нужна форма tickets."),
        ("Is there a discount|for students?", "Есть ли скидка для студентов?", "For students уточняет, кому предназначена скидка."),
        ("Could we move our booking|to a later time slot?", "Можно перенести нашу бронь на более позднее время?", "Time slot — промежуток времени, выделенный для посещения.")),
    "en-edinburgh-workshop-4": (
        ("When does|the show start?", "Когда начинается представление?", "После does используем начальную форму start."),
        ("Are the seats|numbered?", "Места пронумерованы?", "Numbered описывает места с закреплёнными номерами."),
        ("Is there a waiting list|in case anyone cancels?", "Есть ли список ожидания на случай, если кто-то отменит бронь?", "In case означает «на случай, если». С anyone используем cancels.")),
    "en-2-vocab": (
        ("Is this|fresh?", "Это свежее?", "Fresh подходит для свежих продуктов."),
        ("Are these tomatoes|locally grown?", "Эти помидоры выращены здесь?", "Locally grown указывает на местное происхождение."),
        ("How long will these keep|once the packet is open?", "Сколько они будут храниться после вскрытия упаковки?", "Keep здесь означает «сохраняться», а once вводит момент начала хранения.")),
    "en-2-choice": (
        ("Can I pay|by card?", "Можно заплатить картой?", "Перед способом оплаты используем by без артикля."),
        ("Is that the price|for the whole box?", "Это цена за всю коробку?", "The whole box указывает на всю коробку целиком."),
        ("Would you be willing|to lower the price if I bought both?", "Вы бы согласились снизить цену, если бы я купил оба товара?", "Would you be willing вежливо спрашивает о готовности пойти навстречу.")),
    "en-3-choice": (
        ("Can you|repeat that?", "Можете повторить?", "Repeat просит произнести сказанное ещё раз."),
        ("Could you say that|a bit more slowly?", "Не могли бы вы сказать это немного медленнее?", "A bit смягчает просьбу изменить скорость речи."),
        ("Could you clarify|what you meant by that last point?", "Можете пояснить, что вы имели в виду под последним пунктом?", "В косвенном вопросе what you meant сохраняем прямой порядок слов.")),
    "en-4-vocab": (
        ("I like|this square.", "Мне нравится эта площадь.", "Square в городе означает «площадь»."),
        ("It's much quieter here|than I expected.", "Здесь гораздо тише, чем я ожидал.", "Much усиливает сравнительную форму quieter."),
        ("I might have walked right past it|if you hadn't pointed it out.", "Я мог бы пройти мимо, если бы вы не обратили на это моё внимание.", "Point out значит «обратить внимание». Might have передаёт возможный исход в прошлом.")),
}


def practice_steps(node_id: str, band: str, original: list[dict]) -> list[dict]:
    turns = SITUATIONS[node_id]
    index = ("beginner", "mid", "advanced").index(band)
    chunks, ru, hint = turns[index]
    phrase = chunks.replace("|", " ")
    english = [text.replace("|", " ") for text, _, _ in turns]
    meanings = [meaning for _, meaning, _ in turns]
    choice = dict(type="choice", prompt=f"Вырази по-английски мысль «{ru}»",
                  options=english, answer=index, explain=hint)
    if not node_id.startswith("en-life-"):
        # Keep each authored dialogue intact and add one level-specific turn.
        return [*original[:-1], choice, original[-1]]
    pieces = chunks.split("|")
    if index:
        pieces = [piece for chunk in pieces for piece in _split_long_chunk(chunk)]
    turn, hear = encounter(node_id, index, english)
    card = vocab(phrase, ru, phrase, ru)
    arrange = build(ru, pieces, [])
    # Keep the original skill as the point of entry. Hearing a local's reply
    # is different from hearing a recording of your own line again.
    skill = original[0]["type"]
    if skill == "match":
        pairs = match("Соедини реплики в отеле с переводом", zip(english, meanings))
        steps = [card, pairs, turn, hear, arrange]
    else:
        steps = {
            "vocab": [card, turn, hear, arrange],
            "choice": [turn, card, arrange, hear],
            "listen": [hear, card, turn, arrange],
            "build": [arrange, card, hear, turn],
            "speak": [turn, hear, card, arrange],
        }[skill]
    return [*steps, speak(phrase, ru, hint)]


def _split_long_chunk(chunk: str) -> list[str]:
    words = chunk.split()
    if len(words) < 4:
        return [chunk]
    at = len(words) // 2
    return [" ".join(words[:at]), " ".join(words[at:])]
