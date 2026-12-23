from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings

ENTRIES = ["How do I ask for a day off?", "Who approves expenses?", "How do I reset my badge?"]


class FaqIndex:
    def __init__(self) -> None:
        self.store = InMemoryVectorStore(OpenAIEmbeddings(api_key="test-key"))
        self.loaded = False

    def load(self) -> None:
        if not self.loaded:
            self.store.add_texts(ENTRIES)
            self.loaded = True

    def closest(self, question: str) -> list[str]:
        self.load()
        return [doc.page_content for doc in self.store.similarity_search(question, k=2)]


faq = FaqIndex()
