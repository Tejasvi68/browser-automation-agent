# AURA Browser Automation Agent — Verified Test Cases

## Scope and evidence

This sheet records only observed successful runs. It removes the earlier speculative demo-site matrix; those routes were not implemented. Workflow cases below come from completed records in the local `backend/browser_agent.db`. Unit cases were executed with the project's `backend/venv` pytest runner on 2026-11-30.

Saved-run status means the application stored the run as `completed`. The title-and-author result for the Wikipedia case is recorded with its content note so the document does not overstate what the source proves.

## Saved workflow and browser task cases

| ID | Feature | Task performed | Expected result | Observed result | Status |
|---|---|---|---|---|---|
| SW-001 | Saved workflow — Books to Scrape | Open `books.toscrape.com` and extract the first book title. | Return the page's first book title. | Completed run extracted `A Light in the Attic`; matching saved workflow `Scrape Top Book` has completed run records. | PASS |
| SW-002 | Saved workflow — page title | Open `the-internet.herokuapp.com` and report the page title. | Report the page's actual document title. | Completed run returned `The Internet`. | PASS |
| SW-003 | Wikipedia extraction | Open [Wikipedia's List of self-help books](https://en.wikipedia.org/wiki/List_of_self-help_books) and return the first five listed book titles and authors. | Return five title-author pairs from the list, with a source link. The page is a list of notable books; it does not provide ratings, so the result must not be described as a rating ranking. | Completed run returned five pairs: Enchiridone of Epictetus — Epictetus; Meditations — Marcus Aurelius; As a Man Thinketh — James Allen; The Master Key System — Charles F. Haanel; How to Win Friends and Influence People — Dale Carnegie. The first title is misspelled in the final response; the extracted page text has `Enchiridion`. | PASS WITH NOTE — task completed and five pairs returned; first-title spelling needs correction. |

## Saved Workflows screen — screenshot review cases

The following cases document the supplied screenshot of the Saved Workflows page (`localhost:5173`). They record visible UI evidence only; they are not claims that the workflows were replayed or that the page was independently re-run during this update.

| ID | Feature | Screenshot check | Expected result | Observed result | Status |
|---|---|---|---|---|---|
| UI-SW-001 | Saved workflow — Top 5 Hacker News | Inspect the card for the Hacker News task. | Show the saved workflow name, prompt to extract the top five front-page story titles and scores and summarize trends, and a Replay Workflow button. | The `Top 5 Hacker News` card shows that prompt and a Replay Workflow button. The sidebar count is 7 and the page uses a two-column grid at the captured desktop width. | SCREENSHOT OBSERVED |
| UI-SW-002 | Saved workflow — Gen-T AI About us page | Inspect the Gen-T AI card. | Show the saved workflow name, prompt to log in using the Gen-T AI credential vault and show the About Us page content, and a Replay Workflow button. | The `Gen-T AI About us page` card shows that task prompt and a Replay Workflow button. | SCREENSHOT OBSERVED |
| UI-SW-003 | Saved workflow — Portfolio From submit | Inspect the portfolio contact-form card. | Show the saved workflow name, prompt to fill and submit the portfolio contact form using saved personal details, and a Replay Workflow button. | The `Portfolio From submit` card shows a contact-form submission prompt and a Replay Workflow button. Personal details are omitted from this report. | SCREENSHOT OBSERVED |
| UI-SW-004 | Saved workflow — page title | Inspect the page-title card. | Show the saved workflow name, prompt to open `the-internet.herokuapp.com` and report its page title, and a Replay Workflow button. | The `1. page title` card shows that prompt and a Replay Workflow button. | SCREENSHOT OBSERVED |
| UI-SW-005 | Saved workflow — checkbox | Inspect the checkbox card. | Show the saved workflow name, prompt to report checkbox states without changing them, and a Replay Workflow button. | The `checkbox` card shows that prompt and a Replay Workflow button. | SCREENSHOT OBSERVED |
| UI-SW-006 | Saved workflow — Voice search amazon | Inspect the Amazon search card. | Show the saved workflow name, prompt to find laptops under ₹1 lakh on Amazon, and a Replay Workflow button. | The `Voice search amazon` card shows that prompt and a Replay Workflow button. | SCREENSHOT OBSERVED |
| UI-SW-007 | Saved workflow — flipkart headphones | Inspect the Flipkart headphones card. | Show the saved workflow name, prompt to suggest headphones under ₹5,000 on Flipkart, and a Replay Workflow button. | The `flipkart headphones` card shows that prompt and a Replay Workflow button. Saved Workflows is selected in the sidebar, where Credential Vault shows count 4. | SCREENSHOT OBSERVED |

## Unit and security cases

| ID | Feature | Input / action | Expected result | Observed result | Status |
|---|---|---|---|---|---|
| UT-001 | Credential vault encryption and masking | Store a synthetic password with a Fernet key; inspect planner-facing credentials; resolve the vault placeholder. | Stored secret is encrypted, planner prompt contains only `{{VAULT:label}}`, and authorized resolution returns the original secret. | `tests/test_security_module.py`: encryption/masking test passed. The module run reported `2 passed`. | PASS |
| UT-002 | Human approval gate | Check navigation, submit, vault entry, and payment actions. | Ordinary navigation does not require approval; sensitive actions do. | `tests/test_security_module.py`: approval-gate test passed. The module run reported `2 passed`. | PASS |
| UT-003 | Workflow memory and user isolation | Save and retrieve a successful workflow; query from a different user. | Matching workflow is retrieved for its owner and is not exposed to another user. | `tests/test_memory_module.py`: storage, retrieval, and isolation test passed (`1 passed`). | PASS |

## Execution note

- The local full-suite run on 2026-11-30 reported `5 passed, 5 failed`. The failures include Playwright browser setup and a local API authentication configuration issue. This report therefore lists only the successful cases above; it does not claim the full repository suite passed.
- A task marked completed in the application is not automatically proof that every returned fact is correct. The Wikipedia case's spelling note is retained above.
- No payment, real form submission, or other external side effect is included in these verified cases.
