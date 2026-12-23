from fastapi import Header


def campus_card(x_card: str = Header()):
    return x_card


def staff_only(x_staff_code: int | None = Header(None)):
    return x_staff_code


def language(lang: str = "en"):
    return lang
