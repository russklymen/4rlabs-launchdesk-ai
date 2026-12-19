# LaunchDesk • 4R Labs

A hotel support application for implementation and customer success teams. It retrieves procedures, cites evidence, checks sample orders and queues uncertain requests for staff review.

## Start here

Open LaunchDesk_Demo.html for a browser-only demo. Ask about ORD-1001 in Palm House, switch to Marina Hotel and inspect the separate history. The two sample roles illustrate permissions. The site does not create real accounts.

For the full app, extract everything and launch Start_Windows.cmd with Python 3.12. Choose **Register**, enter a username and a password of at least 12 characters, and name your first workspace. See [deployment instructions](DEPLOY.md) for containers and GitHub.

## Phases 5 and 6 • Workspace administration and delivery

| Action | Administrator | Agent |
|---|---|---|
| Search, chat, review, resolve and view insights | Yes | Yes |
| Upload and remove PDFs | Yes | No |
| Invite and remove agents, view activity | Yes | No |
| Use hosted models | Only when allowlisted by server operator | No |

1. In Workspace select Invite agent. Give the single-use code to the intended agent privately. It expires after 24 hours. No email is sent.
2. In a different browser profile, register using the invitation instead of a new workspace name. Existing users enter the code under Workspace. Own workspaces grant administrator rights only there.
3. Create a second workspace. Switch between them and verify that uploads, history, feedback and tickets remain separate. Members share conversations within each workspace. Administrators can inspect the last 100 local activity records. Removing an agent also revokes unused invitations for that workspace.
4. For a portfolio walkthrough, show a citation, an uncertain question, an agent resolution and then a second property with an independent queue. Discuss why the retrieval benchmark below did not justify changing the default.

The server verifies a session and membership for each workspace request. The account directory stores salted scrypt password verifiers, hashed invitations and hashed session identifiers. Each workspace has a separate SQLite database and vector index. The server ignores old single-user databases. Start with a fresh folder and keep a backup of the original if needed. This is a portfolio application with synthetic data. See DEPLOY.md for operating limits.

## Phase 4 • Conversations and streaming replies

Start with **LaunchDesk_Demo.html** for an offline walkthrough, or extract the entire ZIP and double-click **Start_Windows.cmd** with Python 3.12 installed. Use fictional data.

1. Select **Check ORD-1001**. Ask “When does it renew?” Expect 2027-01-15.
2. Select **New chat**, type “Check ORD-1002”, then ask “Is it active?” Expect paused. Switch back to the first conversation and ask “Which plan is it?” Expect Pro.
3. Ask “Who gives UAT signoff?” Select **Show me the source** to see handbook section 36. Ask “What must pass first?” The original procedure requires all critical tests to pass.
4. Try “I need a refund”. Open Review to resolve it locally. Staff requests interrupt automatic follow-ups. No customer receives a message.

### What is remembered

The server stores turns in SQLite and lists the latest 500 events plus outstanding reviews. A new conversation appears after its first saved turn. The offline demo uses local browser storage when available. File and private browsing settings can limit persistence. Clear demo removes offline conversations and review history for this storage location. Use one tab at a time.

The resolver checks the most recent turn of the selected chat. It understands specific order details, source or passage requests and UAT signoff follow-ups. See assets/followups.json for supported phrases. Repeated follow-ups reuse the same order or source. Deleted PDF passages cannot be recalled through this resolver. Other requests run a fresh search. Compare all three is independent of chat history. Conversations organize a single local user's work and provide no access control.

### What streams

The browser uses POST /api/stream with the current question, thread ID, source scope, retrieval method, manual review flag and optional provider. The server sends newline-delimited JSON with status, delta, optional reset and done frames. A completed event is stored before done. If interrupted, reload to check history before retrying.

- The offline demo progressively displays a local answer. Local Python search and Ollama send chunks after selection. No hosted credentials are needed.
- With a configured OpenAI or Claude account, the Python app reads live provider events. Provisional text must match the start of an original sentence. A completed response must equal one whole source sentence. Incomplete or invalid output is cleared and replaced with a review message. Always check the citation for relevance. The older /api/chat endpoint remains available for non-streaming clients.
- Only the current question and matching built-in evidence go to the hosted model after confirmation. Recognized contextual replies are resolved locally. Conversation history is never appended to the provider prompt.

### Verification

Run the commands below from the project folder after installing requirements. Node 22 or later is recommended. The HTTP test uses a temporary local server. The provider tests use simulated event streams. Browser logic is tested in Node with a simulated DOM. A live paid provider, visual browser rendering, Windows, Docker and hosted CI were not tested in this release.

