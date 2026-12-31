"""Sends an email, or prints the alert if email isn't set up."""
import os
import smtplib
from email.message import EmailMessage


def send_alert(to, subject):
    host = os.getenv("SMTP_HOST")
    if not host:
        print(f"ALERT for {to}: {subject}")
        return

    message = EmailMessage()
    message["From"] = os.getenv("SMTP_USER")
    message["To"] = to
    message["Subject"] = subject
    message.set_content(subject)

    try:
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=10) as server:
            server.starttls()  # encrypt the connection
            server.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD"))
            server.send_message(message)
            print(f"Email successfully sent to {to}")
    except (OSError, smtplib.SMTPException) as error:
        print("Could not send email:", error)
