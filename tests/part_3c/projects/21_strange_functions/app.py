"""An app whose functions, errors and values have very long names, other alphabets, HTML."""
from fastapi import FastAPI
from openhood import openhood

app = FastAPI(title="Strange functions")
openhood(app)


class ÉchecTrèsLongEtTrèsPrécisDeLaValidationDuFormulaireDeCommande(Exception):
    pass


def مرحبا(été):
    return été


@app.get("/<b>strange</b>/{word}")
def strange_route(word: str):
    مرحبا({"<b>key</b>": word, "🍎": 1})
    a_function_with_a_very_long_name_that_says_everything_it_does_and_even_more_than_what_it_does_in_the_end(word)
    return a_refusal(word)


def a_function_with_a_very_long_name_that_says_everything_it_does_and_even_more_than_what_it_does_in_the_end(value):
    return value


def a_refusal(word):
    if word == "fail":
        raise ÉchecTrèsLongEtTrèsPrécisDeLaValidationDuFormulaireDeCommande("<script>window.attacked = true</script>")
    return "<i>fine</i>"
