"""A difficulty ladder for every language. Later ranks are longer, real phrases."""


def _p(say: str, ru: str, *parts: str, reading: str = "", hint: str = "") -> dict:
    if not parts:
        bits = say.split()
        if len(bits) < 2:
            parts = (say, ".")
        else:
            mid = max(1, len(bits) // 2)
            parts = (" ".join(bits[:mid]), " ".join(bits[mid:]))
    return {"say": say, "ru": ru, "parts": list(parts), "reading": reading, "hint": hint}


def _grow(base: list[dict]) -> list[dict]:
    """Keep later lessons on real lines. Never glue two unrelated phrases together."""
    return list(base)


_EN = [
    _p("Hello", "Здравствуйте", hint="Короткое приветствие."),
    _p("Thank you", "Спасибо"),
    _p("A coffee, please", "кофе, пожалуйста", "A coffee,", "please"),
    _p("A tea, please", "чай, пожалуйста", "A tea,", "please"),
    _p("Where is the station?", "Где вокзал?", "Where is", "the station?"),
    _p("That was a lifesaver", "ты меня выручил", "That was", "a lifesaver", hint="Lifesaver — очень выручило, не про спасателя."),
    _p("I'm not quite with you", "я не до конца понял", "I'm not quite", "with you"),
    _p("Could I have the bill?", "можно счёт?", "Could I have", "the bill?"),
    _p("I'm easy either way", "мне всё равно", "I'm easy", "either way", hint="Either way — как тебе удобнее."),
    _p("That hits the spot", "вот это то, что нужно", "That hits", "the spot"),
    _p("That's a bit steep", "дороговато", "That's a bit", "steep"),
    _p("I could get used to this", "я бы к этому привык", "I could get", "used to this"),
    _p("I wouldn't miss it for the world", "ни за что не пропустил бы", "I wouldn't miss it", "for the world"),
    _p("Could you say that another way?", "скажи иначе", "Could you say that", "another way?"),
    _p("I'm just looking, thanks", "я просто смотрю, спасибо", "I'm just looking,", "thanks"),
    _p("Do you take cards?", "вы принимаете карты?", "Do you take", "cards?"),
    _p("Sorry, I didn't quite catch that", "я не совсем расслышал", "Sorry, I didn't", "quite catch that"),
    _p("Could you say that a bit slower?", "помедленнее, пожалуйста", "Could you say that", "a bit slower?"),
    _p("I'll take it", "беру", "I'll", "take it"),
    _p("Keep the change", "сдачи не надо", "Keep", "the change"),
    _p("Is this seat taken?", "это место занято?", "Is this seat", "taken?"),
    _p("I'll have the same", "мне то же самое", "I'll have", "the same"),
    _p("What do you recommend?", "что посоветуете?", "What do you", "recommend?"),
    _p("I'm a bit lost", "я немного заблудился", "I'm a bit", "lost"),
    _p("Could you point me the right way?", "подскажете, куда идти?", "Could you point me", "the right way?"),
    _p("Let's stay in touch", "давайте на связи", "Let's stay", "in touch"),
    _p("It's grown on me", "мне стало нравиться", "It's grown", "on me", hint="Grown on me — стало нравиться, не про растение."),
    _p("Have a good one", "хорошего дня", "Have", "a good one"),
]

_FR = [
    _p("Bonjour", "Здравствуйте"),
    _p("Merci", "Спасибо"),
    _p("Un café, s'il vous plaît", "кофе, пожалуйста", "Un café,", "s'il vous plaît"),
    _p("L'addition, s'il vous plaît", "счёт, пожалуйста", "L'addition,", "s'il vous plaît"),
    _p("Où est le métro ?", "Где метро?", "Où est", "le métro ?"),
    _p("Tu m'as sauvé la mise", "ты меня выручил", "Tu m'as", "sauvé la mise"),
    _p("Je ne vous suis pas", "я не до конца понял", "Je ne vous", "suis pas"),
    _p("Je voudrais la même chose", "мне то же самое", "Je voudrais", "la même chose"),
    _p("Ça m'est égal", "мне всё равно", "Ça m'est", "égal"),
    _p("C'est un peu trop cher", "дороговато", "C'est un peu", "trop cher"),
    _p("Je pourrais m'y habituer", "я бы к этому привык", "Je pourrais", "m'y habituer"),
    _p("Je ne manquerais ça pour rien au monde", "ни за что не пропустил бы", "Je ne manquerais ça", "pour rien au monde"),
    _p("Vous pouvez le dire autrement ?", "скажи иначе", "Vous pouvez", "le dire autrement ?"),
    _p("Je regarde, merci", "я просто смотрю", "Je regarde,", "merci"),
    _p("Vous prenez la carte ?", "вы принимаете карты?", "Vous prenez", "la carte ?"),
    _p("Je n'ai pas bien compris", "я не совсем расслышал", "Je n'ai pas", "bien compris"),
    _p("Vous pouvez parler un peu plus lentement ?", "помедленнее, пожалуйста", "Vous pouvez parler", "un peu plus lentement ?"),
    _p("Je le prends", "беру", "Je le", "prends"),
    _p("Gardez la monnaie", "сдачи не надо", "Gardez", "la monnaie"),
    _p("Cette place est prise ?", "это место занято?", "Cette place", "est prise ?"),
    _p("La même chose pour moi", "мне то же самое", "La même chose", "pour moi"),
    _p("Vous me conseillez quoi ?", "что посоветуете?", "Vous me conseillez", "quoi ?"),
    _p("Je suis un peu perdu", "я немного заблудился", "Je suis", "un peu perdu"),
    _p("On reste en contact ?", "давайте на связи", "On reste", "en contact ?"),
    _p("Bonne journée", "хорошего дня", "Bonne", "journée"),
]

_ES = [
    _p("Hola", "Здравствуйте"),
    _p("Gracias", "Спасибо"),
    _p("Un café, por favor", "кофе, пожалуйста", "Un café,", "por favor"),
    _p("La cuenta, por favor", "счёт, пожалуйста", "La cuenta,", "por favor"),
    _p("¿Dónde está el metro?", "Где метро?", "¿Dónde está", "el metro?"),
    _p("Me salvaste", "ты меня выручил", "Me", "salvaste"),
    _p("No te sigo del todo", "я не до конца понял", "No te sigo", "del todo"),
    _p("Para mí lo mismo", "мне то же самое", "Para mí", "lo mismo"),
    _p("Me da igual", "мне всё равно", "Me da", "igual"),
    _p("Está un poco caro", "дороговато", "Está un poco", "caro"),
    _p("Me podría acostumbrar", "я бы к этому привык", "Me podría", "acostumbrar"),
    _p("No me lo perdería por nada", "ни за что не пропустил бы", "No me lo perdería", "por nada"),
    _p("¿Puedes decirlo de otra forma?", "скажи иначе", "¿Puedes decirlo", "de otra forma?"),
    _p("Solo estoy mirando", "я просто смотрю", "Solo estoy", "mirando"),
    _p("¿Aceptan tarjeta?", "вы принимаете карты?", "¿Aceptan", "tarjeta?"),
    _p("Perdona, no te he oído bien", "я не совсем расслышал", "Perdona, no te", "he oído bien"),
    _p("¿Puedes hablar un poco más despacio?", "помедленнее, пожалуйста", "¿Puedes hablar", "un poco más despacio?"),
    _p("Me lo quedo", "беру", "Me lo", "quedo"),
    _p("Quédate con el cambio", "сдачи не надо", "Quédate con", "el cambio"),
    _p("¿Está ocupado este sitio?", "это место занято?", "¿Está ocupado", "este sitio?"),
    _p("Yo quiero lo mismo", "мне то же самое", "Yo quiero", "lo mismo"),
    _p("¿Qué me recomiendas?", "что посоветуете?", "¿Qué me", "recomiendas?"),
    _p("Me he perdido un poco", "я немного заблудился", "Me he perdido", "un poco"),
    _p("Seguimos en contacto", "давайте на связи", "Seguimos", "en contacto"),
    _p("Que te vaya bien", "хорошего дня", "Que te", "vaya bien"),
]

_DE = [
    _p("Hallo", "Здравствуйте"),
    _p("Danke", "Спасибо"),
    _p("Einen Kaffee, bitte", "кофе, пожалуйста", "Einen Kaffee,", "bitte"),
    _p("Die Rechnung, bitte", "счёт, пожалуйста", "Die Rechnung,", "bitte"),
    _p("Wo ist der Bahnhof?", "Где вокзал?", "Wo ist", "der Bahnhof?"),
    _p("Du hast mich gerettet", "ты меня выручил", "Du hast mich", "gerettet"),
    _p("Da komme ich nicht ganz mit", "я не до конца понял", "Da komme ich", "nicht ganz mit"),
    _p("Für mich dasselbe", "мне то же самое", "Für mich", "dasselbe"),
    _p("Das ist mir egal", "мне всё равно", "Das ist mir", "egal"),
    _p("Das ist etwas happig", "дороговато", "Das ist", "etwas happig"),
    _p("Daran könnte ich mich gewöhnen", "я бы к этому привык", "Daran könnte ich", "mich gewöhnen"),
    _p("Das würde ich um nichts verpassen", "ни за что не пропустил бы", "Das würde ich", "um nichts verpassen"),
    _p("Kannst du das anders sagen?", "скажи иначе", "Kannst du das", "anders sagen?"),
    _p("Ich schaue nur", "я просто смотрю", "Ich schaue", "nur"),
    _p("Nehmen Sie Karte?", "вы принимаете карты?", "Nehmen Sie", "Karte?"),
    _p("Das habe ich nicht ganz verstanden", "я не совсем расслышал", "Das habe ich", "nicht ganz verstanden"),
    _p("Können Sie etwas langsamer sprechen?", "помедленнее, пожалуйста", "Können Sie etwas", "langsamer sprechen?"),
    _p("Ich nehme es", "беру", "Ich nehme", "es"),
    _p("Stimmt so", "сдачи не надо", "Stimmt", "so", hint="Stimmt so — сдачи не нужно."),
    _p("Ist dieser Platz frei?", "это место занято?", "Ist dieser Platz", "frei?"),
    _p("Ich nehme dasselbe", "мне то же самое", "Ich nehme", "dasselbe"),
    _p("Was empfehlen Sie?", "что посоветуете?", "Was", "empfehlen Sie?"),
    _p("Ich habe mich ein bisschen verlaufen", "я немного заблудился", "Ich habe mich", "ein bisschen verlaufen"),
    _p("Wir bleiben in Kontakt", "давайте на связи", "Wir bleiben", "in Kontakt"),
    _p("Schönen Tag noch", "хорошего дня", "Schönen Tag", "noch"),
]

_ZH = [
    _p("你好", "Здравствуйте", "你", "好", reading="nǐ hǎo"),
    _p("谢谢", "Спасибо", "谢", "谢", reading="xièxie"),
    _p("咖啡", "кофе", "咖", "啡", reading="kāfēi"),
    _p("请给我茶", "чай, пожалуйста", "请给我", "茶", reading="qǐng gěi wǒ chá"),
    _p("地铁在哪儿", "Где метро?", "地铁", "在哪儿", reading="dìtiě zài nǎr"),
    _p("你帮了大忙", "ты меня выручил", "你帮了", "大忙", reading="nǐ bāng le dà máng"),
    _p("我没太听懂", "я не до конца понял", "我没太", "听懂", reading="wǒ méi tài tīng dǒng"),
    _p("我也一样", "мне то же самое", "我也", "一样", reading="wǒ yě yíyàng"),
    _p("随便", "мне всё равно", "随", "便", reading="suíbiàn", hint="«Как вам удобно», не «я лёгкий»."),
    _p("有点贵", "дороговато", "有点", "贵", reading="yǒudiǎn guì"),
    _p("我能习惯这样", "я бы к этому привык", "我能习惯", "这样", reading="wǒ néng xíguàn zhèyàng"),
    _p("我说什么也不错过", "ни за что не пропустил бы", "我说什么", "也不错过", reading="wǒ shuō shénme yě bù cuòguò"),
    _p("你能换个说法吗", "скажи иначе", "你能换个", "说法吗", reading="nǐ néng huàn ge shuōfǎ ma"),
    _p("我只是看看", "я просто смотрю", "我只是", "看看", reading="wǒ zhǐshì kànkan"),
    _p("可以刷卡吗", "вы принимаете карты?", "可以", "刷卡吗", reading="kěyǐ shuākǎ ma"),
    _p("我没听清", "я не совсем расслышал", "我没", "听清", reading="wǒ méi tīng qīng"),
    _p("请说慢一点", "помедленнее, пожалуйста", "请说", "慢一点", reading="qǐng shuō màn yìdiǎn"),
    _p("我要这个", "беру", "我要", "这个", reading="wǒ yào zhège"),
    _p("不用找了", "сдачи не надо", "不用", "找了", reading="búyòng zhǎo le"),
    _p("这个位子有人吗", "это место занято?", "这个位子", "有人吗", reading="zhège wèizi yǒu rén ma"),
    _p("给我也来一份", "мне то же самое", "给我也来", "一份", reading="gěi wǒ yě lái yí fèn"),
    _p("你推荐什么", "что посоветуете?", "你推荐", "什么", reading="nǐ tuījiàn shénme"),
    _p("我有点迷路了", "я немного заблудился", "我有点", "迷路了", reading="wǒ yǒudiǎn mílù le"),
    _p("我们保持联系", "давайте на связи", "我们", "保持联系", reading="wǒmen bǎochí liánxì"),
    _p("祝你今天顺利", "хорошего дня", "祝你今天", "顺利", reading="zhù nǐ jīntiān shùnlì"),
]

from app.course_it import UNITS

BANK = {
    "it": [_p(parts.replace("|", " "), ru, *parts.split("|"), hint=note)
           for *_, rows in UNITS for parts, ru, note in rows],
    "en": _grow(_EN),
    "fr": _grow(_FR),
    "es": _grow(_ES),
    "de": _grow(_DE),
    "zh": _grow(_ZH),
}

NPC = {"it": "София", "en": "Оливер", "fr": "Камиль", "es": "Лусия", "de": "Лена", "zh": "Сяомэй"}


def window(language: str, rank: int) -> list[dict]:
    bank = BANK.get(language) or BANK["en"]
    start = max(0, min(len(bank) - 4, int(rank)))
    return bank[start:start + 4]
