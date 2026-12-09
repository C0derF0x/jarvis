
from groq import Groq
from app.core.config import GROQ_API_KEY, GROQ_MODEL


class AIProvider:
    def __init__(self):
        self.client = Groq(api_key=GROQ_API_KEY)
        self.model = GROQ_MODEL

    def generate_response(self, messages):
        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=1,
                max_completion_tokens=2048,
                top_p=1,
                reasoning_effort="medium",
                stream=False
            )

            return completion.choices[0].message.content

        except Exception as e:
            print(f"[AI ERROR] {e}")
            return "I'm having trouble connecting to my AI engine."
