"""Sends email: a code to check an address, a code for a new password, and warnings to the owner."""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from urllib.parse import unquote, urlsplit

log = logging.getLogger("app.mail")

TEXTS = {
    "confirm": (
        "Your code for Develop of the Planet",
        "Welcome to Develop of the Planet.\n\nEnter this code in the game to confirm your email address:\n\n"
        "    {code}\n\nIt works for one hour. If you did not register, ignore this message.\n",
    ),
    "recover": (
        "A new password for Develop of the Planet",
        "Enter this code in the game to choose a new password:\n\n    {code}\n\nIt works for one hour. "
        "If you did not ask for it, ignore this message. Your password stays as it is.\n",
    ),
}


def send(url: str, sender: str, to: str, purpose: str, code: str) -> bool:
    subject, text = TEXTS[purpose]
    return deliver(url, sender, to, subject, text.format(code=code))


def deliver(url: str, sender: str, to: str, subject: str, text: str) -> bool:
    """`url` is smtps://user:password@host:465, or smtp:// for a server that switches to encryption."""
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = sender, to, subject
    message.set_content(text)
    where, safe = urlsplit(url), ssl.create_default_context()
    try:
        if where.scheme == "smtps":
            server = smtplib.SMTP_SSL(where.hostname, where.port or 465, timeout=15, context=safe)
        else:
            server = smtplib.SMTP(where.hostname, where.port or 587, timeout=15)
        with server:
            if where.scheme != "smtps":
                server.starttls(context=safe)  # refuses to go on without encryption
            if where.username:
                server.login(unquote(where.username), unquote(where.password or ""))
            server.send_message(message)
        return True
    except (OSError, smtplib.SMTPException) as exc:
        # Neither the address nor the code belongs in a log. The player can ask for another code.
        log.error("an email could not be sent: %s", type(exc).__name__)
        return False
