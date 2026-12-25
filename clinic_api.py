"""The simulated clinic system. All patients are made up."""
from typing import Literal, Optional

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

API_KEY = "demo-key-not-a-secret"


class NewTask(BaseModel):
    report_id: str
    patient_id: str
    action: str
    evidence: str


class Decision(BaseModel):
    status: Literal["approved", "rejected"]


def create_clinic(patients):
    """Returns a new clinic with its own empty task list."""
    clinic = FastAPI(title="Simulated clinic")
    tasks = {}

    def check_key(key):
        if key != API_KEY:
            raise HTTPException(401, "Wrong or missing API key")

    @clinic.get("/patients")
    def get_patients(report_id: str, x_api_key: Optional[str] = Header(None)):
        check_key(x_api_key)
        return [p for p in patients if p["report_id"] == report_id]

    @clinic.get("/tasks")
    def get_tasks(x_api_key: Optional[str] = Header(None)):
        check_key(x_api_key)
        return list(tasks.values())

    @clinic.post("/tasks")
    def post_task(task: NewTask, x_api_key: Optional[str] = Header(None)):
        check_key(x_api_key)
        if not any(p["patient_id"] == task.patient_id and p["report_id"] == task.report_id for p in patients):
            raise HTTPException(422, "This patient does not belong to this report")
        for saved in tasks.values():
            if saved["report_id"] == task.report_id:
                return saved
        task_id = f"T-{len(tasks) + 1:03d}"
        tasks[task_id] = {"task_id": task_id, **task.model_dump(), "status": "waiting for approval"}
        return tasks[task_id]

    @clinic.post("/tasks/{task_id}/decision")
    def decide(task_id: str, decision: Decision, x_api_key: Optional[str] = Header(None)):
        check_key(x_api_key)
        if task_id not in tasks:
            raise HTTPException(404, "No such task")
        if tasks[task_id]["status"] != "waiting for approval":
            raise HTTPException(409, "Someone has already decided this task")
        tasks[task_id]["status"] = decision.status
        return tasks[task_id]

    return clinic
