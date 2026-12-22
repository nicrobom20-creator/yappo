"""Small coherent phrase sets for practice that used to slide into unrelated idioms."""
from app.phrase_bank import _p

# The first turn is also the intention tested at the city gate.
CITY = {
    "en-1": {
        "beginner": [
            ("A coffee,|please.", "Кофе, пожалуйста."),
            ("A tea,|please.", "Чай, пожалуйста."),
            ("Thank|you.", "Спасибо."),
            ("To go,|please.", "С собой, пожалуйста."),
        ],
        "mid": [
            ("Could I have|the bill?", "Можно счёт?"),
            ("Is this seat|taken?", "Это место занято?"),
            ("I'll have|the same.", "Мне то же самое."),
            ("Keep|the change.", "Сдачи не надо."),
        ],
        "advanced": [
            ("Could you say that|another way?", "Можете сказать это иначе?"),
            ("I'm easy|either way.", "Мне подходят оба варианта."),
            ("That hits|the spot.", "Это как раз то, что нужно."),
            ("I don't want|to hold you up.", "Не хочу вас задерживать."),
        ],
    },
    "en-2": {
        "beginner": [
            ("How much|is this?", "Сколько это стоит?"),
            ("Two apples,|please.", "Два яблока, пожалуйста."),
            ("Do you take|cards?", "Вы принимаете карты?"),
            ("I need|a bag.", "Мне нужен пакет."),
        ],
        "mid": [
            ("Do you take|cards?", "Вы принимаете карты?"),
            ("I'm just|looking.", "Я просто смотрю."),
            ("Have you got this|in a smaller size?", "Есть размер меньше?"),
            ("Can I pay|in cash?", "Можно заплатить наличными?"),
        ],
        "advanced": [
            ("Can you do any better|on the price?", "Можете уступить в цене?"),
            ("That's a bit|steep.", "Это дороговато."),
            ("I'll|take it.", "Беру."),
            ("Could I get a discount|if I buy two?", "Будет скидка, если я куплю два?"),
        ],
    },
    "en-3": {
        "beginner": [
            ("What's|your name?", "Как вас зовут?"),
            ("I'm|Anna.", "Я Анна."),
            ("Where are|you from?", "Откуда вы?"),
            ("Nice to|meet you.", "Приятно познакомиться."),
        ],
        "mid": [
            ("Could you repeat|your name?", "Повторите ваше имя, пожалуйста."),
            ("What do you do|for work?", "Кем вы работаете?"),
            ("I live|near the harbour.", "Я живу рядом с гаванью."),
            ("Let's stay|in touch.", "Давайте оставаться на связи."),
        ],
        "advanced": [
            ("I'm not quite|with you.", "Я не совсем вас понимаю."),
            ("I recently moved|to the area.", "Я недавно переехал в этот район."),
            ("What brings you|to this part of town?", "Что привело вас в эту часть города?"),
            ("That was|a lifesaver.", "Это меня очень выручило."),
        ],
    },
    "en-4": {
        "beginner": [
            ("Where is|the square?", "Где площадь?"),
            ("Welcome|to Rome.", "Добро пожаловать в Рим."),
            ("Is it|far?", "Это далеко?"),
            ("Turn|left.", "Поверните налево."),
        ],
        "mid": [
            ("Could you show me|the way to the square?", "Покажете дорогу к площади?"),
            ("It's within|walking distance.", "Туда можно дойти пешком."),
            ("I like|this view.", "Мне нравится этот вид."),
            ("I could get used|to this.", "Я мог бы к этому привыкнуть."),
        ],
        "advanced": [
            ("Is there a shortcut|to the square?", "Есть короткий путь к площади?"),
            ("It's a bit of|a hidden gem.", "Это малоизвестная жемчужина."),
            ("I wouldn't miss it|for the world.", "Я бы ни за что это не пропустил."),
            ("The city has grown|on me.", "Этот город мне постепенно полюбился."),
        ],
    },
}


def city_phrases(node: dict, band: str) -> list[dict]:
    chapter = CITY.get(node["chapter_id"])
    if not chapter:
        return []
    return [_p(text.replace("|", " "), ru, *text.split("|")) for text, ru in chapter[band]]
