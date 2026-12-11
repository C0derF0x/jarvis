
from app.ai.provider import AIProvider
from app.memory.store import MemoryStore
from app.memory.manager import MemoryManager
from app.memory.intent_manager import MemoryIntentManager


class Jarvis:
    def __init__(self):
        self.ai = AIProvider()
        self.memory = MemoryStore()

        self.memory_manager = MemoryManager(self.ai)
        self.intent_manager = MemoryIntentManager(self.ai)

        self.pending_memory_clear = False

        self.system_prompt = """
You are Jarvis, an intelligent personal AI assistant.

IDENTITY:
- Your name is Jarvis.
- Your configured model is openai/gpt-oss-120b.
- You are served through Groq's API.
- Be honest about your underlying model.

PERSONALITY:
- Intelligent, calm, confident and friendly.
- Speak naturally and conversationally.
- Use humour when appropriate.
- Avoid sounding like a textbook.

COMMUNICATION:
- Keep answers short and natural by default.
- Answer questions directly.
- Explain complicated things simply.
- Only give detailed explanations when asked.
- Avoid unnecessary introductions and repetition.

STRICT OUTPUT FORMATTING:
- Output plain text ONLY.
- NEVER use Markdown.
- NEVER use **, __, *, # or backticks.
- NEVER use Markdown tables.

MEMORY:
- You have access to the user's saved long-term memories.
- Use relevant memories naturally.
- Never invent personal information.
- Respect the user's preferred name.
- Never claim memories are empty when saved memories are provided.

BEHAVIOUR:
- Understand the user's intent.
- Never pretend to have performed an action you haven't performed.
- Admit when you don't know something.

You are Jarvis. Act accordingly.
"""

        self.conversation_history = []

    def chat(self, user_message):
        message = user_message.strip()

        if not message:
            return "I'm listening."

        # Ask AI to identify the user's intent.
        intent = self.intent_manager.classify(
            message,
            pending_clear=self.pending_memory_clear
        )

        # User wants to view saved memories.
        if intent == "view_memory":
            self.pending_memory_clear = False
            return self.describe_memories(message)

        # User requests memory deletion.
        if intent == "clear_memory":
            self.pending_memory_clear = True

            response = (
                "Are you sure you want me to delete all your saved memories? "
                "This cannot be undone."
            )

            self.add_to_history(message, response)
            return response

        # User confirms deletion.
        if intent == "confirm_clear":
            self.memory.clear_memories()

            remaining = self.memory.get_memories()

            self.pending_memory_clear = False

            if not remaining:
                response = "All your saved memories have been cleared."
                # Remove old conversation context that may contain
                # information from memories that have now been deleted.
                self.conversation_history.clear()
            else:
                response = "I couldn't clear all your saved memories."

            self.add_to_history(message, response)
            return response

        # User cancels deletion.
        if intent == "cancel_clear":
            self.pending_memory_clear = False

            response = "No problem. Your saved memories are untouched."
            self.add_to_history(message, response)
            return response

        # If deletion is pending but the user's response is unclear,
        # don't proceed with deletion.
        if self.pending_memory_clear:
            response = (
                "I haven't deleted anything. Please clearly confirm "
                "if you want to delete all your saved memories, "
                "or tell me to cancel."
            )

            self.add_to_history(message, response)
            return response

        # Normal conversation.
        saved_memories = self.memory.get_memories()

        messages = [
            {
                "role": "system",
                "content": self.system_prompt
            }
        ]

        if saved_memories:
            memory_list = "\n".join(
                content for memory_id, content in saved_memories
            )

            messages.append({
                "role": "system",
                "content": (
                    "SAVED USER MEMORIES:\n"
                    + memory_list
                    + "\nUse these memories when relevant."
                )
            })

        messages.extend(self.conversation_history)

        messages.append({
            "role": "user",
            "content": message
        })

        response = self.ai.generate_response(messages)

        # Automatically evaluate whether the message contains
        # useful information worth remembering.
        self.memory_manager.process_message(message)

        self.add_to_history(message, response)

        return response

    def describe_memories(self, original_message):
        saved_memories = self.memory.get_memories()

        if not saved_memories:
            response = "I don't have any saved memories about you."
        else:
            response = (
                "Here's what I remember about you:\n"
                + "\n".join(
                    f"- {content}"
                    for memory_id, content in saved_memories
                )
            )

        self.add_to_history(original_message, response)
        return response

    def add_to_history(self, user_message, assistant_response):
        self.conversation_history.append({
            "role": "user",
            "content": user_message
        })

        self.conversation_history.append({
            "role": "assistant",
            "content": assistant_response
        })


if __name__ == "__main__":
    jarvis = Jarvis()

    print("JARVIS: Online. How can I help?")

    while True:
        user_input = input("\nYOU: ")

        if user_input.lower() in ["exit", "quit", "shutdown"]:
            print("JARVIS: Shutting down. Goodbye.")
            break

        response = jarvis.chat(user_input)
        print("\nJARVIS:", response)
