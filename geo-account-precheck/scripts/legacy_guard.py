"""Shared CLI boundary for historical report generators."""

from __future__ import annotations

import argparse
import json
from typing import Any


NOTICE = "LEGACY / 非 Standard"
GUIDANCE = f"{NOTICE}，仅限内部回归。客户初诊请运行 scripts/run_initial_diagnostic.py。"


class LegacyParser(argparse.ArgumentParser):
    def __init__(self, description: str) -> None:
        super().__init__(description=GUIDANCE + " " + description, allow_abbrev=False)
        self.add_argument(
            "--legacy-ack",
            action="store_true",
            required=True,
            help="确认仅用于旧版回归，不作为客户交付。",
        )

    def error(self, message: str) -> None:
        super().error(f"{message}\n{GUIDANCE}")


def legacy_output(content: str | dict[str, Any]) -> str:
    """Mark reports at export time without mutating the pipeline's data."""
    if isinstance(content, str):
        return f"> **{NOTICE}**\n\n{content}"
    marked = {"legacy_notice": NOTICE}
    marked.update((key, value) for key, value in content.items() if key != "legacy_notice")
    return json.dumps(marked, ensure_ascii=False, indent=2) + "\n"
