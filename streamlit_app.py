"""Follow-up Desk: the screen where staff approve or reject drafted tasks."""
import datetime
import html

import streamlit as st
from fastapi.testclient import TestClient

from agent import KEY, Databricks, handle_report, quote_is_real
from clinic_api import create_clinic
from demo_data import PATIENTS, REPORTS
from load_reports import clean, read_csv

REPORTS_PER_RUN = 5
REPORTS_PER_VISIT = 15
REPORTS_PER_DAY = 60
REPORT_BY_ID = {r["id"]: r for r in REPORTS}


def process_reports(clinic):
    """Applies the same safety checks as the agent. Returns the reports that need a person."""
    needs_person = []
    for report in REPORTS:
        if report["follow_up"] != "yes":
            continue
        if not quote_is_real(report["evidence"], report["text"]):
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


def show_text(text, highlight=""):
    safe, quote = html.escape(text), html.escape(highlight)
    if quote and quote in safe:
        safe = safe.replace(quote, f"<mark>{quote}</mark>")
    st.html(f"<p>{safe}</p>")


def decide(clinic, task_id, status):
    reply = clinic.post(f"/tasks/{task_id}/decision", json={"status": status}, headers=KEY)
    if reply.status_code == 409:
        st.toast("This task was already decided.")


def approval_buttons(clinic, task, place):
    yes, no = st.columns(2)
    yes.button("Approve", key=f"{place}-yes-{task['task_id']}", type="primary", width="stretch",
               on_click=decide, args=(clinic, task["task_id"], "approved"))
    no.button("Reject", key=f"{place}-no-{task['task_id']}", width="stretch",
              on_click=decide, args=(clinic, task["task_id"], "rejected"))


def reset():
    st.session_state.clear()


@st.cache_resource
def used_today():
    """Counts reports read by the live AI today, across all visitors."""
    return {"day": None, "count": 0}


def reports_left():
    today, usage = datetime.date.today(), used_today()
    if usage["day"] != today:
        usage.update(day=today, count=0)
    return max(0, min(REPORTS_PER_RUN, REPORTS_PER_VISIT - st.session_state.get("used", 0),
                      REPORTS_PER_DAY - usage["count"]))


def connect_ai():
    try:
        return Databricks(st.secrets["DATABRICKS_HOST"], st.secrets["DATABRICKS_TOKEN"])
    except (KeyError, FileNotFoundError):
        return None


def run_own_reports(ai, texts):
    """Gives each report an invented patient, then lets the live agent handle it."""
    ids = [f"MY-{n}" for n in range(1, len(texts) + 1)]
    patients = [{"patient_id": f"P-9{n:02d}", "name": f"Demo patient {n}", "born": "unknown", "report_id": i}
                for n, i in enumerate(ids, 1)]
    clinic, results = TestClient(create_clinic(patients)), []
    bar = st.progress(0.0, "Starting...")
    for n, (report_id, text) in enumerate(zip(ids, texts), 1):
        bar.progress((n - 1) / len(ids), f"The AI is reading report {n} of {len(ids)}...")
        used_today()["count"] += 1
        st.session_state.used = st.session_state.get("used", 0) + 1
        results.append(handle_report(ai, clinic, report_id, text))
    bar.empty()
    st.session_state.own = {"clinic": clinic, "results": results}


