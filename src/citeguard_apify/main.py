"""Apify Store Actor entrypoint for CiteGuard Citation & Retraction Verifier."""

from __future__ import annotations

import asyncio
from typing import Any

from .core import run_verification_with_errors


async def main() -> None:
    from apify import Actor

    async with Actor:
        actor_input: dict[str, Any] = await Actor.get_input() or {}
        if not (actor_input.get("identifiers") or actor_input.get("text") or actor_input.get("urls")):
            await Actor.fail(status_message="Provide at least one of: identifiers, text, or urls.")
            return

        rows, errors = await asyncio.to_thread(run_verification_with_errors, actor_input)
        for row in rows:
            await Actor.push_data(row)
        if errors:
            await Actor.set_value("ERRORS", errors)
            for err in errors:
                Actor.log.warning(f"Skipped unreachable URL {err['url']} (not charged): {err['error']}")
        Actor.log.info(f"CiteGuard finished: pushed {len(rows)} citation verification record(s).")


if __name__ == "__main__":
    asyncio.run(main())
