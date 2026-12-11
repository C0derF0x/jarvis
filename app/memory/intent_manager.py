
import json


class MemoryIntentManager:
    def __init__(self, ai):
        self.ai = ai

        self.system_prompt = """
You are the intent classifier for Jarvis.

Your task is to understand what the user wants to do.

Choose exactly one intent:

- clear_memory: The user wants to delete all saved memories.
- view_memory: The user wants to see or know their saved memories.
- confirm_clear: The user explicitly confirms a pending memory deletion.
- cancel_clear: The user rejects or cancels a pending memory deletion.
- normal_chat: Anything unrelated to memory management.

IMPORTANT RULES:

1. Understand meaning, not exact wording.
2. "What do you remember about me?" means view_memory.
3. "Forget everything about me" means clear_memory.
4. A hypothetical statement about deleting memories is normal_chat.
5. Never interpret a question about deleting memories as confirmation.
6. If a deletion confirmation is pending, interpret the user's
   response in that context.
7. Only use confirm_clear when the user clearly agrees to deletion.
8. If the user is unclear, use normal_chat.
9. Never infer confirmation from unrelated messages.

Return ONLY valid JSON:

{
    "intent": "normal_chat"
}
"""

    def classify(self, user_message, pending_clear=False):
        context = (
            "A memory deletion confirmation is currently pending."
            if pending_clear
            else "No memory deletion confirmation is pending."
        )

        messages = [
            {
                "role": "system",
                "content": self.system_prompt
            },
            {
                "role": "user",
                "content": (
                    f"Context: {context}\n\n"
                    f"User message: {user_message}"
                )
            }
        ]

        result = self.ai.generate_response(messages)

        try:
            cleaned = result.strip()

            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]

            data = json.loads(cleaned)

            valid_intents = {
                "clear_memory",
                "view_memory",
                "confirm_clear",
                "cancel_clear",
                "normal_chat"
            }

            intent = data.get("intent", "normal_chat")

            if intent not in valid_intents:
                intent = "normal_chat"

            # Confirmation and cancellation are only meaningful
            # when a deletion request is actually pending.
            if not pending_clear and intent in {
                "confirm_clear",
                "cancel_clear"
            }:
                intent = "normal_chat"

            return intent

        except (json.JSONDecodeError, AttributeError, TypeError):
            print("[INTENT] Could not interpret AI response.")
            return "normal_chat"
