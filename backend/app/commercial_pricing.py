"""Proposed launch prices, still sandbox-only until explicitly approved."""
from app.provider_cost import CALL_CEILING_MICROUSD

PACKAGES = {
    "starter": {"credits": 100, "cents": 199},
    "growth": {"credits": 500, "cents": 699},
    "pro": {"credits": 1500, "cents": 1999},
}
# Planning allowances, not actual Stripe fees or a profit guarantee.
# Up to 6% + 30 US cents per card purchase, plus two AI attempts/credit.
FEE_PERCENT = 6
FIXED_FEE_CENTS = 30
ATTEMPTS_PER_CREDIT = 2
MIN_CONTRIBUTION_PERCENT = 20


def package_economics(package):
    credits, cents = package["credits"], package["cents"]
    if type(credits) is not int or type(cents) is not int or min(credits, cents) <= 0:
        raise ValueError("Invalid commercial package.")
    fees = (cents * FEE_PERCENT + 99) // 100 + FIXED_FEE_CENTS
    ai = (credits * ATTEMPTS_PER_CREDIT * CALL_CEILING_MICROUSD + 9999) // 10000
    return {"price_cents": cents, "fee_reserve_cents": fees,
            "ai_reserve_cents": ai, "contribution_cents": cents - fees - ai}


def assert_viable_package(package):
    report = package_economics(package)
    if report["contribution_cents"] * 100 < (
        report["price_cents"] * MIN_CONTRIBUTION_PERCENT
    ):
        raise ValueError("Package does not meet minimum contribution allowance.")
    return report
