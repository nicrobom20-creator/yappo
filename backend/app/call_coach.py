"""Reviewed dialogue translations. Never label an exercise hint as a translation."""
from app.course_workshop import DIALOGUES, TOPICS

WORKSHOP = (
    ("Чем могу помочь?", "Слева.", "Через двадцать минут."),
    ("У вас есть вопросы?", "Да, в кафе.", "До десяти."),
    ("Что будете заказывать?", "Суп можно приготовить без лука.", "Хорошо."),
    ("Куда вы едете?", "Поезжайте по синей линии.", "Нет, это прямой маршрут."),
    ("Есть вопросы?", "Третью главу.", "Да."),
    ("Увидимся во вторник.", "Конечно. Когда?", "Отлично."),
    ("Чем вам нравится заниматься?", "Что вы хорошо умеете?", "Например?"),
    ("Есть планы на сегодня?", "Да! Где встретимся?", "До встречи!"),
)

ENGLISH = {
    "Hello! What can I get you?": "Здравствуйте! Что вам принести?",
    "Lovely. Milk and sugar?": "Отлично. Молоко и сахар?",
    "Sorry? A tea, maybe?": "Простите? Может быть, чай?",
    "Perfect. That's two pounds.": "Отлично. С вас два фунта.",
    "Yes or no — with milk?": "С молоком или без?",
    "Thank you! Enjoy your tea.": "Спасибо! Приятного чаепития.",
    "You can say: Here you are. Thank you.": "Можно сказать «Вот, пожалуйста. Спасибо».",
    "Say goodbye: Thank you. Goodbye!": "Попрощайтесь «Спасибо. До свидания!»",
    "Here or to go?": "Здесь или с собой?",
    "Would you like your coffee here or to go?": "Вам кофе здесь или с собой?",
    "Small or large?": "Маленький или большой?",
    "A small or a large coffee?": "Маленький кофе или большой?",
    "Here’s your coffee. Have a lovely day!": "Вот ваш кофе. Хорошего дня!",
    "Enjoy your coffee!": "Приятного кофепития!",
    "You’re welcome!": "Пожалуйста!",
    "Passport, please. Where are you flying?": "Ваш паспорт, пожалуйста. Куда вы летите?",
    "Passport, please — and where to?": "Паспорт, пожалуйста. Куда направляетесь?",
    "Thank you. Gate 12.": "Спасибо. Выход номер 12.",
    "Ask: Where is gate 12?": "Спросите «Где выход номер 12?»",
    "Straight on, then left.": "Прямо, затем налево.",
    "Repeat the way: straight on, then left.": "Повторите маршрут. Прямо, затем налево.",
    "Have a good flight!": "Хорошего полёта!",
    "A simple goodbye is enough.": "Достаточно просто попрощаться.",
    "Hi! What's your name?": "Привет! Как вас зовут?",
    "Nice to meet you. Where are you from?": "Приятно познакомиться. Откуда вы?",
    "Tell me your name: My name is…": "Представьтесь словами «Меня зовут…»",
    "Great. Do you speak English?": "Отлично. Вы говорите по-английски?",
    "Where are you from?": "Откуда вы?",
    "That's fine. Can you start tomorrow?": "Хорошо. Можете начать завтра?",
    "You can say: A little. I'm learning.": "Можно сказать «Немного. Я учусь».",
    "Passport, please. Where are you flying today?": "Паспорт, пожалуйста. Куда вы сегодня летите?",
    "Thank you. How long are you staying?": "Спасибо. На какой срок вы приехали?",
    "Try: Here is my passport. I'm flying to London.": "Попробуйте сказать «Вот мой паспорт. Я лечу в Лондон».",
    "How long? For one week is enough.": "На какой срок? Достаточно сказать «На неделю».",
    "All clear. Enjoy London.": "Всё в порядке. Приятного отдыха в Лондоне.",
    "Good evening. Are you ready to order?": "Добрый вечер. Готовы сделать заказ?",
    "And to drink?": "А что будете пить?",
    "Yes, and name a dish: The chicken, please.": "Скажите «да» и назовите блюдо, например «Курицу, пожалуйста».",
    "A drink: Just water, please.": "Из напитков — просто воду, пожалуйста.",
    "Here you are. Enjoy your meal.": "Вот, пожалуйста. Приятного аппетита.",
    "Welcome. Do you have a reservation?": "Добро пожаловать! У вас забронирован номер?",
    "I see it. Breakfast is from seven to ten.": "Вижу вашу бронь. Завтрак с семи до десяти.",
    "Yes, a reservation under my name.": "Да, бронь на моё имя.",
    "Can I have the key, please?": "Можно мне ключ, пожалуйста?",
    "Have a good night.": "Спокойной ночи.",
    "Any questions about the reading?": "Есть вопросы по заданию на чтение?",
    "Let's meet on Tuesday.": "Давайте встретимся во вторник.",
    "Are you ready to order?": "Готовы сделать заказ?",
    "Yes, in the lobby café.": "Да, в кафе в холле.",
    "Sure. When are you free?": "Конечно. Когда вы свободны?",
    "Can you give an example?": "Можете привести пример?",
    "Yes, please.": "Да, пожалуйста.",
    "Of course.": "Конечно.",
    "See you there!": "Тогда там и увидимся!",
}

TRANSLATIONS = {}
PRACTICE = {}
for code, rows in DIALOGUES.items():
    pairs = TRANSLATIONS[code] = {}
    for topic, row, meanings in zip(TOPICS, rows, WORKSHOP, strict=True):
        pairs.update(zip(row[::2], meanings, strict=True))
        for model, meaning in zip((row[1], row[3]), topic[3:5], strict=True):
            PRACTICE[code, model.replace("|", "" if code == "zh" else " ")] = meaning
TRANSLATIONS["en"].update(ENGLISH)
TRANSLATIONS["zh"].update({"含早餐。": "Завтрак включён.", "你喜欢什么样的工作？": "Какая работа вам нравится?",
                           "我们周二开会吧。": "Давайте проведём встречу во вторник."})
TRANSLATIONS["it"]["Sì."] = "Да."
TRANSLATIONS["fr"]["D’accord !"] = "Договорились!"


def translation(language, text):
    return TRANSLATIONS.get(language, {}).get(text)
