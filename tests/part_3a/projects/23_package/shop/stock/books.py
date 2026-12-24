from truth import ran


def leaf(caller):
    return ran("leaf", caller, file="shop/stock/books.py")


def find(caller):
    return leaf(ran("find", caller, file="shop/stock/books.py"))
