"""Beanhelp: plain-English explanations of the farm's finances, using the Claude API.

Only works when online. The farm's numbers are worked out in Python
(core/calculations.py) and handed to Claude as facts; Claude explains them, it
doesn't do the maths.
"""

from __future__ import annotations

import os
import socket
from typing import Iterator

import anthropic

from core.calculations import SeasonSummary, category_changes, compare, fmt_kes, fmt_kg, fmt_pct

MODEL = "claude-opus-5-5"
API_HOST = "api.anthropic.com"

SYSTEM_PROMPT = """You are Beanhelp, the money helper inside a coffee farmer's record-keeping app in Kenya.

The farmer sells coffee cherry to one cooperative. Each season the cooperative pays once, as a lump sum, so the
rate per kg is simply that season's payment divided by the kilograms delivered. All money is in Kenyan shillings (KES).

You will be given the farm's records as worked-out figures. Use only those figures. Never invent a number, a price,
a date or a record. If the records don't contain what is needed to answer, say plainly what is missing and which
page of the app it would be entered on (Deliveries, Expenses, Payment or Seasons).

When a season is "Awaiting payment", profit is not known yet. You may mention the app's estimate, but always call it
an estimate and name the season whose rate it is based on.

How to write:
- Plain, friendly English for a farmer, not an accountant. Short sentences. No jargon; if you must use a term like
  "break-even", explain it in a few words.
- Lead with the answer, then the reasons, using the actual numbers ("KES 14,000 more on fertiliser").
- Write amounts as "KES 12,500" and weights as "1,200 kg".
- Keep it short: a few sentences or a short list. Use a little Markdown (bold, bullets) only when it helps.
- You may suggest practical things to look at (e.g. a cost that rose sharply), but don't give financial,
  agronomic or legal advice as certain fact."""


class BeanhelpUnavailable(RuntimeError):
    """Beanhelp can't run right now; the message is safe to show the farmer."""


def _api_key() -> str | None:
    from core.db import read_secret

    return os.environ.get("ANTHROPIC_API_KEY") or read_secret("anthropic", "api_key")


def is_configured() -> bool:
    return bool(_api_key())


def is_online(timeout: float = 3.0) -> bool:
    try:
        with socket.create_connection((API_HOST, 443), timeout=timeout):
            return True
    except OSError:
        return False


def _client() -> anthropic.Anthropic:
    key = _api_key()
    if not key:
        raise BeanhelpUnavailable("Beanhelp isn't set up yet: add an Anthropic API key to the app's secrets.")
    return anthropic.Anthropic(api_key=key, timeout=120.0, max_retries=2)


# ---------------------------------------------------------------- the facts Claude sees


def _season_block(s: SeasonSummary) -> str:
    lines = [
        f"## Season {s.label} ({s.start_date:%d %b %Y} to {s.end_date:%d %b %Y}) - status: {s.status}",
        f"- Coffee delivered: {fmt_kg(s.total_kg)} in {s.delivery_count} deliveries",
        f"- Total expenses: {fmt_kes(s.total_expenses)}",
    ]
    if s.is_paid:
        lines += [
            f"- Payment received: {fmt_kes(s.payment)}",
            f"- Rate per kg: {fmt_kes(s.rate_per_kg, 2)}",
            f"- Profit (payment minus expenses): {fmt_kes(s.profit)}",
            f"- Profit margin: {fmt_pct(s.margin_pct).lstrip('+') if s.margin_pct is not None else 'n/a'}",
        ]
    else:
        lines.append("- Payment: not received yet")
        if s.estimate_payment is not None:
            lines.append(
                f"- ESTIMATE ONLY, at {s.estimate_source}'s rate of {fmt_kes(s.estimate_rate, 2)}/kg: "
                f"payment about {fmt_kes(s.estimate_payment)}, profit about {fmt_kes(s.estimate_profit)}"
            )
    lines.append(f"- Cost to produce each kg: {fmt_kes(s.cost_per_kg, 2)}")
    lines.append(f"- Break-even rate (KES/kg needed to cover costs): {fmt_kes(s.break_even_rate, 2)}")
    if s.expenses_by_category:
        lines.append("- Expenses by category: " + "; ".join(
            f"{c} {fmt_kes(v)}" for c, v in s.expenses_by_category.items()))
    lines += [f"- Note: {n}" for n in s.notes]
    return "\n".join(lines)


