
import json

from app.memory.store import MemoryStore


class MemoryManager:
    def __init__(self, ai):
        self.ai = ai
        self.store = MemoryStore()

        self.system_prompt = """
You are the memory-management system for Jarvis.

Your job is to decide which information about the user is worth
remembering for future conversations.

SAVE information such as:
- Stable interests and hobbies.
- Personal preferences and favourites.
- Important personal facts.
- Long-term goals and ambitions.
- Education, career and ongoing projects.
- Important relationships or recurring context.
- Explicit requests to remember something.
- The user's preferred name.

DO NOT SAVE:
- General questions or requests.
- Temporary information that will quickly become irrelevant.
- Random facts that are not about the user.
- One-time calculations or trivia.
- Passwords, API keys, financial credentials or secrets.
- Sensitive personal information.

RULES:
- Save only information supported by the user's message.
- Never invent or assume personal information.
- Avoid saving information that already exists in the memories.
- Convert information into short, clear statements.
- If the user gives their preferred name, save it in this format:
  "The user prefers to be called NAME."
- If nothing is worth saving, return an empty array.

OUTPUT:
Return ONLY valid JSON in this exact structure:

{
    "memories": [
        "A useful memory"
    ]
}

Do not include explanations or Markdown.
"""

    def process_message(self, user_message):
        existing_memories = self.store.get_memories()

        memory_context = "\n".join(
            content for memory_id, content in existing_memories
        )

        messages = [
            {
                "role": "system",
                "content": self.system_prompt
            },
            {
                "role": "user",
                "content": (
                    f"Existing memories:\n{memory_context}\n\n"
                    f"New user message:\n{user_message}"
                )
            }
        ]

        result = self.ai.generate_response(messages)

        try:
            # Remove accidental Markdown code fences.
            cleaned = result.strip()

            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]

            data = json.loads(cleaned)

            memories = data.get("memories", [])

            if not isinstance(memories, list):
                return []

            saved_memories = []

            for memory in memories:
                if not isinstance(memory, str):
                    continue

                memory = memory.strip()

                if not memory or len(memory) > 500:
                    continue

                if self.store.add_memory(memory):
                    saved_memories.append(memory)

            return saved_memories

        except (json.JSONDecodeError, AttributeError, TypeError):
            print("[MEMORY] Could not interpret AI memory response.")
            return []
