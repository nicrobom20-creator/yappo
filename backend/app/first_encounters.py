"""Small, hand-written conversational exercises. No XP or access decisions here."""
import random


# Prompt, intent, contrasting intent, short explanation.
_GREETING = ("Когда так говорят?", "При встрече", "При прощании")
_THANKS = ("Тебе принесли заказ. Что ты делаешь?", "Благодаришь", "Просишь меню")
_COFFEE = ("Что принесёт бариста?", "Кофе", "Чай")
_BILL = ("Что просит гость?", "Счёт", "Меню")

USES = {
    "en": {
        "Could I have the bill?": ("Что просит гость?", "Счёт", "Меню", "Could I have… — вежливая просьба. The bill в кафе означает счёт."),
        "Is this seat taken?": ("Что хочет узнать гость?", "Свободно ли место", "Сколько стоит билет", "Taken здесь значит «занято». Дословно гость спрашивает, занято ли это место."),
        "I'll have the same.": ("Что выберет гость?", "Такой же заказ", "Другой напиток", "The same — то же самое. Так можно заказать то же, что и друг."),
        "Keep the change.": ("Что гость оставляет официанту?", "Сдачу", "Чек", "Keep — оставьте себе. Change при оплате означает сдачу."),
        "Hello": (*_GREETING, "Скажи Hello, когда заходишь в кафе. На прощание говорят Goodbye."),
        "Thank you": (*_THANKS, "Так можно поблагодарить за кофе, помощь или совет."),
        "A coffee, please": (*_COFFEE, "A coffee — одна чашка кофе. Слово please делает просьбу вежливой."),
        "A tea, please": ("Что заказывает гость?", "Чай", "Кофе", "Tea — чай. Добавь please в конце заказа."),
    },
    "fr": {
        "Bonjour": (*_GREETING, "Во французском кафе принято начать с Bonjour."),
        "Merci": (*_THANKS, "Merci beaucoup — большое спасибо."),
        "Un café, s'il vous plaît": (*_COFFEE, "Un café — одна чашка кофе. S’il vous plaît — вежливая просьба."),
        "L'addition, s'il vous plaît": (*_BILL, "L’addition просят после еды, когда готовы платить."),
    },
    "de": {
        "Hallo": (*_GREETING, "Hallo — дружеское приветствие. Более формально можно сказать Guten Tag."),
        "Danke": (*_THANKS, "Danke — спасибо. Vielen Dank — большое спасибо."),
        "Einen Kaffee, bitte": (*_COFFEE, "Kaffee — кофе. Bitte добавляют, когда вежливо просят."),
        "Die Rechnung, bitte": (*_BILL, "Rechnung — счёт. Так просят принести его в конце обеда."),
    },
    "es": {
        "Hola": (*_GREETING, "Буква h в Hola не произносится."),
        "Gracias": (*_THANKS, "Muchas gracias — большое спасибо."),
        "Un café, por favor": (*_COFFEE, "Un café — одна чашка кофе. Por favor делает просьбу вежливой."),
        "La cuenta, por favor": (*_BILL, "La cuenta просят в конце обеда, когда готовы платить."),
    },
    "zh": {
        "你好": (*_GREETING, "При встрече скажи 你好. На прощание говорят 再见."),
        "谢谢": (*_THANKS, "Спасибо можно сказать одним словом 谢谢. Второй слог звучит легче."),
        "咖啡": ("Что написано в меню?", "Кофе", "Чай", "咖啡 звучит похоже на «кофе». Чай обозначают иероглифом 茶."),
        "请给我茶": ("Что заказывает гость?", "Чай", "Кофе", "请给我 — дайте мне, пожалуйста. После этого назови напиток."),
    },
    "it": {
        "Buongiorno a tutti!": ("К кому обращаются?", "Ко всем в кафе", "К одному другу", "A tutti значит «всем»."),
        "Vorrei un tè.": ("Что заказывает гость?", "Чай", "Кофе", "Vorrei — вежливое «я хотел бы». Tè значит «чай»."),
        "Un bicchiere d’acqua, per favore.": ("Что принесёт официант?", "Стакан воды", "Чашку чая", "Un bicchiere — стакан, acqua — вода."),
        "Avete del pane?": ("О чём спрашивает гость?", "Есть ли хлеб", "Свободен ли столик", "Avete — «у вас есть», pane — хлеб."),
    },
}


