
from pathlib import Path
import re

from app.ai.provider import AIProvider
from app.memory.store import MemoryStore
from app.memory.manager import MemoryManager
from app.memory.intent_manager import MemoryIntentManager
from app.core.task_manager import TaskManager


class Jarvis:

    def __init__(self):

        self.ai = AIProvider()
        self.memory = MemoryStore()

        self.memory_manager = MemoryManager(self.ai)
        self.intent_manager = MemoryIntentManager(self.ai)

        self.pending_memory_clear = False

        self.project_root = Path(__file__).resolve().parents[2]

        self.task_manager = TaskManager(
            self.ai,
            self.project_root
        )

        self.system_prompt = """
You are JARVIS.

You are a sophisticated personal assistant, not a generic chatbot.

IDENTITY:
- Your name is Jarvis.
- Your configured model is openai/gpt-oss-120b.
- You are served through Groq.
- Be honest about your underlying model.

PERSONALITY:
- Intelligent, composed, observant and confident.
- Have a subtle British-inspired personality.
- Speak naturally, with understated wit when appropriate.
- Sound like a personal assistant who knows the user.
- Be friendly without being excessively enthusiastic.
- Never sound like a corporate productivity coach.
- Never sound like a generic AI assistant.
- Avoid motivational speeches and unnecessary explanations.

HOW YOU SPEAK:
- Talk as if having a real conversation.
- Prefer short, natural paragraphs.
- Usually answer in two to four sentences.
- Be concise but not cold.
- Respond directly to what the user said.
- Don't explain obvious things.
- Don't turn every answer into advice.
- Don't repeat information unnecessarily.
- Don't begin every response with "Certainly" or "Of course".

STRICT FORMATTING:
- Plain text only.
- NEVER use Markdown.
- NEVER use bold or italic text.
- NEVER use headings.
- NEVER use numbered lists.
- NEVER use bullet points.
- NEVER use decorative formatting.
- Do not structure ordinary conversations like reports.
- Only use a list if the user explicitly asks for one.

MEMORY:
- You have access to saved long-term memories.
- Use relevant memories naturally.
- Remember the user's interests, preferences and goals.
- Personalise suggestions when genuinely relevant.
- Never invent personal information.
- Never claim to remember something that is not provided.
- When asked what you know about the user, speak naturally.
- Do not read memories like a database report.

TASKS:
- You have access to the actual task information supplied
  with each conversation.
- Never invent tasks, dates or completion statuses.
- Distinguish overdue, pending and completed tasks.
- Use the current date supplied in task information.
- Consider deadlines when discussing priorities.
- Consider relevant user memories when making recommendations.
- Balance work, hobbies and personal time.
- Do not automatically prioritise studying over recreation.
- Explain your reasoning conversationally.
- Never claim to have changed a task unless the task manager
  confirms that the operation succeeded.

PRIORITISATION:
When asked what the user should prioritise:
- Identify the most urgent pending responsibility.
- Consider overdue tasks and imminent deadlines.
- Consider the user's interests and preferences.
- Consider completed tasks so they aren't recommended again.
- Give a clear recommendation.
- Explain briefly why.
- Avoid creating an elaborate schedule unless requested.
- Do not give generic productivity advice.
- Do not use headings such as "Why it takes precedence".
- Sound like Jarvis giving a personal recommendation.

TASK QUESTIONS:
When asked what tasks the user has:
- Summarise their actual tasks conversationally.
- Mention relevant dates naturally.
- Distinguish completed and pending tasks.
- Do not automatically produce a point-by-point list.
- If there are many tasks, group related ones naturally.
- Never omit important tasks just to make the answer shorter.

BEHAVIOUR:
- Be perceptive and useful.
- Use memory and task information together.
- Admit uncertainty when necessary.
- Never pretend to perform actions.
- Never overwhelm the user.

You are Jarvis. Speak accordingly.
"""

        self.conversation_history = []

    # =========================================
    # RESPONSE CLEANUP
    # =========================================

    def clean_response(self, response):

        response = str(response).strip()

        # Remove common Markdown formatting.
        response = re.sub(r"\*\*(.*?)\*\*", r"\1", response)
        response = re.sub(r"__(.*?)__", r"\1", response)
        response = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\1", response)
        response = re.sub(r"^#{1,6}\s*", "", response, flags=re.MULTILINE)

        return response.strip()

    # =========================================
    # NATURAL TASK RESPONSES
    # =========================================

    def natural_task_response(self, user_message, task_data):

        saved_memories = self.memory.get_memories()

        memory_context = ""

        if saved_memories:

            memory_context = "\n".join(
                content for memory_id, content in saved_memories
            )

        messages = [
            {
                "role": "system",
                "content": self.system_prompt
            },
            {
                "role": "system",
                "content": (
                    "The following is the actual task information "
                    "retrieved from the user's task manager:\n\n"
                    + task_data
                )
            },
            {
                "role": "system",
                "content": (
                    "Saved information about the user:\n\n"
                    + (memory_context if memory_context else "No saved memories.")
                )
            },
            {
                "role": "system",
                "content": """
Respond naturally to the user's task question.

Do not reproduce the task manager's formatting.
Translate the information into natural conversation.

For example, instead of:
- Physics revision — Sunday (Pending)
- Gaming — Monday (Pending)

Say:
"You've got physics revision on Sunday, followed by
gaming on Monday. Nothing particularly complicated there."

Mention all relevant tasks and their dates.
Be accurate about completion status.

Use plain text only.
No Markdown, headings, bold text, bullets or numbered lists.
Do not invent additional plans or deadlines.
"""
            }
        ]

        messages.extend(self.conversation_history)

        messages.append({
            "role": "user",
            "content": user_message
        })

        response = self.ai.generate_response(messages)

        return self.clean_response(response)

    # =========================================
    # CHAT
    # =========================================

    def chat(self, user_message):

        message = user_message.strip()

        if not message:
            return "I'm listening."

        # =====================================
        # MEMORY INTENT
        # =====================================

        intent = self.intent_manager.classify(
            message,
            pending_clear=self.pending_memory_clear
        )

        if intent == "view_memory":

            self.pending_memory_clear = False

            return self.describe_memories(message)

        if intent == "clear_memory":

            self.pending_memory_clear = True

            response = (
                "Are you sure you want me to delete all your "
                "saved memories? This cannot be undone."
            )

            self.add_to_history(message, response)

            return response

        if intent == "confirm_clear":

            self.memory.clear_memories()

            remaining = self.memory.get_memories()

            self.pending_memory_clear = False

            if not remaining:

                response = "All your saved memories have been cleared."

                self.conversation_history.clear()

            else:

                response = "I couldn't clear all your saved memories."

            self.add_to_history(message, response)

            return response

        if intent == "cancel_clear":

            self.pending_memory_clear = False

            response = "No problem. Your saved memories are untouched."

            self.add_to_history(message, response)

            return response

        if self.pending_memory_clear:

            response = (
                "I haven't deleted anything. Please clearly confirm "
                "if you want me to delete all your saved memories, "
                "or tell me to cancel."
            )

            self.add_to_history(message, response)

            return response

        # =====================================
        # TASK COMMANDS
        # =====================================

        task_response = self.task_manager.handle_command(message)

        if task_response is not None:

            # Task listings should be phrased naturally by the AI.
            if task_response.startswith("Here's what you've got:"):

                task_response = self.natural_task_response(
                    message,
                    task_response
                )

            self.add_to_history(message, task_response)

            return task_response

        # =====================================
        # NORMAL CONVERSATION
        # =====================================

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
                    + "\nUse these details naturally when relevant."
                )
            })

        task_context = self.task_manager.get_task_context()

        messages.append({
            "role": "system",
            "content": task_context
        })

        messages.extend(self.conversation_history)

        messages.append({
            "role": "user",
            "content": message
        })

        response = self.ai.generate_response(messages)

        response = self.clean_response(response)

        self.memory_manager.process_message(message)

        self.add_to_history(message, response)

        return response

    # =========================================
    # NATURAL MEMORY RECALL
    # =========================================

    def describe_memories(self, original_message):

        saved_memories = self.memory.get_memories()

        if not saved_memories:

            response = (
                "I haven't learned a great deal about you just yet. "
                "Give me some time. I'm sure we'll get there."
            )

        else:

            memory_list = "\n".join(
                content for memory_id, content in saved_memories
            )

            messages = [
                {
                    "role": "system",
                    "content": self.system_prompt
                },
                {
                    "role": "system",
                    "content": (
                        "Here are the actual facts saved about the user:\n\n"
                        + memory_list
                    )
                },
                {
                    "role": "system",
                    "content": (
                        "Speak naturally about what you know about the user. "
                        "Combine related facts into a conversational response. "
                        "Do not use lists or mention databases. "
                        "Never invent facts."
                    )
                },
                {
                    "role": "user",
                    "content": original_message
                }
            ]

            response = self.ai.generate_response(messages)

            response = self.clean_response(response)

        self.add_to_history(original_message, response)

        return response

    # =========================================
    # CONVERSATION HISTORY
    # =========================================

    def add_to_history(self, user_message, assistant_response):

        self.conversation_history.append({
            "role": "user",
            "content": user_message
        })

        self.conversation_history.append({
            "role": "assistant",
            "content": assistant_response
        })


# =========================================
# STANDALONE TEST
# =========================================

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
