# Follow-up Desk

An AI agent that reads chest X-ray reports, finds the ones that ask for another check, and drafts a task for hospital staff to approve.

**[Try the live demo](https://followup-desk-rkudaftihcivd8vmfbw2je.streamlit.app/)** (it may take a minute to wake up)

**This is a prototype.** The reports are real and public. The patients and the clinic system are made up. It has never been used in a hospital.

## The problem

Doctors write advice such as "repeat X-ray in 6 weeks" inside long reports. If nobody notices it, nobody books it, and the patient misses the check.

## How it works

1. The AI reads a report and decides whether it asks for follow-up.
2. It quotes the words that ask for it. Code checks that the quote is really in the report.
3. The agent looks up the patient through a simulated clinic API.
4. If exactly one patient matches, it drafts a task. If not, it hands over to a person.
5. A person approves or rejects every task. The agent cannot approve anything.

It doesn't read X-ray images, diagnose anyone or contact patients.

**Built with:** Databricks Free Edition, SQL, Python, Llama 3.3 70B, FastAPI, Streamlit

## Built on Databricks

- **Unity Catalog** stores the raw file, tables, AI answers and logs
- **SQL and Spark** clean the reports
- **ai_query** runs Llama 3.3 on hundreds of reports
- **Model Serving** powers the agent's tool calls

## The approval screen

`streamlit_app.py` is where staff approve or reject tasks. It has two parts:

- **Example tabs** use invented reports with pre-written AI answers, so they always work.
- **Try your own** takes a pasted report or a CSV, cleans it, and runs the live agent on it. Each report gets an invented patient. It needs a column called `report_text`, or columns called `findings` and `impression`.

The live part needs `DATABRICKS_HOST` and `DATABRICKS_TOKEN` in Streamlit's secrets. They are never stored in this repository. The app limits how many reports it reads, to protect the free AI quota.

To run it on your own computer:

```
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Results

I labelled 100 reports using written rules: 30 to improve the prompt and 70 kept hidden for the test.

**Test 1: 70 hidden reports**

| Method | Found | Missed | Wrong flags | Precision |
|---|---|---|---|---|
| Keyword search | 26 of 26 | 0 | 2 | 93% |
| AI, prompt 2 | 26 of 26 | 0 | 3 | 90% |

The AI did not beat keyword search here. Finding 26 of 26 means the true recall is probably between 87% and 100%.

This test favours keyword search, because I also used the keyword list to choose 40 of the 100 reports. So I looked at reports that contain none of the keywords.

**Test 2: 400 new reports that keyword search ignores**

The AI flagged 35. Of these, 19 really asked for follow-up and 16 did not. It found requests that the keywords missed, but almost half its flags were wrong.

The wrong flags had one cause. The AI reacted to worrying words, such as "concerning for infection", even when the report asked for nothing. I rewrote the prompt so that it looks for the request first.

**Test 3: 300 more new reports, old prompt against new prompt**

| Prompt | Real requests found | Wrong flags | Precision |
|---|---|---|---|
| Prompt 2 | 13 | 13 | 50% |
| Prompt 3 | 13 | 1 | 93% |

The agent uses prompt 3.

## What went wrong, and what I changed

| What happened | Cause | Fix |
|---|---|---|
| The AI flagged "clinical correlation recommended" | The prompt didn't explain our definition of follow-up | Added the labelling rules to the prompt |
| The AI flagged serious findings that asked for nothing | It reacted to worrying words | The new prompt looks for the request first |
| The first cleaning code deleted letters from words, while row counts still looked right | The pattern for spaces was read as a list of letters | Fixed the pattern and added a check that compares the words before and after |
| The agent froze for more than 10 minutes | Not confirmed. The AI service or the notebook connection stopped replying, and the code had no time limit for the AI | Added a time limit. The report now goes to a person |
| The live app was refused by Databricks | Its access token could only read, not ask the model questions | Changed the token to allow model queries, and nothing else |
| The agent drafted "Arrange a CT" when the report said "if no older films are available" | The instructions didn't say to keep conditions | Told the agent to keep every condition and time |
| The screen said "No follow-up needed" for a serious finding | The report asked for nothing, but the wording sounded like medical advice | It now says "This report doesn't ask for follow-up" |

I also broke the clinic system on purpose:

| Test | Result |
|---|---|
| The clinic saves a task, but its reply is lost | The agent tries again, and there is still only one task |
| Two patients match one report | Sent to a person |
| No patient matches | Sent to a person |
| The patient lookup is slow | The agent tries again and carries on |
| The same report is handled twice | The agent gets the existing task back, not a second one |

## Limits

- I am not a doctor. I labelled the 100 reports myself, and an AI assistant helped with a few unclear ones and checked them against my rules.
- For Tests 2 and 3, an AI assistant suggested the answers and I reviewed them. The same assistant wrote prompt 3, so Test 3 is weaker evidence than Test 1.
- Tests 2 and 3 only count reports that were flagged. They can't show everything that was missed.
- The labelled reports include extra follow-up cases on purpose. In the full dataset, only about 3 in 100 reports have clear follow-up wording.
- A longer keyword list would find some of the requests in Test 2.
- Some words in the reports are hidden as `XXXX`, so a few labels are guesses.
- The clinic API runs inside the notebook and the demo app, not on a separate server.

## Run it

1. Create a [Databricks Free Edition](https://www.databricks.com/learn/free-edition) account and import the three notebooks.
2. Download `indiana_reports.csv` from [Kaggle](https://www.kaggle.com/datasets/raddar/chest-xrays-indiana-university).
3. Run `01_load_reports`. It creates the folder for the CSV and tells you when to upload it.
4. Label the 100 reports in the `label_sample` table. Save them as `labels_to_fill.xlsx`, in a sheet called `Labels` with the columns `row_number`, `uid` and `follow_up`.
5. Run `02_test_the_ai`, then `03_agent`.

The reports and labels are not in this repository, because the dataset's licence doesn't allow sharing changed copies.

## Next steps

- Ask a doctor or medical student to check the labels.
- Save tasks and decisions permanently. The app forgets them when the page is reloaded.
- Move the clinic API to its own server.

I built this with help from an AI assistant, which wrote much of the code. I ran the tests, labelled the reports and made the final decisions.
