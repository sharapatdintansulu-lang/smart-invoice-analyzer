# Decisions

## 1. VAT rate depends on document date
The proposal said 12%. Kazakhstan raised the standard VAT rate to 16% from 1 January 2026.
We made check_vat choose the rate by document_date (16% from 2026-01-01, 12% before)
instead of hardcoding one value. Reduced rates (for example, medical goods) are not handled yet.

## 2. Small tasks for the agent
The first large prompt to Copilot failed with an unknown error. We split the work into
small tasks (models, rules, BIN check, tests), one at a time. This worked better
and made each change easier to review.

## 3. Copilot Free model limits
On the free plan only the "Copilot Fusion" model is available; other models need a paid plan.
All validation and evaluation code was written with Copilot Fusion in agent mode.

## 4. Tolerance of 1 tenge
Totals and VAT are compared with a tolerance of 1 tenge, because real documents
round amounts and a strict comparison would give false errors.

## 5. Evaluation on example data first
The evaluation script was built and tested on example documents before the real
labelled dataset existed. The example results (LLM F1 0.952, baseline F1 0.667)
are not real results; they only show that the script works.

## 6. Agent used the wrong Python
The agent first ran the script with the system Python, which does not have pydantic,
and got ModuleNotFoundError. It switched to .venv\Scripts\python.exe.
We added a rule to AGENTS.md: always run Python and pytest from the .venv.

## 7. Evaluation found a false alarm in check_total (agent mistake)
We added a false alarm check: run all rules on correct gold documents.
It reported 3/3 false alarms, all from check_total.
Cause: the gold files had no line_items, so check_total treated their sum as 0
and compared it with the total. The rule written by the agent did not handle this case.
Fix: check_total now skips the check only when line_items is empty; a regression test was added.
After the fix the false alarm rate is 0/3 and 36 tests pass.

## 8. Tests did not run on a clean machine
In a fresh GitHub Codespace, `pip install -r requirements.txt` failed because the file was missing,
and plain `pytest` failed with ModuleNotFoundError for `validate` and `eval`.
The agent had always run tests with `python -m pytest`, which hides this problem.
Fix: added requirements.txt and pytest.ini (pythonpath = .). Now tests run from a clean machine.