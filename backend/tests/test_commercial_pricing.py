import pytest
from app import billing, commercial_pricing
from test_billing import account


def test_all_packages_have_margin_for_two_attempts():
    results = {name: commercial_pricing.assert_viable_package(package)
               for name, package in commercial_pricing.PACKAGES.items()}
    assert results["starter"]["contribution_cents"] == 77
    assert results["growth"]["contribution_cents"] == 227
    assert results["pro"]["contribution_cents"] == 649


def test_unprofitable_package_blocked():
    with pytest.raises(ValueError):
        commercial_pricing.assert_viable_package({"credits": 1500, "cents": 999})


def test_checkout_prices_and_card_only(account, monkeypatch):
    import stripe
    client, _, headers = account
    monkeypatch.setenv("RESUMEPILOT_STRIPE_TEST_MODE", "1")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_fake")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_fake")
    monkeypatch.setenv("RESUMEPILOT_PUBLIC_ORIGIN", "http://localhost:8080")
    requests = []
    class Session:
        def __init__(self, index):
            self.id = f"cs_test_synthetic_{index}"
            self.url = f"https://checkout.stripe.com/c/pay/cs_test_synthetic_{index}"
    def create(**kwargs):
        requests.append(kwargs)
        return Session(len(requests))
    monkeypatch.setattr(stripe.checkout.Session, "create", create)
    for name, package in commercial_pricing.PACKAGES.items():
        response = client.post("/api/billing/checkout", headers=headers,
                               json={"package": name, "amount": 1, "credits": 999999})
        assert response.status_code == 200
        request = requests[-1]
        assert request["payment_method_types"] == ["card"]
        assert request["line_items"][0]["price_data"]["unit_amount"] == package["cents"]
        assert request["line_items"][0]["price_data"]["product_data"]["name"] == f"ResumePilot {package['credits']} credits"
    monkeypatch.setitem(billing.PACKAGES, "pro", {"credits": 1500, "cents": 999})
    response = client.post("/api/billing/checkout", headers=headers, json={"package": "pro"})
    assert response.status_code == 503
    assert len(requests) == 3
