"""24 small functions, so that a request can call many different ones."""


def step_01(n):
    return n + 1


def step_02(n):
    return n + 2


def step_03(n):
    return n + 3


def step_04(n):
    return n + 4


def step_05(n):
    return n + 5


def step_06(n):
    return n + 6


def step_07(n):
    return n + 7


def step_08(n):
    return n + 8


def step_09(n):
    return n + 9


def step_10(n):
    return n + 10


def step_11(n):
    return n + 11


def step_12(n):
    return n + 12


def step_13(n):
    return n + 13


def step_14(n):
    return n + 14


def step_15(n):
    return n + 15


def step_16(n):
    return n + 16


def step_17(n):
    return n + 17


def step_18(n):
    return n + 18


def step_19(n):
    return n + 19


def step_20(n):
    return n + 20


def step_21(n):
    return n + 21


def step_22(n):
    return n + 22


def step_23(n):
    return n + 23


def step_24(n):
    return n + 24


STEPS = [value for name, value in sorted(globals().items()) if name.startswith("step_")]
