from twilio.rest import Client


def send(phone: str, text: str) -> str:
    client = Client("test-sid", "test-token")
    message = client.messages.create(to=phone, from_="+33100000000", body=text)
    return message.sid
