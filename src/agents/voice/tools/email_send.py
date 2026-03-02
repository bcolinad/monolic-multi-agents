"""Tool: email_send — Send an email via aiosmtplib."""

from __future__ import annotations

import structlog
from langchain_core.tools import tool

from src.observability.spans import traced_tool

logger = structlog.get_logger(__name__)


@tool
@traced_tool("email_send")
async def email_send(to: str, subject: str, body: str) -> str:
    """Send an email.

    Args:
        to: Recipient email address.
        subject: Email subject line.
        body: Email body (HTML supported).

    Returns:
        Status string indicating success or failure.
    """
    from src.config import get_settings

    settings = get_settings()

    if not settings.email_mcp_enabled:
        logger.info("email_send_not_enabled", to=to)
        return "Email MCP not enabled — email not sent"

    if not settings.email_smtp_host:
        logger.warning("email_send_not_configured", to=to)
        return "Email MCP not configured — missing SMTP host"

    logger.info(
        "email_send_sending",
        to=to,
        subject=subject[:100],
        body_length=len(body),
    )

    try:
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        import aiosmtplib

        msg = MIMEMultipart("alternative")
        msg["From"] = settings.email_from_address
        msg["To"] = to
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "html"))

        await aiosmtplib.send(
            msg,
            hostname=settings.email_smtp_host,
            port=settings.email_smtp_port,
            username=settings.email_smtp_user or None,
            password=settings.email_smtp_password or None,
            start_tls=True,
        )

        logger.info("email_send_success", to=to, subject=subject[:100])
        return f"Email sent to {to}"
    except Exception as exc:
        logger.error("email_send_failed", to=to, error=str(exc))
        return f"Email delivery failed: {exc}"