~~~sh
python -m unittest discover -s tests -v
python tests/network_check.py
python evaluate.py
python compare.py
python build_demo.py
node tests/demo.js
node tests/compare.js
node tests/selector.js
node tests/conversation.js
~~~

## Phase 3 • Compare retrieval methods

Open **LaunchDesk_Demo.html** and click **Try a comparison**. The example “The same bill appeared twice” ranks section 34 first with keyword search. Hybrid search finds section 2, Duplicate checks. Both still request staff review. Compare again with “Which revenue center should the bar send sales to?” Keyword search ranks the expected section 1 first and hybrid misses it.

Use **Compare all three** on your own question to preview matches without recording a ticket or using a hosted provider. **Send** uses the selected retrieval method, logs the request and runs the normal support workflow. Try “Who gives UAT signoff?” and inspect Source 1. The standalone demo saves history where browser storage is available. For uploaded PDFs and persistent data, follow the Windows steps below. Extract into a fresh directory. If migrating local data, stop the old server and back up the entire storage folder before copying it into this release.

| Method | Correct first match, development | Correct first match, secondary | Correct decisions across both |
|---|---:|---:|---:|
| Keyword (default) | 77/80 | 14/20 | 106/125 |
| Semantic | 78/80 | 14/20 | 106/125 |
| Hybrid | 78/80 | 14/20 | 106/125 |

First matches count the expected article among answerable cases, even where review was required. Decisions count the correct article returned or the correct handoff. Each method sent 19 answerable requests for unnecessary review and made zero wrong automatic suggestions in this synthetic set. These questions are already known. The small difference does not establish better performance on new requests.

### How the index works

- Keyword search uses word and phrase overlap. Semantic search uses 32-dimensional latent semantic analysis (LSA). The local model learns from the indexed headings, body text and sample glossary. It applies log term frequency, inverse document frequency and truncated SVD. Query and passage vectors are normalized for cosine similarity. Words absent from the corpus have no learned vector.
- Hybrid ranking uses 75% keyword score and 25% semantic cosine. These are experimental weights. All modes still require two matching terms, a keyword score and final score of at least 0.30 and a lead of at least 0.035. A close first match can therefore remain a review. The scores are not probabilities.
- SQLite stores the basis and passage vectors in the terms and embeddings tables. Search scans the chosen scope exactly in Python. The shared basis is refit on PDF additions and removals within the database transaction, so changing the collection can change rankings across scopes. Historical events retain earlier excerpts. This implementation is for small local collections. Large uploads can make indexing slow and memory-intensive. No PostgreSQL, pgvector or pretrained neural model is required or included.
- The browser build exports only a freshly seeded temporary database. It projects new queries in JavaScript. The model selects passages for the existing answer pipeline. Optional hosted models can select a sentence after retrieval.

Run `python compare.py` for per-question results in comparison.json. Run `python build_demo.py` and `node tests/compare.js` to compare the browser logic with those results. Node uses a simulated DOM. See verification.txt for local checks. Use the same dependency versions for reproducibility.

## Optional OpenAI and Claude support

Local search is the default. The Python app requires a configured provider and an allowlisted administrator. In the same PowerShell session set `$env:DESK_PROVIDER_USERS = "yourusername"` using your lowercase account name. Only enable this on a trusted installation. In PowerShell, from the extracted LaunchDesk folder, run either pair of lines or both. Use an API model ID available to your account. Enter the API key at the masked prompt. Keep credentials out of code, Git and chat.

~~~powershell
$env:OPENAI_API_KEY = (Get-Credential -UserName "OpenAI" -Message "Enter API key as password").GetNetworkCredential().Password
$env:DESK_OPENAI_MODEL = Read-Host "OpenAI model ID"
~~~

~~~powershell
$env:ANTHROPIC_API_KEY = (Get-Credential -UserName "Claude" -Message "Enter API key as password").GetNetworkCredential().Password
$env:DESK_CLAUDE_MODEL = Read-Host "Claude model ID"
~~~

Run `.\Start_Windows.cmd` from that same shell. Select a provider under **Answer with** and try “Who gives UAT signoff?” Confirm the prompt only with fictional questions. Check the source and Decision trace. After a successful refresh the selector defaults to local. Stop the server and close the shell to discard session settings.

A hosted call can incur API charges. LaunchDesk sends the question and one matching built-in passage. The streaming route requests an exact quote. The older non-streaming route requests a sentence number. Unsupported or invalid selections and service failures go to staff review. Selection can still be irrelevant or incomplete. Uploaded PDF passages, order lookups and manual reviews stay local. Text typed into a question can be transmitted even if copied from a PDF. Never use confidential data.

The OpenAI Responses and Anthropic Messages adapters were tested with simulated HTTP responses only. Run `node tests/selector.js` to check the confirmation flow in a simulated DOM. The standalone HTML demo remains offline.


