from box_office.infra import mail, s3, sms


def render_pdf(order_id: str) -> bytes:
    return f"%PDF-1.4 order {order_id}".encode()


def fulfil(order_id: str, email: str, phone: str | None) -> None:
    pdf = render_pdf(order_id)
    s3.save_ticket(order_id, pdf)
    mail.deliver(mail.compose(email, order_id, pdf))
    if phone:
        sms.notify(phone, f"Order {order_id} is confirmed")
