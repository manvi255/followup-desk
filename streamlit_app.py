"""Follow-up Desk: the screen where staff approve or reject drafted tasks."""
import html
import re

import streamlit as st
from fastapi.testclient import TestClient

from clinic_api import API_KEY, create_clinic
from demo_data import PATIENTS, REPORTS

KEY = {"x-api-key": API_KEY}
REPORT_BY_ID = {r["id"]: r for r in REPORTS}


def squash(text):
    return re.sub(r"\s+", " ", text).strip().lower()


def process_reports(clinic):
    """Applies the same safety checks as the agent. Returns the reports that need a person."""
    needs_person = []
    for report in REPORTS:
        if report["follow_up"] != "yes":
            continue
        if squash(report["evidence"]) not in squash(report["text"]):
            needs_person.append((report, "The AI's quote is not in the report, so no task was made."))
            continue
        found = clinic.get("/patients", params={"report_id": report["id"]}, headers=KEY).json()
        if len(found) != 1:
            who = "No patient is" if not found else f"{len(found)} patients are"
            needs_person.append((report, f"{who} linked to this report. The agent does not guess."))
            continue
        clinic.post("/tasks", headers=KEY, json={
            "report_id": report["id"], "patient_id": found[0]["patient_id"],
            "action": report["action"], "evidence": report["evidence"]}).raise_for_status()
    return needs_person


def show_report(report, highlight=""):
    text = html.escape(report["text"])
    quote = html.escape(highlight)
    if quote and quote in text:
        text = text.replace(quote, f"<mark>{quote}</mark>")
    st.markdown(text, unsafe_allow_html=True)


def decide(task_id, status):
    reply = st.session_state.clinic.post(f"/tasks/{task_id}/decision", json={"status": status}, headers=KEY)
    if reply.status_code == 409:
        st.toast("This task was already decided.")


def reset():
    st.session_state.clear()


st.set_page_config(page_title="Follow-up Desk", layout="centered")

if "clinic" not in st.session_state:
    st.session_state.clinic = TestClient(create_clinic(PATIENTS))
    st.session_state.needs_person = process_reports(st.session_state.clinic)

tasks = st.session_state.clinic.get("/tasks", headers=KEY).json()
waiting = [t for t in tasks if t["status"] == "waiting for approval"]
decided = [t for t in tasks if t["status"] != "waiting for approval"]
needs_person = st.session_state.needs_person
no_follow_up = [r for r in REPORTS if r["follow_up"] == "no"]
names = {p["patient_id"]: p for p in PATIENTS}

st.title("Follow-up Desk")
st.write("Finds X-ray reports that ask for another check, and drafts a task for staff to approve.")
st.info("This demo uses invented reports and patients, with pre-written AI answers. "
        "The live agent runs in Databricks. See the notebooks in the repository.")

to_approve, person, nothing, done, results = st.tabs([
    f"To approve ({len(waiting)})", f"Needs a person ({len(needs_person)})",
    f"No follow-up ({len(no_follow_up)})", f"Decided ({len(decided)})", "Test results"])

with to_approve:
    if not waiting:
        st.success("Nothing is waiting for approval.")
    for task in waiting:
        patient = names[task["patient_id"]]
        with st.container(border=True):
            st.subheader(task["action"])
            st.caption(f"{patient['name']}, born {patient['born']} · {patient['patient_id']} · Report {task['report_id']}")
            show_report(REPORT_BY_ID[task["report_id"]], task["evidence"])
            yes, no = st.columns(2)
            yes.button("Approve", key=f"yes-{task['task_id']}", type="primary", width="stretch",
                       on_click=decide, args=(task["task_id"], "approved"))
            no.button("Reject", key=f"no-{task['task_id']}", width="stretch",
                      on_click=decide, args=(task["task_id"], "rejected"))

with person:
    st.write("The agent stopped on these reports instead of guessing.")
    for report, reason in needs_person:
        with st.container(border=True):
            st.markdown(f"**Report {report['id']}**")
            st.warning(reason)
            show_report(report)
            if "quote" in reason:
                st.caption(f"The AI's quote was: \"{report['evidence']}\"")

with nothing:
    st.write("These reports don't ask for another check, even if they mention a finding.")
    for report in no_follow_up:
        with st.container(border=True):
            st.markdown(f"**Report {report['id']}**")
            show_report(report)

with done:
    if not decided:
        st.write("Approve or reject a task to see it here.")
    for task in decided:
        st.markdown(f"**{task['status'].capitalize()}:** {task['action']} ({names[task['patient_id']]['name']})")
    st.button("Start the demo again", on_click=reset)

with results:
    st.write("These are the results from real public reports, tested in Databricks.")
    st.markdown("""
**70 hidden reports that I labelled**

| Method | Found | Wrong flags |
|---|---|---|
| Keyword search | 26 of 26 | 2 |
| AI, prompt 2 | 26 of 26 | 3 |

**300 new reports with none of the keywords**

| Prompt | Real requests found | Wrong flags |
|---|---|---|
| Prompt 2 | 13 | 13 |
| Prompt 3 | 13 | 1 |

For the 300 reports, an AI assistant suggested the answers and I reviewed them. The README lists all the limits.
""")
