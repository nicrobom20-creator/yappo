from datetime import datetime, timedelta

import pytest

from app.engagement import home_extra, subscription_view
from app.models import Payment, User

NOW = datetime(2026, 12, 27, 8)


def _subscriber(session):
    user = User(telegram_id=9113, referral_code="PRICES", premium_until=NOW + timedelta(days=10),
                timezone="UTC", autorenew=True)
    session.add(user)
    session.flush()
    return user


@pytest.mark.parametrize(("plan", "method", "currency", "amount", "label", "renew"), [
    ("month", "stars", "XTR", "150", "150 Stars в месяц", True),
    ("year", "stars", "XTR", "1999", "1 999 Stars в год", False),
    ("month", "rollypay", "RUB", "199.00", "199 ₽ в месяц", False),
    ("year", "rollypay", "RUB", "1275.50", "1 275,50 ₽ в год", False),
    ("month", "stars", "XTR", "1.25", "", True),
    ("month", "stars", "XTR", "invalid", "", True),
])
def test_subscription_reflects_receipt_not_current_tariff(session, plan, method, currency, amount, label, renew):
    user = _subscriber(session)
    session.add(Payment(user_id=user.id, order_id="original", plan=plan, method=method,
                        status="paid", amount=amount, currency=currency, paid_at=NOW))
    session.commit()
    view = subscription_view(session, user, NOW)
    assert view["price"] == label
    assert view["method"] == ("Telegram Stars" if method == "stars" else "Карта или СБП")
    assert view["autorenew"] is renew
    assert home_extra(session, user, NOW)["subscription"] == view


def test_subscription_uses_last_successful_payment_time_not_invoice_order(session):
    user = _subscriber(session)
    session.add(Payment(user_id=user.id, order_id="latest", plan="month", method="stars", currency="XTR",
                        amount="199", status="paid", paid_at=NOW))
    for order, plan, status, paid in [
        ("earlier", "year", "paid", NOW - timedelta(hours=1)),
        ("current-gift", "gift", "paid", NOW),
        ("refunded", "year", "refunded", NOW),
        ("unpaid", "year", "pending", None),
        ("legacy", "year", "paid", None),
    ]:
        session.add(Payment(user_id=user.id, order_id=order, plan=plan, method="rollypay", currency="RUB",
                            amount="1999.00", status=status, paid_at=paid))
    session.commit()
    assert subscription_view(session, user, NOW)["price"] == "199 Stars в месяц"