def own_reports_tab():
    st.write("Paste a report or upload a CSV. The app cleans it, then the live AI agent handles it.")
    st.warning("Do not add real patient information. Reports are sent to an AI model in Databricks.")
    ai = connect_ai()
    if ai is None:
        st.info("The live AI is not connected right now. The other tabs still work.")
        return

    how = st.radio("How do you want to add reports?", ["Paste a report", "Upload a CSV"], horizontal=True)
    texts, problem = [], ""
    if how == "Paste a report":
        texts = [st.text_area("Report", height=140, max_chars=4000,
                              placeholder="Small opacity in the right lung. Repeat chest X-ray in 4 weeks.")]
    else:
        file = st.file_uploader("CSV file", type="csv", max_upload_size=2,
                                help="Needs a column called report_text, or columns called findings and impression.")
        if file:
            try:
                texts = read_csv(file.getvalue())
            except ValueError as error:
                problem = str(error)
    if problem:
        st.error(problem)
        return

    ready, counts = clean(texts)
    if how == "Upload a CSV" and texts:
        st.markdown(f"**Cleaned:** {counts['loaded']} loaded, {counts['empty']} empty, {counts['repeated']} repeated, "
                    f"{counts['too long']} too long, **{counts['ready']} ready**. No words were changed.")
    left = reports_left()
    if len(ready) > left > 0:
        st.caption(f"This demo handles up to {left} reports at a time, so it will use the first {left}.")
    if left == 0:
        st.info("The live demo has reached its limit. Please try again later.")
    if st.button("Run the agent", type="primary", disabled=left == 0):
        if ready:
            run_own_reports(ai, ready[:left])
        else:
            st.warning("Add a report first.")

    own = st.session_state.get("own")
    if not own:
        return
    st.subheader("Results")
    tasks = {t["report_id"]: t for t in own["clinic"].get("/tasks", headers=KEY).json()}
    for result in own["results"]:
        task = tasks.get(result["report_id"])
        with st.container(border=True):
            if task:
                st.markdown(f"**Follow-up needed:** {task['action']}")
                st.caption(f"Invented patient {task['patient_id']} · {task['status']}")
            elif result["outcome"] == "no follow-up":
                st.markdown("**This report doesn't ask for follow-up**")
                st.caption("This is not medical advice. The patient may still need care.")
            else:
                st.markdown("**Sent to a person**")
                st.text(result["detail"])
            show_text(result["text"], result["evidence"])
            with st.expander("What the agent did"):
                for step in result["steps"]:
                    st.text(step)
            if task and task["status"] == "waiting for approval":
                approval_buttons(own["clinic"], task, "own")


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
st.info("The example tabs use invented reports with pre-written AI answers. "
        "**Try your own** uses the live AI. All patients are invented.")

to_approve, own, person, nothing, done, results = st.tabs([
    f"To approve ({len(waiting)})", "Try your own", f"Needs a person ({len(needs_person)})",
    f"Nothing requested ({len(no_follow_up)})", f"Decided ({len(decided)})", "Test results"])

with to_approve:
    if not waiting:
        st.success("Nothing is waiting for approval.")
    for task in waiting:
        patient = names[task["patient_id"]]
        with st.container(border=True):
            st.subheader(task["action"])
            st.caption(f"{patient['name']}, born {patient['born']} · {patient['patient_id']} · Report {task['report_id']}")
            show_text(REPORT_BY_ID[task["report_id"]]["text"], task["evidence"])
            approval_buttons(st.session_state.clinic, task, "demo")

with person:
    st.write("The agent stopped on these reports instead of guessing.")
    for report, reason in needs_person:
        with st.container(border=True):
            st.markdown(f"**Report {report['id']}**")
            st.warning(reason)
            show_text(report["text"])
            if "quote" in reason:
                st.caption(f"The AI's quote was: \"{report['evidence']}\"")

with nothing:
    st.write("These reports don't ask for another check, even if they mention a finding. "
             "That doesn't mean the patient is healthy.")
    for report in no_follow_up:
        with st.container(border=True):
            st.markdown(f"**Report {report['id']}**")
            show_text(report["text"])

with done:
    if not decided:
        st.write("Approve or reject a task to see it here.")
    for task in decided:
        st.markdown(f"**{task['status'].capitalize()}:** {task['action']} ({names[task['patient_id']]['name']})")
    st.button("Start the demo again", on_click=reset)

with own:
    own_reports_tab()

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
