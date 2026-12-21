# Reflection

## Maira: LLM extraction

**What I delegated to the agent.** Copilot (agent mode, Copilot Fusion) wrote the Gemini extractor,
its mocked tests, the batch script with resume, and later the move of test fixtures and the
--pattern option in run_eval.py. I gave small, concrete tasks and checked each result before
pressing Keep.

**Where the agent failed or needed help.**
- It ran Python outside the virtual environment and got "No module named pydantic" several times.
- When a test failed, it fixed the code and reran the tests, which worked well.
- It honestly said when a live check could not be verified (503), instead of pretending it worked.
- Most problems were not in the code but around it: free-tier limits (20 requests per day),
  503 errors at night, models that are listed but return 404, and an old environment variable
  that overrode .env. The agent could not see these problems; I found them by reading the errors.

**What I would do differently.** I would start much earlier and check the API limits before writing
any code. I spent a whole night fighting 503 and 429 errors that I could have avoided by choosing a
model with a higher daily limit from the start. I would also run the extractor on two or three
documents first, and only then on the whole dataset, and always open a new terminal after changing
.env.

**What I think of the tools.** The agent was fast at writing code and tests, and it was good at
fixing its own mistakes when a test failed. But it does not understand the environment around the
code: limits, quotas, which terminal or Python it is using. That part I had to solve myself.
Copilot Free was enough for this project. The real limit was the free tier of the Gemini API, not
the coding agent. I also learned to read the agent's commands before allowing them, and never to
let it print the API key.

## Tansulu: validation rules and evaluation

**What I delegated to the agent.** Copilot wrote the Document model, the five validation rules
(total, VAT, date, duplicate, BIN/IIN check digit), their tests and the evaluation script with
precision, recall, F1, injected errors, system comparison and false alarm rate. I gave the BIN/IIN
check-digit algorithm and the VAT rule (16% from 2026, 12% before) myself in the prompt and checked
the code against them.

**Where the agent failed or needed help.**
- My first big prompt failed with an "unknown error". Splitting the work into small tasks worked.
- The agent ran the script with the system Python instead of the virtual environment.
- The most important case: my false alarm check showed that check_total reported errors on all
  three correct example documents. The rule written by the agent did not handle documents without
  line items. The evaluation caught the agent's bug, and the agent fixed it with a regression test.
- I saved one agent log into the wrong folder and had to remove the duplicate.

**What I would do differently.** I would test the evaluation on real documents earlier instead of
on invented examples, and keep test examples in tests/fixtures from the start, so they never mix
with real data.

**What I think of the tools.** Copilot Free with Copilot Fusion was enough for validation and
evaluation code. It writes tests quickly, but I had to read the rules myself: a passing test only
means the code does what the agent understood, not what the task needs.

## Malika: dataset, labelling, user interface

**What I delegated to the agent.** Copilot wrote the synthetic document generator (44 receipts and
tax invoices in Russian, Kazakh and English, fixed seed, "ОБРАЗЕЦ / SAMPLE" watermark), the
Streamlit app with preview, validation and CSV export, and its helper tests. I collected 16 real
electronic receipts, checked the labels and wrote the README.

**Where the agent failed or needed help.**
- I worked in GitHub Codespaces. On a clean machine the tests did not run: requirements.txt was
  missing and plain pytest could not find the project modules. I found this and fixed it.
- Copilot did not work at first ("unknown error", then "model not available") until Copilot Free
  was activated and the codespace was restarted.
- The PDF preview in the app was blocked in Chrome; the agent changed it to render the first page
  as an image.
- In the generated images the "Amount" column header was cut off at the right edge.
- The agent instructions mentioned only the Windows virtual environment path, so the agent got
  confused in Codespaces; I updated AGENTS.md for Windows, Mac and Codespaces.

**What I would do differently.** I would collect and label real documents earlier and by hand,
instead of relying on AI help for the gold labels under time pressure, and agree with the team on
rules for discounts and VAT before labelling.

**What I think of the tools.** Codespaces was very useful because I did not have to install
anything. The agent is good at boilerplate like a Streamlit page or a generator, but the data
decisions (what counts as a correct answer, how to write discounts) had to be made by people.