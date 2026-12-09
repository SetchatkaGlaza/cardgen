"""Отправка писем. Без SMTP письмо попадает в демо-ящик (таблица outbox), с SMTP — уходит и тоже журналируется."""

from email.message import EmailMessage

from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..models import OutboxEmail


def code_email(code: str, ttl: int) -> tuple[str, str]:
    subject = f"{code} — код для входа в CardGen AI"
    html = f"""<div style="font-family:system-ui,Segoe UI,Arial,sans-serif;max-width:480px;margin:auto;padding:24px;color:#14161a">
<div style="font-weight:800;font-size:20px;margin-bottom:16px">CardGen <span style="color:#6d4aff">AI</span></div>
<p>Ваш код для входа:</p>
<div style="font-size:34px;font-weight:800;letter-spacing:8px;background:#f3f0ff;border-radius:12px;padding:16px;text-align:center">{code}</div>
<p style="color:#6b7280;font-size:13px">Код действует {ttl} минут. Если вы не запрашивали вход, просто проигнорируйте письмо.</p></div>"""
    return subject, html


async def send(s: AsyncSession, to: str, subject: str, html: str) -> OutboxEmail:
    st = get_settings()
    rec = OutboxEmail(to=to, subject=subject, html=html, status="demo")
    if st.smtp_host:
        import aiosmtplib

        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = st.mail_from, to, subject
        msg.set_content("Откройте письмо в программе с поддержкой HTML.")
        msg.add_alternative(html, subtype="html")
        try:
            await aiosmtplib.send(msg, hostname=st.smtp_host, port=st.smtp_port, username=st.smtp_user or None,
                                  password=st.smtp_password or None, use_tls=st.smtp_tls and st.smtp_port == 465,
                                  start_tls=st.smtp_tls and st.smtp_port == 587, timeout=15)
            rec.status = "sent"
        except Exception:
            rec.status = "error"
    s.add(rec)
    return rec
