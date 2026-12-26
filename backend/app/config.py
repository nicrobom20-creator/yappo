from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    bot_token: str = ""
    bot_username: str = "YappoLang_Bot"
    bot_mode: str = "webhook"
    webapp_url: str = "http://localhost:5173"
    webapp_short_name: str = ""
    public_base_url: str = "http://localhost:8000"
    admin_telegram_id: int = 0
    admin_bot_token: str = ""
    partners_bot_token: str = Field(
        default="", repr=False,
        validation_alias=AliasChoices("PARTNERS_BOT_TOKEN", "YAPPO_PARTNERS_BOT_TOKEN", "partners_bot_token"),
    )
    partners_bot_username: str = ""
    owner_telegram_id: int = 0
    yappo_channel: str = "@yappolang"
    app_secret: str = "dev-only-change-me"
    database_url: str = "sqlite:///./yappo.db"
    demo_mode: bool = True
    public_demo: bool = False
    expose_docs: bool = False

    free_lessons_per_day: int = 3
    free_chat_messages_per_day: int = 5

    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    # Comma list of Gemini models tried for speech when the main one is overloaded.
    gemini_stt_fallback: str = "gemini-3.1-flash-lite"
    stt_api_key: str = ""
    stt_base_url: str = "https://api.openai.com/v1"
    stt_model: str = "whisper-1"

    rollypay_api_key: str = ""
    rollypay_signing_secret: str = ""
    rollypay_test: bool = True
    rollypay_api_url: str = "https://rollypay.io"
    premium_month_rub: str = "199.00"
    premium_year_rub: str = "1999.00"
    premium_month_days: int = 30
    premium_year_days: int = 365
    stars_price_month: int = 199
    stars_price_year: int = 1999

    referral_join_xp: int = 50
    referral_premium_days: int = 7

    # Partner program. Change these without touching the accrual code.
    partner_share: str = "0.50"
    partner_hold_days: int = 14
    partner_min_payout_rub: str = "1000.00"
    # Stars are valued at the ruble tariff, then this share is the Telegram fee.
    partner_stars_fee_rate: str = "0.10"
    # Used only when a RollyPay payment does not include its own fee.
    partner_rollypay_fee_rate: str = "0.10"
    partner_session_days: int = 14
    partner_require_verified_email: bool = False

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = Field(default="", repr=False)
    smtp_password: str = Field(default="", repr=False)
    smtp_from: str = Field(default="", repr=False)
    gmail_client_id: str = Field(default="", repr=False)
    gmail_client_secret: str = Field(default="", repr=False)
    gmail_refresh_token: str = Field(default="", repr=False)
    gmail_from: str = Field(default="", repr=False)

    reminder_poll_seconds: int = 30
    webhook_max_age_seconds: int = 300
    static_dir: str = ""

    @property
    def rollypay_enabled(self) -> bool:
        """Only offer real external invoices when the webhook can verify payments."""
        return bool(
            self.rollypay_api_key.strip()
            and self.rollypay_signing_secret.strip()
            and not self.rollypay_test
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
