from twilio.rest import Client

twilio = Client("AC-test", "test-token")


def notify(phone: str, text: str) -> None:
    twilio.messages.create(to=phone, from_="+10000000000", body=text)
