"""Optional pre-login diagnostic. Its result is a suggestion, never a credential."""
import random

# ID, prompt, correct option first, distractors. Never send the ordered choices.
ITEMS = (
    ("greeting", "Кто-то сказал «Thank you!». Как ответить «Пожалуйста»?",
     ("You're welcome!", "Please!", "I'm sorry!", "Excuse me!")),
    ("directions", "Как спросить, далеко ли до вокзала?",
     ("Is the station far from here?", "Where is the station?", "Is the station open?", "When is the next train?")),
    ("past", "Yesterday Mia ___ the train and had to take a taxi.",
     ("missed", "misses", "has missed", "is missing")),
    ("duration", "We have lived here ___ 2020.",
     ("since", "for", "during", "until")),
    ("indirect", "Could you tell me ___?",
     ("where the bus stops", "where does the bus stop", "where stops the bus", "where the bus stop")),
    ("meaning", "«I was about to leave when the phone rang». Что произошло?",
     ("Я собирался уходить, когда зазвонил телефон.", "Звонок раздался уже после моего ухода.",
      "Я ушёл, чтобы позвонить.", "Я ушёл за телефоном.")),
    ("conditional", "If I had checked the timetable, I ___ the last train yesterday.",
     ("wouldn’t have missed", "won’t miss", "wouldn’t miss", "haven’t missed")),
    ("inference", "«You needn’t have booked a table.» Что подразумевает собеседник?",
     ("Столик забронировали зря.", "Столик надо было забронировать, но этого не сделали.",
      "Бронировать столик запрещено.", "Свободных столиков нет.")),
)


def questions():
    return [{"id": key, "prompt": prompt, "options": random.sample(options, len(options))}
            for key, prompt, options in ITEMS]


def recommend(answers: dict[str, str]):
    if len(answers) != len(ITEMS) or any(answers.get(k) not in opts for k, _, opts in ITEMS):
        raise ValueError("Выбери один вариант для каждого вопроса")
    hits = [answers[k] == opts[0] for k, _, opts in ITEMS]
    score = sum(hits)
    if score == len(ITEMS):
        level = "confident"
    elif score >= 6 and any(hits[-2:]):
        level = "talk"
    elif score >= 4:
        level = "base"
    else:
        level = "words" if score >= 2 else "start"
    return {"level": level, "correct": score, "total": len(ITEMS)}
