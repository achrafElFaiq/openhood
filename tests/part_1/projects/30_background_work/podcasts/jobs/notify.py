import smtplib
from email.message import EmailMessage


def compose(to: str, episode_id: str) -> EmailMessage:
    message = EmailMessage()
    message["To"] = to
    message["From"] = "studio@podcasts.test"
    message["Subject"] = f"Episode {episode_id} is online"
    return message


def email_author(to: str, episode_id: str) -> None:
    with smtplib.SMTP("mail.podcasts.test") as server:
        server.send_message(compose(to, episode_id))
