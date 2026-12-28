from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, Field


class TextPart(BaseModel):
    type: Literal["text"] = "text"
    text: str


class ImagePart(BaseModel):
    type: Literal["image"] = "image"
    url: str


Part = Annotated[Union[TextPart, ImagePart], Field(discriminator="type")]


class Message(BaseModel):
    role: Literal["user", "assistant", "tool"]
    parts: list[Part]


class ChatRequest(BaseModel):
    messages: list[Message]
    model: str = "small"
    options: dict[str, Any] = {}


class Thread(BaseModel):
    id: str
    title: str | None = None
    parent: "Thread | None" = None


class ToolResult(BaseModel):
    name: str
    output: Any = None
