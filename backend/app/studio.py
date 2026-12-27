"""Resumable English field trip and a private weekly learning journal."""
import json
import secrets
from datetime import timedelta

from sqlalchemy import func, select

from app import course_pace
from app.clock import naive_utc
from app.locking import locked_row
from app.london_trip import BANDS, LABELS, SKILLS, STOPS, exercise
from app.models import CityTrip, DailyPractice, TripStop, UsageDay, User, WordCard
from app.services import ServiceError, _mark_studied, _today, completed_study_days, is_premium, serialize_user

CITY = "london"
TOTAL = len(STOPS) * len(SKILLS)


def _stamp_filter(user):
    # TripStop's primary key guarantees one stamp per learner, city and stop.
    return (TripStop.user_id == user.id, TripStop.city == CITY, TripStop.stop.between(1, len(STOPS)))


def london_complete(session, user):
    return session.scalar(select(func.count(TripStop.stop)).where(*_stamp_filter(user))) == len(STOPS)


def passport(session, user):
    """Read verified stamps and the current attempt in one query, even on a replay."""
    saved = select(CityTrip.state).filter_by(user_id=user.id, city=CITY).scalar_subquery()
    stamps, raw = session.execute(
        select(func.count(TripStop.stop), saved).where(*_stamp_filter(user))
    ).one()
    try:
        state = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        state = {}
    pos = state.get("pos") if isinstance(state, dict) else None
    return dict(stamps=stamps, position=pos if type(pos) is int and 0 <= pos <= TOTAL else 0)


def _new(level, best=0):
    return dict(pos=0, best=best, levels=[level] * 3, clean=[0]*3, first=[], support=False, failed=False)


