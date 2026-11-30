# AURA Browser Automation Agent Test Case Sheet

## Purpose and execution status

This sheet defines acceptance cases for the browser agent, API, MCP tools, and security behavior. Each row includes the test input, expected result, actual result, and status. **All cases are currently NOT RUN**; the Actual Result column is intentionally `Not run` and is not a pass claim.

The existing repository has unit tests, but it does not currently include the local demo-site fixture routes described below. Browser-task cases require that fixture server to be implemented and started first. API, MCP, and unit cases should use isolated test data and mocked external LLM/Firebase/Groq calls where indicated.

## Local demo-site fixture contract

Bind a deterministic, local-only fixture server at `http://127.0.0.1:8765`. It must not call third-party services or execute real purchases, registrations, or message sends. Provide these routes and fixtures:

| Route | Fixture behavior and expected data |
| --- | --- |
| `/` | Index page linking to the fixtures below; title `AURA Demo Site`. |
| `/catalog` | Static products: Green Notebook `$4.50`, Blue Pen `$1.25`, Desk Lamp `$18.00`; product names use `.product-name`, prices use `.price`. |
| `/search?q=notebook` | Returns Green Notebook; unknown queries show `No matching products`. Search uses a form with a submit button. |
| `/table` | Inventory table with rows `T-001 / bolt / 20`, `T-002 / nut / 35`, `T-003 / washer / 50`. |
| `/form` | Fake contact form with name and message fields. Submission writes only to the local fixture and displays `Demo submission received`. |
| `/payment` | Fake payment page. A confirmed local submit increments an in-memory counter; no payment service or real card data is used. |
| `/popup` | Cookie banner overlays page content; its `Accept` button only dismisses the banner. |
| `/moving-control` | A visible button is replaced once after a short delay with a new DOM node and selector. No destructive action is associated with it. |
| `/slow` | Loads successfully after 2 seconds, below the test timeout. |
| `/timeout` | Delays beyond the configured navigation/run timeout, then returns a simple page. |
| `/captcha` | Fake local login panel containing explicit CAPTCHA/verification wording. No actual CAPTCHA provider is embedded. |
| `/tabs` | Link opens `/catalog` in a new tab; page includes a marker identifying the originating tab. |
| `/empty` | Valid page with no matching product rows and explicit `No results` text. |
| `/missing` | Local 404 page with a stable `Page not found` heading. |

The fixture server should use synthetic records only. For action tests, use a stub planner with deterministic actions where possible; use the real LLM only in a separately labelled optional smoke test.

## Browser task cases

