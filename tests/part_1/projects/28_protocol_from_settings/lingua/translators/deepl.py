import httpx


class DeeplTranslator:
    endpoint = "https://api-free.deepl.com/v2/translate"

    def __init__(self, key: str):
        self._headers = {"Authorization": f"DeepL-Auth-Key {key}"}

    async def translate(self, text: str, target: str) -> str:
        async with httpx.AsyncClient(headers=self._headers) as http:
            answer = await http.post(self.endpoint, json={"text": [text], "target_lang": target.upper()})
        return answer.json()["translations"][0]["text"]
