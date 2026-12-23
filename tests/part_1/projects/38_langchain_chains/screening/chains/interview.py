from langchain_core.language_models import FakeListChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnablePassthrough

from screening.models import fast

KNOWN_SKILLS = ("python", "sql", "kubernetes", "react")


def find_skills(inputs: dict) -> str:
    text = inputs["resume"].lower()
    return ", ".join(skill for skill in KNOWN_SKILLS if skill in text)


question_prompt = ChatPromptTemplate.from_template("Ask five questions about: {skills}\nFor the job: {job}")

questions = RunnablePassthrough.assign(skills=find_skills) | question_prompt | fast | StrOutputParser()

sample_questions = question_prompt | FakeListChatModel(responses=["Tell me about your last project."]) | StrOutputParser()


async def stream_questions(resume: str, job: str):
    async for piece in questions.astream({"resume": resume, "job": job}):
        yield piece


async def sample(job: str) -> str:
    return await sample_questions.ainvoke({"skills": "python", "job": job})
