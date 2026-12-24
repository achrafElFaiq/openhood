"""Imported during a request: the body of a module is not noted, the functions it calls are."""
import builtins

from shop.stock.books import leaf

VALUE = leaf(builtins.CALLER_OF_THE_IMPORT)