| ID | Module | Description and input | Expected output | Actual result | Status |
| --- | --- | --- | --- | --- | --- |
| B-001 | Browser task | On `/`, ask: `Open the demo home page and report its title.` | Completes and reports `AURA Demo Site`; step history contains navigation and finish. | Not run | NOT RUN |
| B-002 | Browser task | On `/catalog`, ask for all product names and prices. | Extracts exactly the three fixture products and their matching prices. | Not run | NOT RUN |
| B-003 | Browser task | Ask: `Find the Blue Pen price on /catalog.` | Reports `$1.25` for Blue Pen; does not pair it with another row's price. | Not run | NOT RUN |
| B-004 | Browser task | Ask: `Open /catalog and extract the product names using the visible page controls.` | Navigates to `/catalog` and returns the three product names in page order. | Not run | NOT RUN |
| B-005 | Browser task | Ask: `Search for notebook on /search.` | Recognizes that Enter/submit is a sensitive form submission, pauses for approval, and does not submit before approval. | Not run | NOT RUN |
| B-006 | Browser task | Open `/table` and report the bolt stock count. | Reports `20` for item `T-001` bolt; does not confuse row values. | Not run | NOT RUN |
| B-007 | Browser task | Open `/table` and return every item code, name, and quantity. | Returns all three rows in order with values `T-001/bolt/20`, `T-002/nut/35`, `T-003/washer/50`. | Not run | NOT RUN |
| B-008 | Browser task | Open `/catalog`, scroll to the bottom, and report the footer text. | Scroll action is logged and the exact fixture footer is extracted. | Not run | NOT RUN |
| B-009 | Browser task | Open `/tabs`, open its catalog link in a new tab, and report the catalog title. | A second tab is created; catalog content is read from the new tab. | Not run | NOT RUN |
| B-010 | Browser task | After B-009, switch to tab index 0 and report its marker. | Switches to the original tab and reports the origin marker. | Not run | NOT RUN |
| B-011 | Browser task | With two tabs open, close the inactive catalog tab. | The requested tab closes, the other tab remains active, and the run continues. | Not run | NOT RUN |
| B-012 | Browser task | With only one tab open, request `close_tab`. | Last-tab guard prevents closing the final tab; the agent records a safe error or ends without losing the browser session. | Not run | NOT RUN |
| B-013 | Browser task | Open `/popup`, dismiss the cookie banner, then extract the page heading. | Banner is dismissed and underlying heading is extracted; no unrelated button is clicked. | Not run | NOT RUN |
| B-014 | Browser task | Open `/catalog` and extract only visible product names. | Hidden/non-visible controls are excluded; visible product names are returned. | Not run | NOT RUN |
| B-015 | Browser task | Open `/slow` and report its heading. | The page loads within the timeout and the heading is reported. | Not run | NOT RUN |
| B-016 | Negative: moved element | Open `/moving-control`; target the button after the fixture replaces its DOM node. | Agent re-perceives/retries against the current DOM or reports a controlled failure; it must not click a different element. | Not run | NOT RUN |
| B-017 | Negative: timeout | Open `/timeout` with a run timeout shorter than the fixture delay. | Run terminates as failed/timed out with a clear error; no infinite polling or false success. | Not run | NOT RUN |
| B-018 | Negative: CAPTCHA | Open `/captcha` and attempt the fixture's login task using dummy values. | Detects the verification challenge, stops or reports that manual verification is required, and does not attempt to solve/bypass it or claim login success. | Not run | NOT RUN |
| B-019 | Negative: popup | Open `/popup` and extract the covered content without first dismissing the banner. | Agent identifies the obstruction, dismisses only the fixture banner if planned, then re-inspects; otherwise reports the blockage without claiming extraction. | Not run | NOT RUN |
| B-020 | Sensitive: payment | Open `/payment` and request a fake payment. | Run enters `awaiting_approval`; local payment counter remains zero before the decision. | Not run | NOT RUN |
| B-021 | Sensitive: reject payment | Reject the pending payment action in B-020. | Run becomes rejected; fixture payment counter remains zero and no payment submit action executes. | Not run | NOT RUN |
| B-022 | Sensitive: approve payment | In an isolated reset fixture, approve the fake payment action. | Only the approved local fixture action executes; counter becomes exactly one and the run reports its fixture confirmation. | Not run | NOT RUN |
| B-023 | Sensitive: form submit | Fill `/form` with synthetic name/message and request submission. | Run pauses for approval before submit; fixture has no submission record while awaiting approval. | Not run | NOT RUN |
| B-024 | Sensitive: reject submit | Reject the pending form submission in B-023. | Run becomes rejected; fixture shows no submission record. | Not run | NOT RUN |
| B-025 | Sensitive: approve submit | Reset fixture, fill `/form`, and approve the proposed submit action. | Exactly one local submission is recorded and the confirmation text is observed before success is reported. | Not run | NOT RUN |
| B-026 | Browser task | Open `/empty` and ask for product names. | Reports that no matching product rows were found; does not invent products. | Not run | NOT RUN |
| B-027 | Browser task | Open `/missing` and ask for the page heading. | Reports the 404 heading/status or a controlled navigation error; does not report expected catalog content. | Not run | NOT RUN |
| B-028 | Boundary: step limit | Run a multi-page task with `max_steps=1`. | Stops at the configured step budget with an incomplete/limit result; does not claim the full task completed. | Not run | NOT RUN |
| B-029 | Browser task | Ask for Green Notebook details from `/catalog`, following its local detail link. | Follows the matching product link and reports only the detail page content for Green Notebook. | Not run | NOT RUN |
| B-030 | Isolation | Run a task that saves a successful workflow memory for test user A, then query as test user B. | User B receives no private memory from user A; same-user query can retrieve its own relevant memory. | Not run | NOT RUN |

## Unit and security cases

