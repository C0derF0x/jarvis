
import json
import re

from pathlib import Path
from datetime import date, datetime, timedelta


class TaskManager:

    def __init__(self, ai, project_root):
        self.ai = ai
        self.tasks_file = Path(project_root) / "tasks.json"
        self.status_file = Path(project_root) / "task_status.json"

        self.pending_action = None

        # Remembers the most recently added or moved task during this session.
        self.last_task = None

    # =========================================
    # STORAGE
    # =========================================

    def load_tasks(self):
        try:
            if not self.tasks_file.exists():
                return {}

            with open(self.tasks_file, "r", encoding="utf-8") as file:
                data = json.load(file)

            if not isinstance(data, dict):
                raise ValueError("Invalid tasks.json structure")

            return data

        except (OSError, json.JSONDecodeError, ValueError) as error:
            print(f"[TASK ERROR] {error}")
            return None

    def save_tasks(self, tasks):
        temporary_file = self.tasks_file.with_suffix(".tmp")

        try:
            with open(temporary_file, "w", encoding="utf-8") as file:
                json.dump(tasks, file, indent=4, ensure_ascii=False)

            temporary_file.replace(self.tasks_file)
            return True

        except OSError as error:
            print(f"[TASK SAVE ERROR] {error}")
            return False

    def load_status(self):
        try:
            if not self.status_file.exists():
                return {}

            with open(self.status_file, "r", encoding="utf-8") as file:
                data = json.load(file)

            return data if isinstance(data, dict) else {}

        except (OSError, json.JSONDecodeError) as error:
            print(f"[TASK STATUS ERROR] {error}")
            return {}

    def save_status(self, status):
        temporary_file = self.status_file.with_suffix(".tmp")

        try:
            with open(temporary_file, "w", encoding="utf-8") as file:
                json.dump(status, file, indent=4, ensure_ascii=False)

            temporary_file.replace(self.status_file)
            return True

        except OSError as error:
            print(f"[TASK STATUS SAVE ERROR] {error}")
            return False

    @staticmethod
    def status_key(task_date, task):
        return f"{task_date}|{task}"

    @staticmethod
    def valid_date(value):
        try:
            datetime.strptime(value, "%Y-%m-%d")
            return True
        except (ValueError, TypeError):
            return False

    # =========================================
    # RECENT TASK CONTEXT
    # =========================================

    def remember_task(self, task_date, task):
        self.last_task = {
            "date": task_date,
            "task": task
        }

    def get_recent_task_context(self):
        if not self.last_task:
            return "There is no recently added task."

        return (
            f"Most recently added or moved task: "
            f"{self.last_task['task']}\n"
            f"Its current date: {self.last_task['date']}"
        )

    def has_explicit_date(self, message):
        """
        Checks whether the user actually mentioned a date.

        If they did not, a follow-up task can inherit the
        date of the previous task.
        """

        message = message.casefold()

        patterns = [
            r"\btoday\b",
            r"\btomorrow\b",
            r"\bday after tomorrow\b",
            r"\byesterday\b",
            r"\bnext week\b",
            r"\bthis week\b",
            r"\bnext month\b",
            r"\bmonday\b",
            r"\btuesday\b",
            r"\bwednesday\b",
            r"\bthursday\b",
            r"\bfriday\b",
            r"\bsaturday\b",
            r"\bsunday\b",
            r"\bin \d+ days?\b",
            r"\bin \d+ weeks?\b",
            r"\b\d{4}-\d{2}-\d{2}\b",
            r"\b\d{1,2}(st|nd|rd|th)?\s+"
            r"(january|february|march|april|may|june|"
            r"july|august|september|october|november|december)\b"
        ]

        return any(re.search(pattern, message) for pattern in patterns)

    def recent_task_still_exists(self, tasks):
        if not self.last_task:
            return False

        task_date = self.last_task["date"]
        task = self.last_task["task"]

        return task in tasks.get(task_date, [])

    # =========================================
    # AI COMMAND INTERPRETATION
    # =========================================

    def interpret_command(self, message):

        today = date.today()

        tasks = self.load_tasks()
        if tasks is None:
            tasks = {}

        saved_task_lines = []

        for task_date, task_list in tasks.items():
            if isinstance(task_list, list):
                for task in task_list:
                    saved_task_lines.append(
                        f"- {task} | {task_date}"
                    )

        saved_tasks_context = (
            "\n".join(saved_task_lines)
            if saved_task_lines
            else "No saved tasks."
        )

        prompt = f"""
You are Jarvis's task command interpreter.

Today's date is {today.isoformat()}.

RECENT TASK:
{self.get_recent_task_context()}

CURRENT SAVED TASKS:
{saved_tasks_context}

Understand the user's request and return exactly one JSON object.

Available actions:
none
add
delete
reschedule
complete
reopen
list
clear_all

JSON format:

{{
    "action": "none",
    "task": "",
    "date": "",
    "new_date": "",
    "period": "all"
}}

RULES:

- add: create a new task.
- delete: delete a specific task.
- reschedule: move a task to another date.
- complete: mark a task as completed.
- reopen: mark a completed task as pending.
- list: show tasks or a requested date range.
- clear_all: delete every task.
- none: ordinary conversation or unrelated requests.

IMPORTANT TASK REFERENCES:

- The user may refer to a task using words such as "it",
  "that task", "the previous task" or "the newly added task".
- Use the recent task information to resolve these references.
- If the user says "move the newly added task", use the
  most recently added task's actual description.
- Do not invent a task description.
- Do not select a different task when the user refers
  to the most recently added task.

DATES:

- Always return dates as YYYY-MM-DD.
- Resolve relative dates using today's date.
- Tomorrow means the following calendar day.
- Next Monday means the next Monday after today.
- If the user says simply "Monday", resolve to the
  next upcoming Monday, including today if today is Monday.
- For add, use today's date if no date is specified.
- For reschedule, new_date is the destination date.
- For delete, complete and reopen, date may be empty
  if the user has not specified a date.

FOLLOW-UP TASKS:

- If the user says "another task", "add one more",
  "same day" or similar wording, consider the previous
  task's date.
- If no new date is specified, use the recent task's date.
- Do not confuse the current date with the date of
  the previous task.

TASK DESCRIPTION:

- Return the actual task description, not the entire sentence.
- Preserve important details.
- Never invent a task.

OTHER RULES:

- Do not interpret ordinary discussion about tasks as a command.
- A request for prioritisation is not a modification command.
- If the user asks what tasks they have, use list.
- If the user asks what they should prioritise, use none.

LIST PERIOD:

- Use "all" for all tasks.
- Use "today" for today's tasks.
- Use "week" for this week.
- Use "upcoming" for future tasks.
- Use "overdue" for overdue tasks.

Return ONLY valid JSON. No Markdown or explanations.
"""

        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": message}
        ]

        result = self.ai.generate_response(messages)

        try:
            cleaned = result.strip()

            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
                cleaned = cleaned.rsplit("```", 1)[0]

            data = json.loads(cleaned)

            valid_actions = {
                "none",
                "add",
                "delete",
                "reschedule",
                "complete",
                "reopen",
                "list",
                "clear_all"
            }

            if data.get("action") not in valid_actions:
                return {"action": "none"}

            return data

        except (AttributeError, json.JSONDecodeError, TypeError):
            print("[TASK] Could not interpret task command.")
            return {"action": "none"}

    # =========================================
    # TASK LOOKUP
    # =========================================

    def find_tasks(self, tasks, target, task_date=None):

        matches = []

        if not target:
            return matches

        target = target.strip().casefold()

        for date_key, task_list in tasks.items():

            if task_date and date_key != task_date:
                continue

            if not isinstance(task_list, list):
                continue

            for index, task in enumerate(task_list):

                if not isinstance(task, str):
                    continue

                if task.strip().casefold() == target:
                    matches.append({
                        "date": date_key,
                        "task": task,
                        "index": index
                    })

        return matches

    def format_task(self, task_date, task, completed=False):

        try:
            readable_date = datetime.strptime(
                task_date, "%Y-%m-%d"
            ).strftime("%A, %d %B")

        except ValueError:
            readable_date = task_date

        status = "Completed" if completed else "Pending"

        return f"{task} — {readable_date} ({status})"

    # =========================================
    # LIST TASKS
    # =========================================

    def list_tasks(self, period="all"):

        # Always reload from disk. Never trust old in-memory data.
        tasks = self.load_tasks()

        if tasks is None:
            return "I couldn't access your task file."

        status = self.load_status()
        today = date.today()

        results = []

        for date_key, task_list in tasks.items():

            if not isinstance(task_list, list):
                continue

            try:
                task_date = datetime.strptime(
                    date_key, "%Y-%m-%d"
                ).date()

            except ValueError:
                continue

            if period == "today" and task_date != today:
                continue

            if period == "week":
                if (task_date - today).days < 0:
                    continue

                if (task_date - today).days > 6:
                    continue

            if period == "upcoming" and task_date < today:
                continue

            if period == "overdue" and task_date >= today:
                continue

            for task in task_list:

                if not isinstance(task, str):
                    continue

                completed = bool(
                    status.get(
                        self.status_key(date_key, task),
                        False
                    )
                )

                if period == "overdue" and completed:
                    continue

                results.append(
                    (task_date, task, completed, date_key)
                )

        results.sort(key=lambda item: item[0])

        if not results:
            return "Here's what you've got:\n\nYou don't have any tasks matching that."

        lines = []

        for task_date, task, completed, date_key in results:
            lines.append(
                self.format_task(date_key, task, completed)
            )

        return "Here's what you've got:\n\n" + "\n".join(lines)

    # =========================================
    # PENDING CONFIRMATIONS
    # =========================================

    def handle_confirmation(self, message):

        if self.pending_action is None:
            return None

        answer = message.strip().casefold()

        yes_words = {
            "yes", "yes please", "confirm", "do it",
            "go ahead", "proceed", "yeah", "yep"
        }

        no_words = {
            "no", "cancel", "don't", "do not",
            "leave it", "never mind", "nope"
        }

        if answer in yes_words:

            action = self.pending_action
            self.pending_action = None

            if action["type"] == "delete":

                tasks = self.load_tasks()

                if tasks is None:
                    return "I couldn't access your tasks."

                date_key = action["date"]
                task = action["task"]
                task_list = tasks.get(date_key, [])

                try:
                    index = task_list.index(task)

                except ValueError:
                    return "That task no longer exists. Nothing was deleted."

                removed = task_list.pop(index)

                if not task_list:
                    tasks.pop(date_key, None)

                if not self.save_tasks(tasks):
                    return "I couldn't save the change. Your task is still there."

                verified = self.load_tasks()

                if verified is None or task in verified.get(date_key, []):
                    return "I couldn't verify the deletion. Please check your tasks."

                status = self.load_status()
                status.pop(self.status_key(date_key, task), None)
                self.save_status(status)

                return f"Done. I've deleted '{task}'."

            if action["type"] == "clear_all":

                if not self.save_tasks({}):
                    return "I couldn't clear your tasks."

                verified = self.load_tasks()

                if verified != {}:
                    return "I couldn't verify that your tasks were cleared."

                self.save_status({})
                self.last_task = None

                return "All your tasks have been cleared."

        if answer in no_words:
            self.pending_action = None
            return "No problem. I've left your tasks untouched."

        return (
            "I haven't changed anything yet. "
            "Please say yes to confirm or no to cancel."
        )

    # =========================================
    # EXECUTE COMMAND
    # =========================================

    def handle_command(self, message):

        if self.pending_action is not None:
            return self.handle_confirmation(message)

        command = self.interpret_command(message)
        action = command.get("action", "none")

        if action == "none":
            return None

        if action == "list":
            return self.list_tasks(command.get("period", "all"))

        tasks = self.load_tasks()

        if tasks is None:
            return "I couldn't access your task file."

        status = self.load_status()

        # =====================================
        # ADD
        # =====================================

        if action == "add":

            task = str(command.get("task", "")).strip()
            task_date = str(command.get("date", "")).strip()

            if not task:
                return "What task would you like me to add?"

            # If this is a follow-up add without a new date,
            # inherit the date of the previous task.
            same_day_reference = (
                "same day" in message.casefold()
                or "same date" in message.casefold()
            )

            if (
                self.last_task
                and self.recent_task_still_exists(tasks)
                and (
                    same_day_reference
                    or not self.has_explicit_date(message)
                )
            ):
                task_date = self.last_task["date"]

            if not self.valid_date(task_date):
                return "I couldn't understand the date. Could you specify it again?"

            tasks.setdefault(task_date, [])

            if task in tasks[task_date]:
                return f"'{task}' is already scheduled for that date."

            tasks[task_date].append(task)

            if not self.save_tasks(tasks):
                return "I couldn't save that task."

            # Verify the task was actually written to disk.
            verified = self.load_tasks()

            if verified is None or task not in verified.get(task_date, []):
                return "I couldn't verify that the task was saved."

            self.remember_task(task_date, task)

            readable_date = datetime.strptime(
                task_date, "%Y-%m-%d"
            ).strftime("%A, %d %B")

            return (
                f"Consider it done. I've added '{task}' "
                f"for {readable_date}."
            )

        # =====================================
        # DELETE ALL
        # =====================================

        if action == "clear_all":

            if not any(
                isinstance(value, list) and value
                for value in tasks.values()
            ):
                return "There are no tasks to clear."

            self.pending_action = {"type": "clear_all"}

            return (
                "Are you sure you want me to delete every task "
                "from your calendar? Say yes to confirm or no to cancel."
            )

        # =====================================
        # FIND TARGET
        # =====================================

        target = str(command.get("task", "")).strip()
        task_date = str(command.get("date", "")).strip() or None

        # Resolve references such as "it", "that task",
        # or "the newly added task" to the actual recent task.
        generic_references = {
            "it",
            "that",
            "that task",
            "the task",
            "this task",
            "the previous task",
            "the last task",
            "the newly added task",
            "newly added task",
            "the recent task"
        }

        if (
            self.last_task
            and self.recent_task_still_exists(tasks)
            and (
                not target
                or target.casefold() in generic_references
                or (
                    action == "reschedule"
                    and target.casefold() in {
                        "new task",
                        "newly added",
                        "recently added task"
                    }
                )
            )
        ):
            target = self.last_task["task"]

            # Only use the remembered date if the user did not
            # explicitly specify a source date.
            if not task_date:
                task_date = self.last_task["date"]

        if not target:
            return "Which task are you referring to?"

        matches = self.find_tasks(tasks, target, task_date)

        if not matches:

            possible = []

            for date_key, task_list in tasks.items():

                if not isinstance(task_list, list):
                    continue

                for task in task_list:

                    if (
                        isinstance(task, str)
                        and target.casefold() in task.casefold()
                    ):
                        possible.append((date_key, task))

            if possible:
                options = "\n".join(
                    f"- {task} ({date_key})"
                    for date_key, task in possible[:5]
                )

                return (
                    "I couldn't find an exact match. "
                    "Did you mean one of these?\n" + options
                )

            return f"I couldn't find a task called '{target}'."

        if len(matches) > 1:

            options = "\n".join(
                f"- {item['task']} ({item['date']})"
                for item in matches
            )

            return (
                "I found more than one matching task. "
                "Which one did you mean?\n" + options
            )

        match = matches[0]

        date_key = match["date"]
        task = match["task"]
        index = match["index"]

        # =====================================
        # DELETE
        # =====================================

        if action == "delete":

            self.pending_action = {
                "type": "delete",
                "date": date_key,
                "task": task
            }

            return (
                f"Just to confirm, should I delete '{task}' "
                f"scheduled for {date_key}?"
            )

        # =====================================
        # COMPLETE / REOPEN
        # =====================================

        if action in {"complete", "reopen"}:

            key = self.status_key(date_key, task)

            if action == "complete":

                if status.get(key, False):
                    return f"'{task}' is already marked as complete."

                status[key] = True

                if not self.save_status(status):
                    return "I couldn't save the completion status."

                verified_status = self.load_status()

                if not verified_status.get(key, False):
                    return "I couldn't verify the completion status."

                return f"Nicely done. I've marked '{task}' as complete."

            else:

                if not status.get(key, False):
                    return f"'{task}' is already pending."

                status[key] = False

                if not self.save_status(status):
                    return "I couldn't update that task."

                verified_status = self.load_status()

                if verified_status.get(key, False):
                    return "I couldn't verify the updated task status."

                return f"I've reopened '{task}'."

        # =====================================
        # RESCHEDULE
        # =====================================

        if action == "reschedule":

            new_date = str(command.get("new_date", "")).strip()

            if not self.valid_date(new_date):
                return "What date should I move that task to?"

            if new_date == date_key:
                return f"'{task}' is already scheduled for that date."

            # Build a separate copy. Do not alter the original
            # task data until the destination is verified.
            updated_tasks = {
                key: list(value) if isinstance(value, list) else value
                for key, value in tasks.items()
            }

            updated_tasks[date_key].pop(index)

            if not updated_tasks[date_key]:
                updated_tasks.pop(date_key)

            updated_tasks.setdefault(new_date, [])
            updated_tasks[new_date].append(task)

            if not self.save_tasks(updated_tasks):
                return "I couldn't save the new date. Your task hasn't been moved."

            # Reload the actual file and verify both sides.
            verified = self.load_tasks()

            if verified is None:
                return "I couldn't verify the move. Please check your task calendar."

            old_still_has_task = task in verified.get(date_key, [])
            new_has_task = task in verified.get(new_date, [])

            if old_still_has_task or not new_has_task:
                return (
                    "The move couldn't be verified. "
                    "I won't claim it was moved. Please check your task calendar."
                )

            # Move completion status only after task move is verified.
            old_key = self.status_key(date_key, task)
            new_key = self.status_key(new_date, task)

            if old_key in status:
                updated_status = dict(status)
                updated_status[new_key] = updated_status.pop(old_key)

                if self.save_status(updated_status):
                    status_check = self.load_status()

                    if status_check.get(new_key) == updated_status[new_key]:
                        pass
                    else:
                        print("[TASK] Could not verify migrated completion status.")

            self.remember_task(new_date, task)

            readable_date = datetime.strptime(
                new_date, "%Y-%m-%d"
            ).strftime("%A, %d %B")

            return f"Done. I've moved '{task}' to {readable_date}."

        return None

    # =========================================
    # TASK CONTEXT FOR AI
    # =========================================

    def get_task_context(self):

        # Always read the actual saved files.
        tasks = self.load_tasks()

        if tasks is None:
            return "TASK DATA UNAVAILABLE. Do not invent or assume tasks."

        status = self.load_status()
        today = date.today()

        lines = [
            "CURRENT TASK INFORMATION",
            f"Today's date: {today.strftime('%A, %d %B %Y')}",
            "The following tasks are read directly from tasks.json.",
            "Completion status is read from task_status.json.",
            "This saved information is the source of truth.",
            ""
        ]

        all_items = []

        for date_key, task_list in tasks.items():

            if not isinstance(task_list, list):
                continue

            try:
                task_date = datetime.strptime(
                    date_key, "%Y-%m-%d"
                ).date()

            except ValueError:
                continue

            for task in task_list:

                if not isinstance(task, str):
                    continue

                completed = bool(
                    status.get(self.status_key(date_key, task), False)
                )

                all_items.append(
                    (task_date, date_key, task, completed)
                )

        all_items.sort(key=lambda item: item[0])

        if not all_items:
            lines.append("There are currently no saved tasks.")
            return "\n".join(lines)

        for task_date, date_key, task, completed in all_items:

            if completed:
                state = "COMPLETED"
            elif task_date < today:
                state = "OVERDUE"
            else:
                state = "PENDING"

            readable_date = task_date.strftime("%A, %d %B %Y")

            lines.append(
                f"- {task} | {readable_date} | {state}"
            )

        return "\n".join(lines)
