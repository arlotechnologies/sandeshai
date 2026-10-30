"""SMTP Service — Mailbox connection testing & email delivery engine."""

import os
import smtplib
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, Optional, Tuple
from app.config import get_settings
from app.utils.security import decrypt_secret

logger = logging.getLogger(__name__)


class SMTPService:
    """Handles authenticated SMTP connection testing and message dispatch."""

    @classmethod
    def test_connection(
        cls,
        smtp_host: str,
        smtp_port: int,
        username: str,
        encrypted_password: str,
        encryption: str = "TLS",
    ) -> Tuple[bool, str]:
        """
        Perform an authenticated SMTP connection test.
        Returns: (success: bool, user_friendly_message: str)
        """
        settings = get_settings()
        email_mode = os.getenv("EMAIL_MODE", "development").lower()

        # In development mode, verify connection against Mailpit
        if email_mode == "development":
            try:
                server = smtplib.SMTP(settings.smtp_test_host, settings.smtp_test_port, timeout=10)
                server.ping()
                server.quit()
                return True, "Development Mailpit connection test succeeded."
            except Exception as e:
                return False, f"Mailpit test server connection failed: {str(e)}"

        # Production SMTP connection test
        try:
            password = decrypt_secret(encrypted_password)
        except Exception as e:
            return False, f"Failed to decrypt mailbox credentials: {str(e)}"

        try:
            if encryption.upper() == "SSL" or smtp_port == 465:
                server = smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=12)
            else:
                server = smtplib.SMTP(smtp_host, smtp_port, timeout=12)
                if encryption.upper() == "TLS":
                    server.starttls()

            server.login(username, password)
            server.quit()
            return True, "SMTP authentication and connection test succeeded."

        except smtplib.SMTPAuthenticationError:
            return False, "Authentication failed. Please verify your username and app password."
        except smtplib.SMTPConnectError:
            return False, "Connection timed out. Check the SMTP host address and port number."
        except (smtplib.SMTPException, OSError) as err:
            err_str = str(err)
            if "SSL" in err_str or "TLS" in err_str:
                return False, "TLS/SSL negotiation failed. Check your encryption settings."
            return False, f"SMTP connection error: {err_str}"
        except Exception as e:
            return False, f"Unexpected connection error: {str(e)}"

    @classmethod
    def send_email(
        cls,
        from_email: str,
        from_name: str,
        to_email: str,
        subject: str,
        body_text: str,
        body_html: Optional[str] = None,
        smtp_host: Optional[str] = None,
        smtp_port: Optional[int] = None,
        username: Optional[str] = None,
        encrypted_password: Optional[str] = None,
        encryption: str = "TLS",
        unsubscribe_link: Optional[str] = None,
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Send outgoing email via Mailpit (dev mode) or production SMTP.
        Returns: (success: bool, message_id: str, error_message: str)
        """
        settings = get_settings()
        email_mode = os.getenv("EMAIL_MODE", "development").lower()

        # Build MIME message
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = f"{from_name} <{from_email}>"
        msg["To"] = to_email

        if unsubscribe_link:
            msg["List-Unsubscribe"] = f"<{unsubscribe_link}>"
            body_text += f"\n\n---\nTo unsubscribe: {unsubscribe_link}"

        msg.attach(MIMEText(body_text, "plain", "utf-8"))
        if body_html:
            msg.attach(MIMEText(body_html, "html", "utf-8"))

        # Development Mode Safety: Force all email through Mailpit
        if email_mode == "development":
            try:
                server = smtplib.SMTP(settings.smtp_test_host, settings.smtp_test_port, timeout=10)
                server.sendmail(from_email, [to_email], msg.as_string())
                server.quit()
                message_id = msg.get("Message-ID") or f"mailpit-{os.urandom(6).hex()}"
                logger.info(f"[Dev Mode] Sent email to Mailpit for {to_email}")
                return True, message_id, None
            except Exception as e:
                logger.error(f"[Dev Mode] Mailpit send error: {e}")
                return False, None, f"Mailpit delivery error: {str(e)}"

        # Production Mode Sending
        if not (smtp_host and smtp_port and username and encrypted_password):
            return False, None, "Missing production SMTP credentials"

        try:
            password = decrypt_secret(encrypted_password)
        except Exception as e:
            return False, None, f"Credential decryption failed: {str(e)}"

        try:
            if encryption.upper() == "SSL" or smtp_port == 465:
                server = smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=15)
            else:
                server = smtplib.SMTP(smtp_host, smtp_port, timeout=15)
                if encryption.upper() == "TLS":
                    server.starttls()

            server.login(username, password)
            server.sendmail(from_email, [to_email], msg.as_string())
            server.quit()

            message_id = msg.get("Message-ID") or f"smtp-{os.urandom(8).hex()}"
            return True, message_id, None

        except Exception as e:
            logger.error(f"Production SMTP send error for {to_email}: {e}")
            return False, None, str(e)