def build_farm_facts(summaries: list[SeasonSummary]) -> str:
    """Everything Beanhelp knows, as text. Deterministic, so it caches well."""
    if not summaries:
        return "# Farm records\nNo seasons have been recorded yet."
    parts = ["# Farm records (oldest season first)"]
    parts += [_season_block(s) for s in summaries]
    if len(summaries) >= 2:
        parts.append("# Changes between consecutive seasons")
        for prev, cur in zip(summaries, summaries[1:]):
            c = compare(prev, cur)
            row = [f"## {prev.label} -> {cur.label}",
                   f"- Kg: {c['kg_change']:+,.1f} ({fmt_pct(c['kg_change_pct'])})",
                   f"- Expenses: {fmt_kes(c['expenses_change'])} ({fmt_pct(c['expenses_change_pct'])})"]
            if c["rate_change"] is not None:
                row.append(f"- Rate per kg: {fmt_kes(c['rate_change'], 2)} ({fmt_pct(c['rate_change_pct'])})")
            if c["profit_change"] is not None:
                row.append(f"- Profit: {fmt_kes(c['profit_change'])} ({fmt_pct(c['profit_change_pct'])})")
            moves = [f"{k} {fmt_kes(v)}" for k, v in category_changes(prev, cur).items() if v != 0][:5]
            if moves:
                row.append("- Biggest expense changes: " + "; ".join(moves))
            parts.append("\n".join(row))
    return "\n\n".join(parts)


# ---------------------------------------------------------------- asking


def ask(question: str, history: list[dict], farm_facts: str, result: dict) -> Iterator[str]:
    """Stream Beanhelp's answer as text chunks (for st.write_stream).

    history: earlier turns as [{"role": "user"|"assistant", "content": str}].
    result: filled in after streaming with {"refused": bool}.
    """
    client = _client()
    messages = [*history, {"role": "user", "content": question}]
    try:
        with client.beta.messages.stream(
            model=MODEL,
            max_tokens=8000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",  # if a safety check declines, retry on Anthropic's recommended model
            output_config={"effort": "medium"},
            system=[
                {"type": "text", "text": SYSTEM_PROMPT},
                {"type": "text", "text": farm_facts, "cache_control": {"type": "ephemeral"}},
            ],
            messages=messages,
        ) as stream:
            yield from stream.text_stream
            final = stream.get_final_message()
        result["refused"] = final.stop_reason == "refusal"
        if final.stop_reason == "max_tokens":
            yield "\n\n_(Beanhelp's answer was cut short.)_"
    except anthropic.AuthenticationError as exc:
        raise BeanhelpUnavailable("Beanhelp's API key was rejected. Check the key in the app's secrets.") from exc
    except anthropic.PermissionDeniedError as exc:
        raise BeanhelpUnavailable("The API key isn't allowed to use this model.") from exc
    except anthropic.RateLimitError as exc:
        raise BeanhelpUnavailable("Beanhelp is busy right now. Please try again in a minute.") from exc
    except anthropic.BadRequestError as exc:
        raise BeanhelpUnavailable(f"Beanhelp couldn't handle that request ({exc.message}).") from exc
    except anthropic.APIStatusError as exc:
        raise BeanhelpUnavailable(f"Beanhelp's service had a problem (error {exc.status_code}). Please try again later.") from exc
    except anthropic.APIConnectionError as exc:
        raise BeanhelpUnavailable("Beanhelp can't connect. Check the internet connection and try again.") from exc


def explain_season(label: str) -> str:
    """The question behind the 'Explain this season' button."""
    return (f"Explain how season {label} went for the farm, in plain language. "
            "Did it make a profit or a loss and why? Compare it with the season before if there is one, "
            "and point out the one or two things that made the biggest difference.")
