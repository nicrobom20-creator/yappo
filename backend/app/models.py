from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.clock import naive_utc
from app.db import Base


def utcnow() -> datetime:
    return naive_utc()


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str] = mapped_column(String(64), default="")
    first_name: Mapped[str] = mapped_column(String(128), default="")
    language: Mapped[str] = mapped_column(String(8), default="")
    mascot: Mapped[str] = mapped_column(String(16), default="")
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Moscow")
    reminder_time: Mapped[str] = mapped_column(String(5), default="")
    daily_goal: Mapped[int] = mapped_column(Integer, default=15)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    streak: Mapped[int] = mapped_column(Integer, default=0)
    last_study_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_study_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_reminder_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    streak_ping_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    freeze_week: Mapped[str] = mapped_column(String(12), default="")
    last_league: Mapped[str] = mapped_column(String(16), default="")
    premium_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    referral_code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    referred_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    onboarded: Mapped[bool] = mapped_column(Boolean, default=False)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    public_id: Mapped[str | None] = mapped_column(String(16), unique=True, nullable=True)
    languages: Mapped[str] = mapped_column(String(64), default="")
    english_level: Mapped[str] = mapped_column(String(32), default="")
    study_goal: Mapped[str] = mapped_column(String(32), default="")
    placement_level: Mapped[str] = mapped_column(String(32), default="")
    trial_used: Mapped[bool] = mapped_column(Boolean, default=False)
    coins: Mapped[int] = mapped_column(Integer, default=0)
    equipped: Mapped[str] = mapped_column(String(32), default="")
    equipped_slots: Mapped[str] = mapped_column(Text, default="")
    claimed_sets: Mapped[str] = mapped_column(Text, default="")
    last_chest_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    acquisition_source: Mapped[str] = mapped_column(String(24), default="")
    private_profile: Mapped[bool] = mapped_column(Boolean, default=False)
    kids_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    boost_freeze: Mapped[int] = mapped_column(Integer, default=0)
    boost_double: Mapped[int] = mapped_column(Integer, default=0)
    look_name: Mapped[str] = mapped_column(String(32), default="")
    look_tint: Mapped[str] = mapped_column(String(16), default="")
    reminders_on: Mapped[bool] = mapped_column(Boolean, default=True)
    streak_freeze_week: Mapped[str] = mapped_column(String(12), default="")
    age_band: Mapped[str] = mapped_column(String(16), default="")
    consent_terms_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    consent_voice_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    crackers: Mapped[int] = mapped_column(Integer, default=0)
    pet_joy: Mapped[int] = mapped_column(Integer, default=82)
    pet_full: Mapped[int] = mapped_column(Integer, default=70)
    pet_energy: Mapped[int] = mapped_column(Integer, default=88)
    pet_since: Mapped[date | None] = mapped_column(Date, nullable=True)
    pet_tick: Mapped[date | None] = mapped_column(Date, nullable=True)
    shield_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    shield_month: Mapped[str] = mapped_column(String(7), default="")
    shield_used: Mapped[int] = mapped_column(Integer, default=0)
    autorenew: Mapped[bool] = mapped_column(Boolean, default=True)
    mistake_ping: Mapped[date | None] = mapped_column(Date, nullable=True)
    # First-touch partner. No FK: partners.user_id already points at users.
    partner_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    partner_link_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cefr: Mapped[str] = mapped_column(String(8), default="")
    level_override: Mapped[str] = mapped_column(String(8), default="")
    adaptive_answers: Mapped[int] = mapped_column(Integer, default=0)
    last_lesson_key: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TrialGrant(Base):
    """One Premium trial per Telegram id, kept after the account is deleted."""

    __tablename__ = "trial_grants"

    telegram_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Duel(Base):
    __tablename__ = "duels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(8), unique=True, index=True)
    language: Mapped[str] = mapped_column(String(8), default="en", server_default="en")
    host_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    guest_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    host_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    guest_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    settled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class WordCard(Base):
    __tablename__ = "word_cards"
    __table_args__ = (UniqueConstraint("user_id", "front"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    front: Mapped[str] = mapped_column(String(180))
    back: Mapped[str] = mapped_column(String(180))
    box: Mapped[int] = mapped_column(Integer, default=1)
    due: Mapped[date] = mapped_column(Date, default=lambda: naive_utc().date())
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class OwnedItem(Base):
    __tablename__ = "owned_items"
    __table_args__ = (UniqueConstraint("user_id", "item_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    item_id: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Progress(Base):
    __tablename__ = "progress"
    __table_args__ = (UniqueConstraint("user_id", "node_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    node_id: Mapped[str] = mapped_column(String(64))
    mistakes: Mapped[int] = mapped_column(Integer, default=0)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class UsageDay(Base):
    __tablename__ = "usage_days"
    __table_args__ = (UniqueConstraint("user_id", "day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    lessons: Mapped[int] = mapped_column(Integer, default=0)
    chats: Mapped[int] = mapped_column(Integer, default=0)
    hints: Mapped[int] = mapped_column(Integer, default=0)
    call_seconds: Mapped[int] = mapped_column(Integer, default=0)


class XpEvent(Base):
    __tablename__ = "xp_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    amount: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class Achievement(Base):
    __tablename__ = "achievements"
    __table_args__ = (UniqueConstraint("user_id", "code"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    code: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    order_id: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    plan: Mapped[str] = mapped_column(String(16))
    amount: Mapped[str] = mapped_column(String(16))
    currency: Mapped[str] = mapped_column(String(8), default="RUB")
    status: Mapped[str] = mapped_column(String(16), default="pending")
    payment_id: Mapped[str] = mapped_column(String(80), default="")
    pay_url: Mapped[str] = mapped_column(Text, default="")
    is_test: Mapped[bool] = mapped_column(Boolean, default=False)
    days: Mapped[int] = mapped_column(Integer, default=30)
    premium_applied: Mapped[bool] = mapped_column(Boolean, default=False)
    method: Mapped[str] = mapped_column(String(16), default="rollypay")
    charge_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    recurring: Mapped[bool] = mapped_column(Boolean, default=False)
    subscription_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    gift_code: Mapped[str] = mapped_column(String(16), default="")
    gift_claimed_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Mistake(Base):
    """A phrase the learner missed. The review tray reads the heaviest ones."""

    __tablename__ = "mistakes"
    __table_args__ = (UniqueConstraint("user_id", "phrase"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    phrase: Mapped[str] = mapped_column(String(180))
    translation: Mapped[str] = mapped_column(String(180), default="")
    misses: Mapped[int] = mapped_column(Integer, default=1)
    last_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    error_type: Mapped[str] = mapped_column(String(16), default="")
    interval_days: Mapped[int] = mapped_column(Integer, default=1)
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class GameResult(Base):
    """Best score for a mini-game. Memory uses an empty scene key."""

    __tablename__ = "game_results"
    __table_args__ = (UniqueConstraint("user_id", "game", "scene"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    game: Mapped[str] = mapped_column(String(16))
    scene: Mapped[str] = mapped_column(String(32), default="")
    best_score: Mapped[int] = mapped_column(Integer, default=0)
    best_moves: Mapped[int] = mapped_column(Integer, default=0)
    best_seconds: Mapped[int] = mapped_column(Integer, default=0)
    xp_total: Mapped[int] = mapped_column(Integer, default=0)
    played: Mapped[int] = mapped_column(Integer, default=0)
    last_xp_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    plays_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    day_plays: Mapped[int] = mapped_column(Integer, default=0)
    day_coins: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class GameRound(Base):
    """One server-scored mini-game. The answer key never goes to the client."""

    __tablename__ = "game_rounds"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    game: Mapped[str] = mapped_column(String(32), index=True)
    answer_key: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    score: Mapped[int] = mapped_column(Integer, default=0)


class PremiumReminder(Base):
    """One row per user, expiry instant, and reminder kind. Restarts must not send twice."""

    __tablename__ = "premium_reminders"
    __table_args__ = (UniqueConstraint("user_id", "until_key", "kind"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    until_key: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PaymentEvent(Base):
    __tablename__ = "payment_events"
    __table_args__ = (UniqueConstraint("dedupe_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dedupe_key: Mapped[str] = mapped_column(String(160))
    order_id: Mapped[str] = mapped_column(String(80), index=True)
    event_type: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class ChannelPost(Base):
    """One preview or channel publication sent by the admin Mini App."""

    __tablename__ = "channel_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    kind: Mapped[str] = mapped_column(String(16))
    channel: Mapped[str] = mapped_column(String(64), default="")
    text: Mapped[str] = mapped_column(Text, default="")
    has_photo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Admin(Base):
    """People allowed into the private admin bot. The owner is not stored here."""

    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[str] = mapped_column(String(64), default="")
    can_invite: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Partner(Base):
    """A channel that applied to the partner program. Status pending until the owner approves."""

    __tablename__ = "partners"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    channel: Mapped[str] = mapped_column(String(128), default="")
    audience: Mapped[int] = mapped_column(Integer, default=0)
    channel_url: Mapped[str] = mapped_column(String(160), default="")
    promotion: Mapped[str] = mapped_column(String(300), default="")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, default=utcnow)
    require_verified_email: Mapped[bool] = mapped_column(Boolean, default=False)
    application_number: Mapped[int] = mapped_column(Integer, default=1)
    payout_method: Mapped[str] = mapped_column(String(16), default="")
    payout_requisites: Mapped[str] = mapped_column(String(255), default="")
    payouts_frozen: Mapped[bool] = mapped_column(Boolean, default=False)
    payout_review_id: Mapped[str] = mapped_column(String(32), default="")
    fraud_note: Mapped[str] = mapped_column(String(255), default="")
    email: Mapped[str] = mapped_column(String(255), default="")
    phone: Mapped[str] = mapped_column(String(20), default="")
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verified_telegram_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    contact_token: Mapped[str] = mapped_column(String(64), default="")
    contact_purpose: Mapped[str] = mapped_column(String(16), default="")
    pending_chat: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    code_hash: Mapped[str] = mapped_column(String(64), default="")
    code_expires: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    code_tries: Mapped[int] = mapped_column(Integer, default=0)
    audience_tier: Mapped[str] = mapped_column(String(16), default="")
    tg_chat_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    notify_sales: Mapped[bool] = mapped_column(Boolean, default=True)
    notify_token: Mapped[str] = mapped_column(String(64), default="")
    notify_expires: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class PartnerLink(Base):
    __tablename__ = "partner_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), index=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(80), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PartnerClick(Base):
    """One row per person per link. Opening the bot again does not add another click."""

    __tablename__ = "partner_clicks"
    __table_args__ = (UniqueConstraint("link_id", "telegram_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    link_id: Mapped[int] = mapped_column(ForeignKey("partner_links.id"), index=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True)
    ip: Mapped[str] = mapped_column(String(64), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PartnerAccrual(Base):
    """50% of net revenue for one paid order. order_id is unique so a replayed webhook is a no-op."""

    __tablename__ = "partner_accruals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), index=True)
    link_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    gross: Mapped[str] = mapped_column(String(16), default="0.00")
    fee: Mapped[str] = mapped_column(String(16), default="0.00")
    # Only new accruals using the fallback provider fee carry a provisional
    # marker. Preserve the partner rate agreed at the time of this sale.
    pending_fee_share_rate: Mapped[str | None] = mapped_column(String(32), nullable=True)
    net: Mapped[str] = mapped_column(String(16), default="0.00")
    share: Mapped[str] = mapped_column(String(16), default="0.00")
    status: Mapped[str] = mapped_column(String(16), default="held")
    hold_until: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PartnerPayerSignal(Base):
    """Keyed, partner-specific comparison tags. Never store raw payer data."""
    __tablename__ = "partner_payer_signals"

    accrual_id: Mapped[int] = mapped_column(ForeignKey("partner_accruals.id"), primary_key=True)
    tag: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False)


class PartnerPayout(Base):
    __tablename__ = "partner_payouts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), index=True)
    amount: Mapped[str] = mapped_column(String(16))
    method: Mapped[str] = mapped_column(String(16), default="rub")
    requisites: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[str] = mapped_column(String(16), default="requested")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class PartnerSession(Base):
    """Cabinet session. The cookie stores the raw token; the database stores its hash."""

    __tablename__ = "partner_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    csrf: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PartnerLogin(Base):
    """One-time cabinet link from /partner. The widget is the other way in."""

    __tablename__ = "partner_logins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    token: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PartnerPromoCode(Base):
    """A partner-chosen code. Rewards live in reward_json so admin can override them."""

    __tablename__ = "partner_promo_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True, index=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), index=True)
    tier: Mapped[str] = mapped_column(String(16), default="micro")
    reward_json: Mapped[str] = mapped_column(Text, default="{}")
    max_uses: Mapped[int | None] = mapped_column(Integer, nullable=True)
    uses: Mapped[int] = mapped_column(Integer, default=0)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PromoRedemption(Base):
    """One partner promo per user, and one use of a given code per user."""

    __tablename__ = "promo_redemptions"
    __table_args__ = (
        UniqueConstraint("user_id"),
        UniqueConstraint("user_id", "code_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    code_id: Mapped[int] = mapped_column(ForeignKey("partner_promo_codes.id"), index=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("partners.id"), index=True)
    attributed: Mapped[bool] = mapped_column(Boolean, default=False)
    reward_snapshot_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PromoAttempt(Base):
    """Every redeem try, including misses, so the hourly cap survives a restart."""

    __tablename__ = "promo_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class ReferralReward(Base):
    __tablename__ = "referral_rewards"
    __table_args__ = (UniqueConstraint("referrer_id", "referee_id", "kind"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    referrer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    referee_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32))
    amount: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CoursePace(Base):
    """One current course setting per learner and language, no recordings or answer history."""
    __tablename__ = "course_pace"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    language: Mapped[str] = mapped_column(String(8), primary_key=True)
    band: Mapped[str] = mapped_column(String(16))
    clean: Mapped[int] = mapped_column(default=0)
    reason: Mapped[str] = mapped_column(String(16), default="initial")


class StudyCheck(Base):
    """One bounded checkpoint per learner and course node."""
    __tablename__ = "study_checks"
    __table_args__ = (UniqueConstraint("user_id", "node_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    node_id: Mapped[str] = mapped_column(String(64))
    token: Mapped[str] = mapped_column(String(32), unique=True)
    questions: Mapped[str] = mapped_column(Text)
    mistakes: Mapped[int] = mapped_column(default=0)
    started_at: Mapped[datetime] = mapped_column(default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(nullable=True)


class AuditEntry(Base):
    """Append-only at the application layer. No credentials or payout details."""
    __tablename__ = "audit_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[int] = mapped_column(BigInteger)
    action: Mapped[str] = mapped_column(String(48))
    target: Mapped[int] = mapped_column(BigInteger)
    detail: Mapped[str] = mapped_column(String(96), default="")
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)




class SkillRating(Base):
    """Elo 0–1000 for one of the four English skills."""

    __tablename__ = "skill_rating"
    __table_args__ = (UniqueConstraint("user_id", "skill"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    skill: Mapped[str] = mapped_column(String(16))
    score: Mapped[int] = mapped_column(Integer, default=140)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SeenItem(Base):
    """Phrase ids already shown to this learner, so lessons do not repeat."""

    __tablename__ = "seen_items"
    __table_args__ = (UniqueConstraint("user_id", "item_id", "lesson_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    item_id: Mapped[str] = mapped_column(String(64), index=True)
    lesson_key: Mapped[str] = mapped_column(String(64), index=True)
    seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class LessonRun(Base):
    """Assembled adaptive lesson plus mid-lesson difficulty state."""

    __tablename__ = "lesson_runs"
    __table_args__ = (UniqueConstraint("user_id", "lesson_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    lesson_key: Mapped[str] = mapped_column(String(64), index=True)
    payload: Mapped[str] = mapped_column(Text, default="")
    clean_streak: Mapped[int] = mapped_column(Integer, default=0)
    error_skill: Mapped[str] = mapped_column(String(16), default="")
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    difficulty_shift: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CefrCertificate(Base):
    """Publicly verifiable Yappo English level certificate."""

    __tablename__ = "cefr_certificates"
    __table_args__ = (UniqueConstraint("user_id", "level"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    code: Mapped[str] = mapped_column(String(24), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80), default="")
    level: Mapped[str] = mapped_column(String(8))
    scores: Mapped[str] = mapped_column(Text, default="{}")
    issued_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class WordMemory(Base):
    """Existing word IDs and due dates remain valid while a card awaits its first review."""
    __tablename__ = "word_memory"
    term: Mapped[str | None] = mapped_column(String(180))
    card_id: Mapped[int] = mapped_column(ForeignKey("word_cards.id", ondelete="CASCADE"), primary_key=True)
    state: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(default=0)
    language: Mapped[str | None] = mapped_column(String(8))


class DailyPractice(Base):
    """One private answer key per learner, language and local day."""
    __tablename__ = "daily_practice"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    language: Mapped[str] = mapped_column(String(8), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    tasks: Mapped[str] = mapped_column(Text)
    first_result: Mapped[str | None] = mapped_column(String(8))
    passed: Mapped[bool] = mapped_column(default=False)


class CityTrip(Base):
    """Bounded course state. Holds exercise IDs, grades and difficulty only."""
    __tablename__ = "city_trips"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    city: Mapped[str] = mapped_column(String(24), primary_key=True)
    state: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TripStop(Base):
    """First verified completion per stop. Replays never increase the count."""
    __tablename__ = "trip_stops"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    city: Mapped[str] = mapped_column(String(24), primary_key=True)
    stop: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date)
    # Older stamps only recorded a local date, which cannot identify a UTC day.
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