def _view(state):
    pos = state["pos"]
    stop = min(pos // 3, len(STOPS)-1)
    title, goal, icon, scene = STOPS[stop]
    result = dict(position=pos, total=TOTAL, title=title, goal=goal, scene=scene,
                  keepsake=icon, levels=state["levels"], done=state["best"], stop=stop,
                  passport=dict(stamps=state["best"], position=pos),
                  token=state["token"], first=state["first"])
    if pos < TOTAL:
        skill = pos % 3
        level = state["levels"][skill]
        task = exercise(pos, level)
        options = task["options"]
        secrets.SystemRandom().shuffle(options)
        result["task"] = dict(skill=SKILLS[skill], label=LABELS[skill], level=level, band=BANDS[level],
                              prompt=task["prompt"], cue=task["cue"], options=options,
                              transcript=state["support"] and skill == 0)
    return result


def trip(session, user, action="open", token="", answer=""):
    user = locked_row(session, User, User.id == user.id)
    if not user.onboarded or user.language != "en":
        raise ServiceError(400, "Эта поездка пока доступна в курсе английского.")
    stamps = set(session.scalars(select(TripStop.stop).where(*_stamp_filter(user))))
    row = session.get(CityTrip, (user.id, CITY), populate_existing=True)
    if row is None:
        if action != "open":
            raise ServiceError(409, "Сначала открой поездку.")
        row = CityTrip(user_id=user.id, city=CITY)
        level = course_pace.BANDS.index(course_pace.route(session, user).band)
        state = _new(level, best=len(stamps))
        session.add(row)
    else:
        state = json.loads(row.state)
        state["best"] = len(stamps)
        if action == "open":
            return _view(state)
        if not token or state["token"] != token:
            raise ServiceError(409, "Задание уже изменилось. Продолжи с сохранённого места.")
    pos = state["pos"]
    skill = pos % 3
    level = state["levels"][skill]
    feedback = None
    completed = False
    if action == "restart" and pos == TOTAL:
        previous = state["levels"]
        state = _new(0, best=state["best"])
        state["levels"] = previous
    elif action != "open":
        if pos >= TOTAL:
            raise ServiceError(409, "Поездка завершена.")
        task = exercise(pos, level)
        if action in ("easier", "harder"):
            delta = 1 if action == "harder" else -1
            if not 0 <= level + delta < len(BANDS):
                raise ServiceError(400, "Выбери другую сложность.")
            state["levels"][skill] += delta
            state["clean"][skill] = 0
            state["support"] = False
        elif action == "text" and skill == 0:
            state["support"] = True
        elif action == "answer":
            given = answer.strip()
            if not given or (task["options"] and given not in task["options"]):
                raise ServiceError(422, "Ответь на текущее задание.")
            correct = given.casefold().strip(".!?") == task["answer"].casefold().strip(".!?")
            feedback = dict(ok=correct, note=task["note"], answer=task["answer"])
            if not correct:
                state["failed"] = True
                state["clean"][skill] = 0
            else:
                first = not state["failed"] and not state["support"]
                state["first"].append("clean" if first else "retry" if state["failed"] else "text")
                state["clean"][skill] = state["clean"][skill] + 1 if first else 0
                if state["failed"] and level and not state["support"]:
                    state["levels"][skill] -= 1
                elif state["clean"][skill] >= 2 and level < 2:
                    state["levels"][skill] += 1
                    state["clean"][skill] = 0
                state["pos"] += 1
                stop, remaining = divmod(state["pos"], len(SKILLS))
                if remaining == 0 and stop not in stamps:
                    state["best"] += 1
                    completed_at = naive_utc()
                    today = _today(user, completed_at)
                    session.add(TripStop(user_id=user.id, city=CITY, stop=stop, day=today,
                                         completed_at=completed_at))
                    _mark_studied(user, completed_at, today)
                    completed = True
                state["failed"] = state["support"] = False
        else:
            raise ServiceError(400, "Действие недоступно.")
    state["token"] = secrets.token_hex(16)
    row.state = json.dumps(state)
    row.updated_at = naive_utc()
    session.commit()
    return {**_view(state), "feedback": feedback, **({"user":serialize_user(session,user)} if completed else {})}


def journal(session, user, now=None):
    today = _today(user, now)
    week = today - timedelta(days=6)
    days = list(session.scalars(select(UsageDay).filter_by(user_id=user.id)
                                .where(UsageDay.day.between(week, today))))
    daily = session.execute(select(DailyPractice.day, DailyPractice.first_result, DailyPractice.passed, DailyPractice.language)
                            .where(DailyPractice.user_id == user.id, DailyPractice.day.between(week, today))).all()
    attended = {d.day for d in days if d.lessons or d.chats or d.call_seconds}
    attended.update(d.day for d in daily if d.first_result)
    progress = completed_study_days(session, user, week, today)
    attended.update(progress)
    lessons = len(progress)
    # Stamps belong to the collection for life, but only recent ones count this week.
    stamps = session.scalars(select(TripStop.day).where(*_stamp_filter(user))).all()
    recent = [day for day in stamps if week <= day <= today]
    attended.update(recent)
    lessons += len(recent)
    due = session.scalar(select(func.count()).select_from(WordCard).filter_by(user_id=user.id)
                         .where(WordCard.due <= today))
    results = "".join(d.first_result or "" for d in daily)
    row = session.get(CityTrip, (user.id, CITY)) if user.language == "en" else None
    state = json.loads(row.state) if row else None
    target = "/daily"
    why = "Разомнись в коротком диалоге."
    if due:
        target, why = "/words", f"Слов на повторение сегодня — {due}."
    elif state and state["pos"] < TOTAL:
        target = "/trip"
        why = (f'Продолжи поездку. Следующая остановка — «{STOPS[state["pos"]//3][0]}».'
               if state["pos"] else "Начни поездку по Лондону с аэропорта.")
    elif any(d.day == today and d.language == user.language and d.passed for d in daily):
        target = "/trip" if user.language == "en" and not state else "/"
        why = "Попробуй новую ситуацию в Лондоне." if target == "/trip" else "Диалог дня пройден. Можно продолжить на карте."
    detail = None
    if is_premium(user, naive_utc(now)):
        detail = dict(sessions=[dict(day=(week+timedelta(days=n)).isoformat(),
                                     active=week+timedelta(days=n) in attended) for n in range(7)],
                      practice=[dict(label=label, total=len(results[i::4]), correct=results[i::4].count("1"))
                                for i, label in enumerate(("Первая фраза", "Вторая фраза", "Выбор реплики", "Сборка ответа"))])
    return dict(active=len(attended), lessons=lessons, calls=sum((d.call_seconds or 0)//12 for d in days),
                answered=len(results), correct=results.count("1"), due=due, target=target, why=why, detail=detail,
                collection=len(stamps) if user.language == "en" else 0,
                trip=[dict(name=label, band=BANDS[state["levels"][i]], clean=state["first"][i::3].count("clean"),
                           total=len(state["first"][i::3]) - state["first"][i::3].count("text"), text=state["first"][i::3].count("text"))
                      for i, label in enumerate(LABELS)] if state else [])