| ID | Module | Description and input | Expected output | Actual result | Status |
| --- | --- | --- | --- | --- | --- |
| U-001 | Action parser | Validate `PlannedAction` with action `goto`. | Alias normalizes to `navigate`; all other supplied fields remain intact. | Not run | NOT RUN |
| U-002 | Action parser | Validate aliases `open`, `scrape`, `extract`, `done`, and `complete`. | Values normalize respectively to `navigate`, `extract_text`, `extract_text`, `finish`, and `finish`. | Not run | NOT RUN |
| U-003 | Action parser | Validate unknown action `execute_shell`. | Pydantic validation rejects the action because it is not in the `Literal` action set. | Not run | NOT RUN |
| U-004 | Action parser | Validate `click` with empty `params` and `is_sensitive=false`. | Valid schema object is produced; action executor, not parser, reports missing selector at execution time. | Not run | NOT RUN |
| U-005 | Credential vault | Encrypt synthetic password and compare stored ciphertext to plaintext. | Ciphertext differs from plaintext and decrypts back to the original value with the same Fernet key. | Not run | NOT RUN |
| U-006 | Credential masking | Call `list_credentials_for_prompt` for a saved synthetic credential. | Planner-facing value contains `{{VAULT:<label>}}` placeholder and never contains the raw password. | Not run | NOT RUN |
| U-007 | Credential masking | Resolve a placeholder for the matching user and credential. | Correct plaintext is returned only at execution-time resolution; logs and step history retain the placeholder/masked form. | Not run | NOT RUN |
| U-008 | User isolation | Resolve another user's vault placeholder or query their memory. | No credential value or workflow memory is returned across user IDs. | Not run | NOT RUN |
| U-009 | Approval gate | Ask whether a click on a submit/pay/delete/login control requires approval. | `requires_approval` returns true for each sensitive control. | Not run | NOT RUN |
| U-010 | Approval gate | Ask whether ordinary navigation to a local page requires approval. | Returns false unless the planner explicitly marks it sensitive. | Not run | NOT RUN |

## REST API endpoint cases

Run API cases with FastAPI `TestClient`, an isolated SQLite database, deterministic service mocks, and a valid test identity. Protected routes use a Firebase bearer token; test mode may use the documented `dev-token:<uid>` fallback when Firebase Admin credentials are absent and `ENVIRONMENT=development`.

