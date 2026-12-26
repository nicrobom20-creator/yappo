"""Unscripted conversation. Offline prompts are practice questions, never assessments."""
import re

# These labels are local-only. No keywords, models or expected answers enter the AI context.
_QUESTIONS = {
    "open": {
        "ru": "О чём хочешь поговорить сегодня?",
        "en": "What would you like to talk about today?",
        "zh": "今天你想聊什么？",
        "es": "¿De qué te gustaría hablar hoy?",
        "de": "Worüber möchtest du heute sprechen?",
        "fr": "De quoi as-tu envie de parler aujourd’hui ?",
        "it": "Di cosa ti va di parlare oggi?",
    },
    "music": {
        "ru": "Какую песню ты можешь слушать снова и снова?",
        "en": "What song can you listen to over and over?",
        "zh": "哪首歌你听不腻？",
        "es": "¿Qué canción puedes escuchar una y otra vez?",
        "de": "Welches Lied kannst du immer wieder hören?",
        "fr": "Quelle chanson peux-tu écouter en boucle ?",
        "it": "Quale canzone puoi ascoltare senza stancarti?",
    },
    "travel": {
        "ru": "Какое место тебе хочется посетить и почему?",
        "en": "What place would you like to visit and why?",
        "zh": "你想去哪里旅行？为什么？",
        "es": "¿Qué lugar te gustaría visitar y por qué?",
        "de": "Welchen Ort möchtest du besuchen und warum?",
        "fr": "Quel endroit aimerais-tu visiter et pourquoi ?",
        "it": "Quale posto vorresti visitare e perché?",
    },
    "food": {
        "ru": "Какое блюдо ты хочешь научиться готовить?",
        "en": "What dish would you like to learn to cook?",
        "zh": "你想学做哪道菜？",
        "es": "¿Qué plato te gustaría aprender a cocinar?",
        "de": "Welches Gericht möchtest du kochen lernen?",
        "fr": "Quel plat aimerais-tu apprendre à cuisiner ?",
        "it": "Quale piatto vorresti imparare a cucinare?",
    },
    "movie": {
        "ru": "Какой фильм ты можешь посоветовать?",
        "en": "What movie would you recommend?",
        "zh": "你会推荐哪部电影？",
        "es": "¿Qué película recomendarías?",
        "de": "Welchen Film würdest du empfehlen?",
        "fr": "Quel film conseillerais-tu ?",
        "it": "Quale film consiglieresti?",
    },
    "game": {
        "ru": "Что делает игру интересной для тебя?",
        "en": "What makes a game fun for you?",
        "zh": "你觉得什么样的游戏好玩？",
        "es": "¿Qué hace que un juego te parezca divertido?",
        "de": "Was macht ein Spiel für dich spannend?",
        "fr": "Qu’est-ce qui rend un jeu amusant pour toi ?",
        "it": "Cosa rende divertente un gioco per te?",
    },
    "sport": {
        "ru": "Какой вид спорта тебе хочется попробовать?",
        "en": "What sport would you like to try?",
        "zh": "你想试试哪种运动？",
        "es": "¿Qué deporte te gustaría probar?",
        "de": "Welche Sportart möchtest du ausprobieren?",
        "fr": "Quel sport aimerais-tu essayer ?",
        "it": "Quale sport ti piacerebbe provare?",
    },
    "day": {
        "ru": "Что интересного произошло сегодня?",
        "en": "What was interesting about your day?",
        "zh": "今天发生了什么有趣的事？",
        "es": "¿Qué te ha pasado hoy de interesante?",
        "de": "Was war heute interessant?",
        "fr": "Qu’est-ce qui s’est passé d’intéressant aujourd’hui ?",
        "it": "Cos’è successo di interessante oggi?",
    },
    "books": {
        "ru": "Какую книгу тебе хочется перечитать?",
        "en": "What book would you like to read again?",
        "zh": "你想再读哪本书？",
        "es": "¿Qué libro te gustaría volver a leer?",
        "de": "Welches Buch möchtest du noch einmal lesen?",
        "fr": "Quel livre aimerais-tu relire ?",
        "it": "Quale libro vorresti rileggere?",
    },
    "pets": {
        "ru": "С каким животным тебе хотелось бы провести день?",
        "en": "What animal would you like to spend a day with?",
        "zh": "你想和哪种动物一起度过一天？",
        "es": "¿Con qué animal te gustaría pasar un día?",
        "de": "Mit welchem Tier möchtest du einen Tag verbringen?",
        "fr": "Avec quel animal aimerais-tu passer une journée ?",
        "it": "Con quale animale vorresti passare una giornata?",
    },
    "learning": {
        "ru": "Чему тебе хочется научиться в этом году?",
        "en": "What would you like to learn this year?",
        "zh": "你今年想学什么？",
        "es": "¿Qué te gustaría aprender este año?",
        "de": "Was möchtest du dieses Jahr lernen?",
        "fr": "Qu’aimerais-tu apprendre cette année ?",
        "it": "Che cosa vorresti imparare quest’anno?",
    },
    "how": {
        "ru": "Давай поболтаем! Как у тебя дела?",
        "en": "I’m ready to chat! How are you?",
        "zh": "可以开始聊天了！你怎么样？",
        "es": "¡Tengo ganas de charlar! ¿Cómo estás?",
        "de": "Ich bin bereit zum Plaudern! Wie geht es dir?",
        "fr": "J’ai envie de discuter ! Et toi, comment ça va ?",
        "it": "Ho voglia di chiacchierare! Tu come stai?",
    },
    "thanks": {
        "ru": "Пожалуйста! Что ещё хочешь попробовать?",
        "en": "You’re welcome! What else would you like to try?",
        "zh": "不客气！你还想试试什么？",
        "es": "¡De nada! ¿Qué más te gustaría probar?",
        "de": "Gern geschehen! Was möchtest du noch ausprobieren?",
        "fr": "Avec plaisir ! Qu’aimerais-tu essayer d’autre ?",
        "it": "Prego! Cos’altro vorresti provare?",
    },
    "bye": {
        "ru": "До следующего раза!",
        "en": "See you next time!",
        "zh": "下次见！",
        "es": "¡Hasta la próxima!",
        "de": "Bis zum nächsten Mal!",
        "fr": "À la prochaine !",
        "it": "Alla prossima!",
    },
    "more": {
        "ru": "Расскажешь об этом чуть подробнее?",
        "en": "Can you tell me a bit more about that?",
        "zh": "能再多说一点吗？",
        "es": "¿Puedes contarme un poco más sobre eso?",
        "de": "Kannst du mir etwas mehr darüber erzählen?",
        "fr": "Tu peux m’en dire un peu plus ?",
        "it": "Puoi raccontarmi qualcosa in più?",
    },
    "example": {
        "ru": "Можешь привести пример?",
        "en": "Can you give me an example?",
        "zh": "你能举个例子吗？",
        "es": "¿Puedes darme un ejemplo?",
        "de": "Kannst du mir ein Beispiel geben?",
        "fr": "Tu peux me donner un exemple ?",
        "it": "Puoi farmi un esempio?",
    },
    "interest": {
        "ru": "Что тебе в этом особенно интересно?",
        "en": "What interests you most about it?",
        "zh": "关于这件事，你最感兴趣的是什么？",
        "es": "¿Qué es lo que más te interesa de eso?",
        "de": "Was interessiert dich daran am meisten?",
        "fr": "Qu’est-ce qui t’intéresse le plus dans tout ça ?",
        "it": "Che cosa ti interessa di più di questo argomento?",
    },
    "next": {
        "ru": "Что ещё хочешь обсудить?",
        "en": "What else would you like to talk about?",
        "zh": "你还想聊什么？",
        "es": "¿De qué más te gustaría hablar?",
        "de": "Worüber möchtest du noch sprechen?",
        "fr": "De quoi d’autre aimerais-tu parler ?",
        "it": "Di cos’altro vorresti parlare?",
    },
}