## Two ways to use the app

Open **LaunchDesk_Demo.html** in a browser to test support, order lookup, staff replies and activity reports. Use Clear demo to reset. PDF uploads and SQLite storage require the server.

On Windows, extract the entire ZIP to a writable folder. With Python 3.12 installed, double-click **Start_Windows.cmd**. The script builds a .venv in that folder, downloads the packages on first run, starts a localhost server and opens the browser. Leave the terminal open. Stop with Ctrl+C. The default app has no API key or hosted model requirement.

If the browser does not open, go to [LaunchDesk](http://127.0.0.1:8022/). For a manual start using Python 3.12 inside a virtual environment, run these commands from this folder.

~~~sh
python -m pip install -r requirements.txt
python start.py
~~~

Alternative local container launch with Docker Compose uses docker compose up --build. Open the same URL. Stop with docker compose down. The named workspace volume retains data. No Docker engine was available during packaging. This configuration enables local retrieval only.

## Five-minute walkthrough

1. Ask “Who gives UAT signoff?” Open Source 1 and compare the quote to section 36.
2. Try “Check ORD-1001”. It should return an active Pro plan. ORD-9999 should be referred for review.
3. Ask “I need a refund”. Open Review and enter a fictional reply. Select Resolve locally. Verify the response appears under Support. Nobody is contacted.
4. In the full app, choose Library, Add PDF and upload Sample_Hotel_Policies.pdf. Search that document for “Where is bicycle storage?” Confirm the blue room on page 2. Ask “When does the airport shuttle leave?” Confirm 07:30 on page 1. Duplicate uploads reuse the same index. Removing an upload leaves previously quoted excerpts in request history.
5. Open Insights. Compare the review count and feedback to the original requests. Inspect the Decision trace on a request for the source scores or lookup decision.

## Architecture and limits

- FastAPI routes requests to a policy check, a read-only fictional order lookup or document retrieval. Low evidence, ambiguity and selected sensitive topics trigger a local review ticket. The keyword rules can miss paraphrases. Always verify answers before acting.
- SQLite persists sparse term and phrase vectors, extracted text, page IDs, orders and request events. The search engine computes inverse-document-frequency weights, exact cosine similarity, term coverage and heading overlap on each query. It scans the selected collection and is intended for small libraries. No neural embedding service is used.
- Default answers are source excerpts. Each answer includes its supporting text. PDFs must be trusted, unlocked and text-based. The app accepts up to 20 PDFs, 8 MB, 80 pages and 400,000 extracted characters each. It does not run OCR. Text layout, columns and repeated headers can affect extraction. Citations refer to the physical PDF page, not printed page labels.
- Account data is under storage/directory.sqlite3 and per-workspace data under storage/spaces. PDF text and previous excerpts persist locally. Original PDF files are discarded after processing.
- Request duration includes server processing and provider wait time in the Python app. Offline timing excludes playback. Only the most recent 500 events feed Insights. All unresolved reviews remain available. A resolved ticket represents a local note, not an external helpdesk update.

## Optional model-assisted RAG

If Ollama is running locally with a model already installed, set DESK_MODEL to its installed name in PowerShell, then start the Python app from that same shell.

~~~powershell
$env:DESK_MODEL = "YOUR_INSTALLED_MODEL_NAME"
.\Start_Windows.cmd
~~~

The backend sends the question and the top retrieved passage only to 127.0.0.1 port 11434. The model selects one supporting sentence. Every response is checked against the source. Missing models, timeouts and unverified text go to review. Exact quotation does not guarantee relevance. Unset the variable and restart to return to source excerpts. The local model connection was tested with simulated responses only.

## Reproduce the evaluation

~~~sh
python -m unittest discover -s tests -v
python evaluate.py
python build_demo.py
node tests/demo.js
~~~

Node is optional for the preview smoke test. The Python evaluation uses temporary databases and leaves your workspace untouched. See evaluation.json for the threshold sweep, labels and misses. Inputs live under tests. The benchmark covers the hotel questions and does not assess arbitrary uploaded documents or live model responses.

The 100 development questions include 80 answerable and 20 unsupported cases. The 25 secondary questions include 20 answerable and 5 unsupported. Both sets were used in earlier iterations and are synthetic. The glossary was developed against the first set. The routing score measures whether to answer or hand off. The decision score requires the expected article or correct handoff. It does not establish generated answer quality. The local test gate requires at least 89 correct decisions on the development set with no wrong suggestions. It also checks that a deliberately degraded setting fails.

The offline demo implements the same scoring approach in JavaScript. The Python report applies to the server. The browser preview was tested using JavaScript with a simulated document. Windows, Docker, hosted CI, visual layout and an actual Ollama inference call remain unverified.
