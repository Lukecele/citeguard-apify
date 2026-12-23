"""Apify Store Actor entrypoint for CiteGuard Citation & Retraction Verifier."""

from __future__ import annotations

import asyncio
from typing import Any

from .core import run_verification


async def main() -> None:
    from apify import Actor

    async with Actor:
        actor_input: dict[str, Any] = await Actor.get_input() or {}
        if not (actor_input.get("identifiers") or actor_input.get("text") or actor_input.get("urls")):
            Actor.log.warning("Provide at least one of: identifiers, text, or urls.")
            return

        rows = await asyncio.to_thread(run_verification, actor_input)
        for row in rows:
            await Actor.push_data(row)
        Actor.log.info(f"CiteGuard finished: pushed {len(rows)} citation verification record(s).")


if __name__ == "__main__":
    asyncio.run(main())
