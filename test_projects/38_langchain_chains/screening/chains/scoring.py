from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda

from screening import models
from screening.schemas import Score

_prompt = ChatPromptTemplate.from_template("Job: {job}\nResume: {resume}\nScore the match.")


def clamp(score: Score) -> Score:
    return score.model_copy(update={"value": max(0, min(100, score.value))})


score_chain = _prompt | models.fast.with_structured_output(Score) | RunnableLambda(clamp)


def score_one(resume: str, job: str) -> Score:
    return score_chain.invoke({"resume": resume, "job": job})


def score_many(resumes: list[str], job: str) -> list[Score]:
    return score_chain.batch([{"resume": r, "job": job} for r in resumes])