_TOPICS = {
    "bye": r"再见|下次见|\b(?:bye|goodbye|see you|adiós|hasta luego|tschüss|auf wiedersehen|au revoir|arrivederci|пока|до свидания)\b",
    "how": r"你好吗|你怎么样|\b(?:how are you|how's it going|cómo estás|wie geht|comment ça va|ça va|come stai|как дела)\b",
    "music": r"音乐|听歌|歌曲|\b(?:m[uú]si|song|guitar|piano|jazz|rock|rap\b|джаз|рок\b|рэп|canci[oó]|chanson|lied|canzon|музык|песн)",
    "travel": r"旅行|旅游|出国|\b(?:travel|trip|viaj|reis|voyag|viagg|путешеств|поездк)",
    "food": r"做饭|吃|美食|做菜|\b(?:food|cook|pizza|comida|cocin|essen|koch|cuisin|cucin|cibo|ед[ауеы]|готовить)",
    "movie": r"电影|\b(?:film|movie|pel[ií]cul|cin[eé]|кино|фильм)",
    "game": r"游戏|\b(?:game|gaming|juego|videojuego|spiel|jeu|gioc|videogio|игр)",
    "sport": r"运动|足球|篮球|\b(?:sport|football|soccer|basket|f[uú]tbol|deporte|fussball|calcio|спорт|футбол)",
    "learning": r"学习|上课|学校|\b(?:school|learn|study|escuela|aprend|schul|lern|école|étudi|scuola|impar|школ|учеб|учёб)",
    "books": r"读书|看书|小说|\b(?:books?\b|read(?:ing)?\b|libro|leer|buch|lesen|livre|lire|legg|книг|читать)",
    "pets": r"宠物|猫|狗|\b(?:pets?|dogs?|cats?|animals?|mascotas?|gatos?|perros?|hund|katze|chien|mon chat|un chat|chats|cane|gatto|кошка|кот|собака|питомец)\b",
    "thanks": r"谢谢|\b(?:thanks|thank you|gracias|danke|merci|grazie|спасибо)\b",
    "day": r"今天|你好|\b(?:hi\b|hello|today|hola|hoy|hallo|heute|bonjour|salut|aujourd|ciao|oggi|привет|сегодня)",
}


