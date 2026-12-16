from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from screening.models import careful_model, fast

prompt = ChatPromptTemplate.from_messages(
    [("system", "Summarize the resume in three lines."), ("human", "{resume}")]
)

chain = prompt | fast | StrOutputParser()


async def summarize(resume: str) -> str:
    return await chain.ainvoke({"resume": resume})


def second_opinion(resume: str) -> str:
    message = careful_model().invoke(f"What is missing in this resume?\n{resume}")
    return message.content


def render_prompt(resume: str) -> str:
    return prompt.invoke({"resume": resume}).to_string()