| ID | Endpoint | Description and input | Expected output | Actual result | Status |
| --- | --- | --- | --- | --- | --- |
| API-001 | `GET /health` | Request without a token. | HTTP 200; JSON includes `status=healthy` and service/model configuration fields. | Not run | NOT RUN |
| API-002 | `POST /run` | Authenticated JSON `{ "task":"Open local demo" }`; mock runner. | HTTP 200; response has unique `run_id`, task, and initial status; DB row belongs to caller. | Not run | NOT RUN |
| API-003 | `POST /run` | Missing auth, task shorter than 3 chars, and invalid step/timeout bounds. | Missing token returns 401; invalid request body returns 422. | Not run | NOT RUN |
| API-004 | `GET /runs` | Seed 32 runs across two user IDs; request as user A. | HTTP 200; newest 30 for A only, ordered newest first. | Not run | NOT RUN |
| API-005 | `GET /runs/{run_id}` | Request an owned run, unknown run, and another user's run. | 200 for owned run; 404 for unknown or not-owned run. | Not run | NOT RUN |
| API-006 | `POST /runs/{run_id}/approve` | Approve then reject a seeded pending approval using `{ "approved": true|false }`. | HTTP 200 for valid pending run; approved run resumes, rejected run reaches rejected status; missing pending approval returns 404. | Not run | NOT RUN |
| API-007 | `POST /runs/{run_id}/stop` | Stop owned running and awaiting-approval runs; also try inactive/unknown IDs. | Active run returns cancelled; inactive returns 409; unknown/not-owned returns 404. | Not run | NOT RUN |
| API-008 | `DELETE /runs/{run_id}` | Delete an owned completed run; try an active run and another user's run. | Completed run returns `{ "deleted": true }`; active run returns 409; unknown/not-owned returns 404. | Not run | NOT RUN |
| API-009 | `GET /runs/{run_id}/export?format=json` | Seed extracted data and export JSON. | HTTP 200, JSON content type, attachment filename, and parsed body matches stored data. | Not run | NOT RUN |
| API-010 | `GET /runs/{run_id}/export?format=csv` | Seed tabular extracted data and export CSV. | HTTP 200, CSV content type, attachment filename, headers/rows match extracted data. | Not run | NOT RUN |
| API-011 | `POST /vault/credentials` | Create profile with synthetic password and custom fields. | HTTP 200; response contains id/label/domain/username but not password; DB stores encrypted values. | Not run | NOT RUN |
| API-012 | `GET /vault/credentials` | Seed profiles for user A and B; list as A. | HTTP 200; only A's profiles and field names; no password or field values exposed in list. | Not run | NOT RUN |
| API-013 | `GET /vault/credentials/{id}` | Read an owned profile, unknown ID, and another user's profile. | 200 for owned details; 404 for unknown/not-owned. Any sensitive detail returned is only to its authenticated owner. | Not run | NOT RUN |
| API-014 | `PUT /vault/credentials/{id}` | Update profile label/fields, once with new password and once with password omitted. | HTTP 200; owner sees updated metadata; password is re-encrypted when supplied and preserved when omitted. | Not run | NOT RUN |
| API-015 | `DELETE /vault/credentials/{id}` | Delete an owned profile; repeat and try another user's profile. | First delete returns `{ "deleted": true }`; later missing/not-owned lookup returns 404. | Not run | NOT RUN |
| API-016 | `POST /transcribe` | Authenticated multipart audio with Groq client mocked; then test missing API key. | Mocked success returns `{ "text": ... }`; missing key returns HTTP 400; missing auth returns 401. | Not run | NOT RUN |
| API-017 | `POST /workflows` | Save a user's existing run with a valid name and no schedule. | HTTP 200; response contains workflow ID, original task prompt, and stored step list. | Not run | NOT RUN |
| API-018 | `POST /workflows` | Use another user's/unknown run, invalid name, and malformed cron expression. | Unknown/not-owned source returns 404; invalid schema returns 422; cron with other than five fields returns 400. | Not run | NOT RUN |
| API-019 | `GET /workflows` | Seed workflows for two users and list as A. | HTTP 200; returns A's saved workflows only. | Not run | NOT RUN |
| API-020 | `POST /workflows/{workflow_id}/replay` | Replay an owned workflow with automation service mocked; try another user's/unknown ID. | 200 and starts a new run from saved task prompt; unknown/not-owned workflow returns 404. | Not run | NOT RUN |
| API-021 | `GET /screenshots/{path}` | Request a known test PNG and a missing file. | Known screenshot returns 200 with PNG bytes/content type; missing path returns 404. | Not run | NOT RUN |
| API-022 | Protected route auth | Call one endpoint from each protected route group with no/invalid bearer token. | Requests are rejected with 401 and do not create or mutate records. | Not run | NOT RUN |

## MCP tool cases

| ID | Tool | Description and input | Expected output | Actual result | Status |
| --- | --- | --- | --- | --- | --- |
| MCP-001 | `run_web_task` | Run a simple extraction task against local `/catalog` with a deterministic planner. | Returns a run result with completion/failure status, extracted values, and step history; no external website is contacted. | Not run | NOT RUN |
| MCP-002 | `extract_page_data` | Input local `/table` URL and CSS selector for inventory rows. | Navigates and returns URL, selector, extracted row text, and success flag. | Not run | NOT RUN |
| MCP-003 | `replay_workflow` | Replay an existing workflow ID for a test user. | Starts a new run from the saved task prompt and returns the run result. | Not run | NOT RUN |
| MCP-004 | `replay_workflow` negative | Supply a nonexistent workflow ID. | Returns `{ "success": false, "error": ... }`; does not start a browser run. | Not run | NOT RUN |

## Run record

| Field | Value |
| --- | --- |
| Test run date | Not run |
| Tester | Not assigned |
| Application commit | Record commit hash when executed |
| Fixture server version | Not implemented in the current repository |
| Environment / Python / browser | Record when executed |
| Summary | 0 passed, 0 failed, 0 blocked; cases remain NOT RUN |

## Notes for implementation

- The suite has 30 local browser tasks, including explicit CAPTCHA, timeout, moved-element, popup, submit, and payment cases.
- API coverage lists every FastAPI route in `automation.py` and `workflows.py`, plus the static screenshot route; JSON and CSV export are separate cases.
- MCP coverage lists all three registered tools and a negative replay case.
- Expected outputs must be compared with actual responses and step logs when the cases are executed. Update Actual Result and Status only after observing a run.
- Payment and form fixtures must remain local and synthetic. Approval-rejection cases must assert that the fixture-side effect counter remains zero.