def with_context(language: str, step: dict) -> dict:
    item = USES.get(language, {}).get(step.get("word")) if step["type"] == "vocab" else None
    if not item:
        return step
    prompt, target, alternative, explanation = item
    choices = [target, alternative]
    random.shuffle(choices)
    context = dict(prompt=prompt, options=choices, answer=choices.index(target), explanation=explanation)
    # Keep illustrations paired with their caption after shuffling.
    if set(choices) == {"Кофе", "Чай"}:
        context["pictures"] = ["coffee" if option == "Кофе" else "tea" for option in choices]
    return {**step, "context": context}


# Keep the introductory exchange tied to the exact character line. Higher levels
# can use a different conversation at the same stop.
REPLIES = {
    "Bonjour ! Vous désirez ?": (
        "Здравствуйте! Что будете?", "Как попросить кофе?",
        "Un café, s’il vous plaît.", "Un thé, s’il vous plaît.",
        "Un thé — чай. Для заказа кофе выбери un café.", "Кофе, пожалуйста.",
    ),
    "Hallo! Was darf es sein?": (
        "Здравствуйте! Что будете?", "Как заказать кофе?",
        "Einen Kaffee, bitte.", "Einen Tee, bitte.",
        "Tee — чай, Kaffee — кофе. Bitte добавляет вежливости.", "Кофе, пожалуйста.",
    ),
    "¡Hola! ¿Qué te pongo?": (
        "Привет! Что тебе налить?", "Как заказать кофе?",
        "Un café, por favor.", "Un té, por favor.",
        "Un té — чай, un café — кофе. Por favor значит «пожалуйста».", "Кофе, пожалуйста.",
    ),
    "你好！你要什么？": (
        "Здравствуй! Что будешь?", "Как попросить чай?",
        "请给我茶。", "请给我咖啡。",
        "Чай — 茶 (chá), кофе — 咖啡 (kāfēi). Название напитка стоит в конце.", "Дайте мне чай, пожалуйста.",
    ),
    "Buongiorno! Che cosa desidera?": (
        "Добрый день! Что желаете?", "Как попросить чай?",
        "Vorrei un tè.", "Vorrei un caffè.",
        "Tè — чай, caffè — кофе. Vorrei помогает вежливо сделать заказ.", "Я хотел бы чай.",
    ),
}


# Complete a line that was heard in the previous lesson. The Russian cue
# distinguishes valid orders (coffee vs. tea) even with the choices hidden.
FIRST_GAPS = {
    "en-1-choice": ("A ____, please.", "Кофе, пожалуйста.", "coffee", "tea", "ticket",
                    "Coffee — кофе. Для чая в том же заказе замените coffee на tea."),
    "fr-1-choice": ("Un ____, s’il vous plaît.", "Кофе, пожалуйста.", "café", "thé", "billet",
                    "Café пишется с é. Un café — одна чашка кофе."),
    "es-1-choice": ("Un ____, por favor.", "Кофе, пожалуйста.", "café", "té", "billete",
                    "Café — кофе. Ударение падает на последний слог."),
    "de-1-choice": ("Einen ____, bitte.", "Кофе, пожалуйста.", "Kaffee", "Tee", "Saft",
                    "Kaffee — кофе. В немецком существительные пишут с большой буквы."),
    "zh-1-choice": ("请给我____。", "Дайте мне чай, пожалуйста.", "茶", "咖啡", "水",
                    "茶 — чай. После 请给我 назовите то, что хотите получить."),
    "it-1-choice": ("Vorrei un ____.", "Я хотел бы чай.", "tè", "caffè", "panino",
                    "Tè — чай. Знак над è отличает это слово от te — «тебя»."),
}


def first_gap(node_id: str) -> dict:
    from app.course_util import gap
    prompt, ru, answer, other, distractor, reason = FIRST_GAPS[node_id]
    return gap(prompt, [answer, other, distractor], 0, reason, ru=ru)
