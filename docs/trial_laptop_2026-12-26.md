# Laptop practice run, 2026-12-26

**Not a phone result.** These runs check that the trial script works. They used Ubuntu under WSL on the project laptop, 4 threads.
The PASS marks here do not count towards choosing a model size. Rules in the questions are invented.

Produced by `trial/run_trial.sh`, then `python trial/summarise.py trial/results/20261226-062239 trial/results/20261226-063503`.

## 20261226-062239

system: Linux x86_64, threads: 4, MemTotal_kB: 8087928, MemAvailable_kB: 7541528, engine: version: 1.2.0-dev (build 13368, commit 7b923e60a)

| Model | File MB | Answered | First word s (slowest) | Tokens/s (median) | Peak memory MB | Result |
|---|---|---|---|---|---|---|
| 0.8B | 532.5 | 4/4 | 6.4 | 14.7 | 991.3 | PASS |

**0.8B 01_fact:** Based on the rules provided, here is the explanation:

**How many days of annual leave do you get?**
You are entitled to **30 working days** of annual leave. This applies to Grade 9 officers, who fall under the category of Grade 7 or above.

**When does the leave year end?**
The leave year runs from **1 January to 31 December**.

*(Note: While the rules state that leave carried forward must be

**0.8B 02_situation:** Based on the rules provided, you **cannot** use those 14 days of leave next year.

Here is the breakdown of why:

1.  **Current Status:** You are on Grade 8, which means you are entitled to **30 working days** of annual leave. You have used 14 of those days.
2.  **The "Carry Forward" Rule:** Section 4.2 states that leave carried forward must be taken

**0.8B 03_not_covered:** Based on the rules provided, there is no mention of a **housing allowance** for any specific grade or position, including Senior Lecturers.

The rules provided cover:
*   **Annual leave** (30 days for Grade 7+, 21 for Grade 7-).
*   **Carrying forward** of leave.
*   **Casual leave** (up to 7 days).
*   **Sick leave** (medical certificates

**0.8B 04_no_rules_given:** Before going on annual leave, a university staff member should generally follow these steps:

1.  **Check the Leave Policy**: First, review the university's official handbook or website to find the specific rules for annual leave. This includes the duration of the leave, any required notice periods, and any special conditions (like sick leave or maternity leave).
2.  **Confirm with Your Supervisor**: Talk to your department head or HR representative to confirm that the leave request is approved

## 20261226-063503

system: Linux x86_64, threads: 4, MemTotal_kB: 8087928, MemAvailable_kB: 7540308, engine: version: 1.2.0-dev (build 13368, commit 7b923e60a)

| Model | File MB | Answered | First word s (slowest) | Tokens/s (median) | Peak memory MB | Result |
|---|---|---|---|---|---|---|
| 2B | 1280.8 | 4/4 | 10.8 | 7.2 | 2043.1 | PASS |

**2B 01_fact:** You are entitled to **30 working days** of annual leave.

The leave year ends on **31 December**.

**2B 02_situation:** Based on the rules provided, here is the answer to your question:

**No, you cannot use those 14 days of leave next year.**

**Reasoning:**
According to **Section 4.2 (Carrying leave forward)**, leave that is not taken by 31 December is lost. The only exception allows the Head of Department to allow up to 10 working days to be carried forward, but this is strictly for staff who were kept at

**2B 03_not_covered:** The provided rules do not answer your question.

**Reason:** The rules you supplied (Sections 4.1 through 4.5) cover annual leave, carrying forward leave, casual leave, sick leave, and absence without leave. They do not contain any information regarding housing allowances or salaries.

**Answer:** The rules given do not answer the question.

**2B 04_no_rules_given:** Before going on annual leave, a member of staff should generally follow these steps:

1.  **Check the Leave Policy**: Review your specific university's employee handbook or leave policy to understand the rules regarding how much notice is required, whether there are restrictions on certain types of leave (like sick leave or bereavement), and any mandatory training or certification that must be completed first.
2.  **Notify Your Line Manager**: Submit a formal request for leave to your direct
