from langchain_text_splitters import RecursiveCharacterTextSplitter

splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=80)


def split(text: str) -> list[str]:
    return splitter.split_text(text)
