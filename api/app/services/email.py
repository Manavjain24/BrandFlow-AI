"""Outbound email port (architecture.md ADR-8: notification abstraction).

MVP ships the console provider — the reset link is logged server-side so the
flow is fully demonstrable without an email vendor. A real SMTP/API adapter
implements the same protocol at deployment time (M12) without touching
callers. Tests inject a capturing fake.
"""

import logging
from typing import Protocol

logger = logging.getLogger("brandflow.email")


class EmailPort(Protocol):
    def send_password_reset(self, to_email: str, reset_link: str) -> None: ...


class ConsoleEmailProvider:
    def send_password_reset(self, to_email: str, reset_link: str) -> None:
        logger.info("[email:password-reset] to=%s link=%s", to_email, reset_link)


email_provider: EmailPort = ConsoleEmailProvider()


def get_email_provider() -> EmailPort:
    return email_provider
