"""Fail-closed GPT-6 Luna paid-request envelope.

Byte count plus a framing allowance is a conservative local estimate, not a
provider-enforced token or dollar cap. Review rates/usage before production.
"""
import json

APPROVED_MODEL = "gpt-6-luna"
MAX_MESSAGE_BYTES = 20_000
FRAMING_ALLOWANCE = 2_048
MAX_INPUT_TOKENS_ESTIMATE = MAX_MESSAGE_BYTES + FRAMING_ALLOWANCE
MAX_OUTPUT_TOKENS = 1_500
CALL_CEILING_MICROUSD = 4_000

# USD per million tokens equals micro-USD per token.
# Upper assumption: $0.125/M cache writes, +10% regional processing;
# $0.50/M output, +10%. Use integer arithmetic and round up.
def estimate_microusd(input_tokens, output_tokens):
    return (11 * input_tokens + 44 * output_tokens + 79) // 80


class InputCostLimitError(ValueError):
    """An individual input is too large; no paid request should be sent."""


def validate_paid_payload(payload):
    """Accept only the established text-only, single-completion Luna request."""
    required = {
        "model", "messages", "response_format", "max_completion_tokens",
        "reasoning_effort", "service_tier", "store",
    }
    if type(payload) is not dict or set(payload) != required:
        raise RuntimeError("Unsupported paid AI request settings.")
    if (
        payload["model"] != APPROVED_MODEL
        or payload["reasoning_effort"] != "none"
        or payload["service_tier"] != "default"
        or payload["store"] is not False
        or payload["response_format"] != {"type": "json_object"}
        or type(payload["max_completion_tokens"]) is not int
        or not 1 <= payload["max_completion_tokens"] <= MAX_OUTPUT_TOKENS
    ):
        raise RuntimeError("Unapproved paid AI model or request settings.")
    messages = payload["messages"]
    if (type(messages) is not list or len(messages) != 2
            or any(type(m) is not dict or set(m) != {"role", "content"}
                   or type(m["content"]) is not str for m in messages)
            or [m["role"] for m in messages] != ["system", "user"]):
        raise RuntimeError("Unsupported paid AI message structure.")
    try:
        length = len(json.dumps(messages, ensure_ascii=False,
                                separators=(",", ":")).encode("utf-8"))
    except UnicodeError:
        raise InputCostLimitError("Invalid text encoding.") from None
    if length > MAX_MESSAGE_BYTES:
        raise InputCostLimitError(
            "Resume and job requirements exceed the paid analysis size limit. "
            "Shorten the input; no AI credit is consumed."
        )
    estimate = estimate_microusd(length + FRAMING_ALLOWANCE,
                                  payload["max_completion_tokens"])
    if estimate > CALL_CEILING_MICROUSD:
        raise RuntimeError("Paid AI cost estimate exceeds the approved ceiling.")
    return estimate


def verify_paid_usage(usage, payload):
    """Refuse an unmetered or unexpectedly large response; do not retry."""
    if type(usage) is not dict:
        raise ValueError("Paid AI usage missing.")
    incoming, outgoing = usage.get("prompt_tokens"), usage.get("completion_tokens")
    if (type(incoming) is not int or type(outgoing) is not int
            or not 0 <= incoming <= MAX_INPUT_TOKENS_ESTIMATE
            or not 0 <= outgoing <= payload["max_completion_tokens"]
            or estimate_microusd(incoming, outgoing) > CALL_CEILING_MICROUSD):
        raise ValueError("Paid AI usage exceeded the approved envelope.")
    if "total_tokens" in usage and (
        type(usage["total_tokens"]) is not int
        or usage["total_tokens"] != incoming + outgoing
    ):
        raise ValueError("Invalid paid AI usage report.")
    return estimate_microusd(incoming, outgoing)
