"""The live agent: reads a report, checks the quote, finds the patient and drafts a task."""
import json
import re

import httpx

from clinic_api import API_KEY

KEY = {"x-api-key": API_KEY}
MODEL = "databricks-meta-llama-3-3-70b-instruct"

PROMPT = """You help a hospital follow-up team.

WHY THIS MATTERS
Doctors write advice such as "repeat X-ray in 6 weeks" inside long reports. If nobody notices it, the patient misses an important check. Your answer creates a task for staff. A missed request can harm a patient. A wrong flag wastes staff time and makes them stop trusting the list.

YOUR TASK
Decide whether the report ASKS FOR or SUGGESTS another scan, test or later check. Judge only what is written. Do not decide what the patient needs.

STEPS
1. Find the exact words that ask for something to be done.
2. If there are none, answer no.
3. If there are, check that they mean a new scan, test, visit or later check.

ANSWER YES
- "Recommend CT", "repeat X-ray in 6 weeks", "could be followed up in 6 months"
- soft wording: "CT may be helpful", "could be further characterized with CT"
- conditions: "if concern continues, rib films", "if no old films are available, CT"
- the scan name is hidden as XXXX, but a new scan is clearly being asked for

ANSWER NO
- it only says what a finding could be: "may represent pneumonia", "atelectasis versus infiltrate"
- it is only unsure: "infiltrate cannot be excluded"
- it sounds serious but asks for nothing: "concerning for infection"
- it describes a limit of this X-ray, or a general fact about CT
- it only asks for clinical correlation, a comparison with an existing scan, or an immediate action such as moving a tube

Reply with JSON only: {"follow_up": "yes" or "no", "evidence": "the exact words that ask for it, or empty"}

Report:
"""

AGENT_RULES = """You help a hospital follow-up team. A report asks for follow-up and you must draft a task for staff.
First call find_patient. If exactly one patient is found, call create_task.
If none or more than one is found, call ask_a_person. Never guess a patient. Use one tool at a time.
In the action, keep every condition and time from the report, such as "if no older films are available" or "in 6 weeks"."""


class AIUnavailable(Exception):
    """The AI could not answer. The message is safe to show to visitors."""


def tool(name, description, fields):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": {k: {"type": "string", "description": v} for k, v in fields.items()},
        "required": list(fields)}}}


TOOLS = [
    tool("find_patient", "Look up the patient this report belongs to.", {"report_id": "the report number"}),
    tool("create_task", "Draft a follow-up task. Use only when exactly one patient was found.",
         {"patient_id": "the patient_id returned by find_patient",
          "action": "one short sentence saying what staff should arrange, including any condition or time in the report"}),
    tool("ask_a_person", "Hand over to staff. Use when no patient or more than one patient was found.",
         {"reason": "why a person needs to look at this"}),
]


def squash(text):
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def quote_is_real(quote, report):
    return bool(squash(quote)) and squash(quote) in squash(report)


class Databricks:
    """Sends messages to the model running in Databricks."""

    def __init__(self, host, token):
        host = host.strip().rstrip("/")
        self.url = (host if "://" in host else "https://" + host) + f"/serving-endpoints/{MODEL}/invocations"
        self.token = token.strip()

    def ask(self, messages, tools=None):
        body = {"messages": messages, "temperature": 0.0, "max_tokens": 400}
        if tools:
            body["tools"] = tools
        try:
            reply = httpx.post(self.url, json=body, headers={"Authorization": f"Bearer {self.token}"}, timeout=60)
        except httpx.HTTPError:
            raise AIUnavailable("The AI did not reply in time.") from None
        if reply.status_code == 429:
            raise AIUnavailable("The free AI limit has been reached. Please try again later.")
        if reply.status_code in (401, 403):
            raise AIUnavailable("The app is not allowed to use the AI. The access token may have expired.")
        if reply.status_code != 200:
            raise AIUnavailable(f"The AI returned an error (code {reply.status_code}).")
        try:
            return reply.json()["choices"][0]["message"]
        except (ValueError, KeyError, IndexError):
            raise AIUnavailable("The AI sent an answer the app could not read.") from None


def read_report(ai, text):
    answer = ai.ask([{"role": "user", "content": PROMPT + text}]).get("content") or ""
    match = re.search(r"\{.*\}", answer, re.S)
    try:
        parsed = json.loads(match.group())
        choice = str(parsed["follow_up"]).strip().lower()
        if choice in ("yes", "no"):
            return choice, str(parsed.get("evidence") or "")
    except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
        pass
    return "unreadable", ""


def handle_report(ai, clinic, report_id, text):
    """Returns what happened: outcome, detail, evidence and the steps taken."""
    steps = []

    def finish(outcome, detail="", evidence=""):
        return {"report_id": report_id, "text": text, "outcome": outcome, "detail": detail,
                "evidence": evidence, "steps": steps}

    try:
        choice, evidence = read_report(ai, text)
        steps.append(f"AI read the report: follow-up = {choice}")
        if choice == "no":
            return finish("no follow-up")
        if choice != "yes":
            return finish("person", "The AI's answer could not be read.")
        if not quote_is_real(evidence, text):
            steps.append("Code check: the quote is NOT in the report")
            return finish("person", f"The AI's quote is not in the report. It was: {evidence or '(empty)'}")
        steps.append("Code check: the quote is in the report")

        messages = [{"role": "system", "content": AGENT_RULES},
                    {"role": "user", "content": f"Report number: {report_id}\nWhat the report asks for: {evidence}"}]
        found = None
        for _ in range(6):
            message = ai.ask(messages, TOOLS)
            calls = message.get("tool_calls") or []
            if not calls:
                return finish("person", "The AI stopped without choosing a tool.", evidence)
            call = calls[0]
            name = call["function"]["name"]
            try:
                wants = json.loads(call["function"].get("arguments") or "{}")
            except json.JSONDecodeError:
                wants = {}
            wants = wants if isinstance(wants, dict) else {}
            steps.append(f"AI chose the tool {name}")

            if name == "find_patient":
                found = result = clinic.get("/patients", params={"report_id": report_id}, headers=KEY).json()
                steps.append(f"Clinic API found {len(found)} patient(s)")
            elif name == "create_task" and found and len(found) == 1 and wants.get("patient_id") == found[0]["patient_id"]:
                action = re.sub(r"[\[\]<>`*_#$|]", "", str(wants.get("action") or "Arrange follow-up"))[:200]
                clinic.post("/tasks", headers=KEY, json={
                    "report_id": report_id, "patient_id": found[0]["patient_id"],
                    "action": action, "evidence": evidence}).raise_for_status()
                steps.append("Clinic API saved the task, waiting for approval")
                return finish("task", action, evidence)
            elif name == "ask_a_person":
                return finish("person", str(wants.get("reason") or "The AI asked for help.")[:300], evidence)
            else:
                result = {"refused": "Look up the patient first. Exactly one must match."}
                steps.append("Our code refused that choice")
            messages.append({"role": "assistant", "content": message.get("content") or "", "tool_calls": [call]})
            messages.append({"role": "tool", "tool_call_id": call.get("id", ""), "content": json.dumps(result)})
        return finish("person", "The AI took too many steps.", evidence)
    except AIUnavailable as problem:
        steps.append("The AI was not available")
        return finish("person", str(problem))
