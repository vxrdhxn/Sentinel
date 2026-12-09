"""A notifier plugin: one log line per finished scan.

Sentinel calls ``scan_finished(record)`` after every scan completes or fails. Exceptions
are caught by Sentinel and never change the scan's outcome.
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger("sentinel_plugin_example")


class LogSummaryNotifier:
    def __init__(self) -> None:
        self.seen: list[str] = []

    def scan_finished(self, record: Any) -> None:
        execution = record.execution
        message = (
            f"scan {record.job.id} of {record.job.target_id}: {execution.status} "
            f"with {execution.finding_count} finding(s)"
        )
        self.seen.append(message)
        logger.info(message)