_LANGUAGES = ("ru", "en", "zh", "es", "de", "fr", "it")
_START = {
    "open": ("Хочу поговорить о…", "I’d like to talk about…", "我想聊聊…", "Me gustaría hablar de…", "Ich möchte über … sprechen.", "J’aimerais parler de…", "Vorrei parlare di…"),
    "music": ("Я часто слушаю…", "I often listen to…", "我经常听…", "A menudo escucho…", "Ich höre oft…", "J’écoute souvent…", "Ascolto spesso…"),
    "travel": ("Я хочу посетить…", "I want to visit…", "我想去…", "Quiero visitar…", "Ich möchte … besuchen.", "Je veux visiter…", "Voglio visitare…"),
    "food": ("Я хочу научиться готовить…", "I want to learn to cook…", "我想学做…", "Quiero aprender a cocinar…", "Ich möchte lernen, … zu kochen.", "Je veux apprendre à cuisiner…", "Voglio imparare a cucinare…"),
    "movie": ("Советую…", "I recommend…", "我推荐…", "Recomiendo…", "Ich empfehle…", "Je recommande…", "Consiglio…"),
    "day": ("Сегодня я…", "Today I…", "今天我…", "Hoy yo…", "Heute habe ich…", "Aujourd’hui, j’ai…", "Oggi ho…"),
    "interest": ("Мне особенно нравится…", "I especially like…", "我特别喜欢…", "Me gusta especialmente…", "Ich mag besonders…", "J’aime surtout…", "Mi piace soprattutto…"),
    "example": ("Например…", "For example…", "比如…", "Por ejemplo…", "Zum Beispiel…", "Par exemple…", "Per esempio…"),
}


def _starter(language: str, history: list[dict]) -> str:
    last = next((m.get("text") for m in reversed(history) if m.get("role") == "assistant"), "")
    key = next((k for k, row in _QUESTIONS.items() if row[language] == last), "open")
    if key in {"books", "pets", "game", "sport", "learning"}:
        key = "interest"
    line = _START.get(key, _START["open"])
    return f"{line[_LANGUAGES.index(language)]} — {line[0]}"


def scene(language: str) -> dict:
    opening = _QUESTIONS["open"]
    return {
        "id": "free", "title": "Свободная тема", "group": "Свободная тема",
        "blurb": "Предложи свою тему или задай вопрос", "npc": "Собеседник",
        "opening": opening[language], "translation": opening["ru"],
    }


def practice(language: str, history: list[dict], text: str) -> dict:
    initial = scene(language)
    if not text.strip():
        return {
            "reply": "", "correction": None, "source": "demo", "npc": initial["npc"],
            "opening": "" if history else initial["opening"],
            "hint_ru": _starter(language, history),
        }
    # An explicit topic change takes priority. For a short follow-up, use the
    # last user message as context. Never echo the user's text or claim to grade it.
    recent = history[-6:]
    previous = next((m["text"] for m in reversed(recent) if m.get("role") == "user"), "")
    asked = {m["text"] for m in recent if m.get("role") == "assistant"}
    social = {"how", "thanks", "bye"}
    topic = next((key for current, line in ((True, text), (False, previous))
                  for key, pattern in _TOPICS.items()
                  if (current or key not in social) and re.search(pattern, line.casefold())), None)
    candidates = [topic, "more", "interest", "example", "next", "open"]
    question = next((_QUESTIONS[key] for key in candidates
                     if key and _QUESTIONS[key][language] not in asked), _QUESTIONS["more"])
    return {
        "reply": question[language], "translation": question["ru"], "correction": None,
        "study": {"front": question[language], "back": question["ru"]},
        "hint_ru": "Сейчас без ИИ. Это фраза для практики.",
        "npc": initial["npc"], "opening": "", "source": "demo",
    }
