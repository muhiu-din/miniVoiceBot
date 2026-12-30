# CSRvoiceBot CSR implementation and demonstration guide

## What I built after Phase 6D

I connected the V2 intent selector to a working service desk. I can enter a company order, ask about it by text or voice, file a complaint after confirming the wording, and review the saved exchange. I can also process a company policy and answer questions from the indexed passages. I kept personal chat separate so that adding CSR support did not change the purpose of existing personal notes.

My starting benchmark was the reported **16 correct classifications out of 16 with 385 ms average routing latency**. That number describes a classifier on a small test set. It excludes retrieval, answer generation, transcription, speech synthesis and delivery. I did not have the original 16 labeled inputs as a reproducible fixture, so I kept the reported result separate from my implementation tests.

I built one signed-in application with two experiences. The company owner manages the service. Customers only enter the support conversation after the owner connects a company. I kept historical personal notes in storage and removed the personal assistant from web navigation and web endpoints. The optional desktop project is separate.

## How I would present it in five minutes

1. I open [CSRvoiceBot](http://localhost:3000) as the owner. I select the company whose public policies I want to use. In Knowledge I create a return policy with an explicit deadline. I choose Save and publish, then Test knowledge to inspect the accepted passages.
2. In Company settings I connect the selected company. This is the step that makes it available to customers. To switch companies privately I use the sidebar selector. The selector alone never publishes data.
3. I open a second browser profile using a different Clerk account. I ask about returns. I compare the answer with the retrieved evidence in the owner's Conversations view. The owner can refresh data in the top bar.
4. In Orders I assign an order to the customer code from that conversation. Back in the customer window I ask about my order, then provide its number. I switch to voice, allow the microphone and interrupt an answer using the on-screen control.
5. I file a complaint, edit the issue and confirm. The owner receives the linked ticket, updates its status and reviews its source conversation. I demonstrate the effect of a clarification on the QA score and explain why factual correctness needs a reviewer.

I use a dedicated demonstration account. Real customer transcripts can contain private information. [The visual guide](docs/INTERFACE.md) uses a temporary company and synthetic interactions.

## How a request travels through the system

```mermaid
flowchart TD
    A[Text call] --> C[Clerk identity and active company]
    B[Voice WebSocket] --> C
    C --> D{Audio}
    D -->|Yes| E[Whisper transcription]
    E --> F[Load call state]
    D -->|No| F
    F --> G{Pending action or explicit complaint}
    G -->|Yes| H[Draft or confirmation workflow]
    G -->|No| I[Local Qwen V2 label]
    I --> J[Validate and invoke a permitted LangChain tool or reply directly]
    H --> K[SQLite transaction]
    J --> K
    K --> L[Reply and QA metrics]
    L --> M[Voice synthesis for audio calls]
```

I kept the existing FastAPI app, Clerk authentication, Next.js frontend, SQLite database, Chroma collections and local models. I put the new orchestration in [backend/csr.py](backend/csr.py). Both the HTTP and WebSocket paths call the same respond function. This keeps confirmation behavior and scoring consistent across channels.

| Code I would open during a walkthrough | What I would explain |
| --- | --- |
| [company_selector.py](backend/company_selector.py) | How I constrain local Qwen to one label and extract arguments in Python |
| [company_tool.py](backend/company_tool.py) | How LangChain separates model-facing text from internal retrieval metadata |
| [company_generator.py](backend/company_generator.py) | How accepted passages and a language instruction become a grounded response |
| [csr.py](backend/csr.py) | How I handle call state, transactions, lookup tools, confirmation and analytics |
| [api.py](backend/api.py) and [voice_service.py](backend/voice_service.py) | How I authenticate a socket, recognize speech and send reply events |
| [Service desk](frontend/app/desk/Workspace.tsx) and [voice hook](frontend/src/hooks/useVoiceBot.ts) | How I select a company, send authenticated requests and manage a voice connection |

## Why I split model judgment from business actions

I retained Qwen3-4B-Instruct-2507 with the existing 4-bit NF4 configuration, shared tokenizer and inference lock. V2 requests up to 12 generated tokens with sampling disabled. The useful output is one of POLICY, ORDER, TICKET, GREETING or GENERAL. The old selection endpoint remains available for dry runs with version=v2.

I use the label to select a narrow operation. Python validates the reference, and LangChain validates the arguments again against a schema. The caller cannot pass a database connection, tenant or arbitrary function name through the prompt. I bind the authorized company to the tool on the server.

| Customer input | How I handle it |
| --- | --- |
| “Order #1002?” | I validate a single numeric order ID and invoke get_order_status. |
| “Order 12 or 13?” | I ask for one ID. Choosing the wrong record would be worse than an extra turn. |
| “Ticket TKT-42” | I normalize the reference and invoke get_ticket_status. |
| “How long do returns take?” | I invoke search_company_knowledge and generate from accepted evidence. |
| “File a complaint” | I collect the problem and require explicit confirmation before running create_ticket. |
| Unsupported or malformed output | I return a limited support response. I execute no model-specified action. |

The order and ticket tools read customer-facing status and detail fields. I return those facts directly. This avoids a second generation step that could change a delivery estimate. The management form uses an upsert. Saving an existing reference replaces its status and details. A numeric reference represents an order and a TKT-prefixed reference represents a ticket.

## How I ground policy answers

I preserve original company wording when processing a document. I create chunks with the existing tokenizer, save them in the company's scope and synchronize its vectors. Personal fact extraction remains a separate workflow.

I combine BM25 keyword search with multilingual E5 embeddings and reciprocal rank fusion. With the default fusion constant of 60, each ranked list contributes 1 / (60 + rank) for a matching chunk. Combining ranks avoids comparing raw keyword and semantic scores as if they shared the same scale.

I retrieve up to five candidates and apply the company relevance filter, whose default semantic threshold is 0.80. The LangChain company tool passes up to three accepted texts to the generator. I save the identifiers of the chunks supplied to the model so a reviewer can trace the answer. A chunk ID shows what I supplied. It cannot establish that every sentence is correct.

For example, a document may say returns are accepted within 14 days without stating how long a bank takes to refund money. I instruct Qwen to abstain when the evidence is insufficient or contradictory. With no accepted evidence I return a localized fallback without running answer generation. I support English, Urdu and Roman Urdu policy generation. Most transactional prompts and the complaint trigger phrases are English, with a limited set of Urdu and Roman Urdu confirmations.

## How I manage conversation memory and writes

I chose structured memory because a missing reference and an unconfirmed complaint need precise handling. I store the expected reference type, the last successful lookup query, a request for problem details or the pending complaint. A phrase such as “check again” can rerun a lookup and retrieve a changed status. I do not feed the entire transcript into each prompt. Arbitrary references to earlier policy discussions may require the caller to repeat the subject.

I keep a pending complaint separate from the ticket table. Only an explicit affirmative reply while a draft exists can create a ticket. An ambiguous answer leaves the draft pending. A negative answer discards it. I use a generated ten-digit TKT reference and the database primary key prevents duplicates.

I read the call revision before running inference. I then start a short SQLite write transaction, check cancellation, perform any confirmed write, advance the expected revision and append the scored turn. If another request already advanced the revision, I return HTTP 409 and roll back the transaction. My concurrency test releases two confirmations together. One succeeds, one conflicts, and exactly one ticket survives.

| Table | Data I persist | Why I need it |
| --- | --- | --- |
| desk_records | Company, reference, status and detail | Keep business lookups scoped to the selected company |
| desk_calls | Random call ID, company, operator, channel, memory and revision | Separate conversations and detect overlapping writes |
| desk_turns | Call ID, sequence, question, answer, route, outcome, evidence IDs, milliseconds, score and UTC timestamp | Reconstruct each exchange and calculate metrics |

I create missing tables and indexes at application startup. I preserved the existing database and added a separate Harbor Electronics demo company with six indexed policies, five orders and three tickets for the existing test customer. I check ownership on each management route. Customer access requires the active company and the signed-in Clerk identity. For a customer I allow text and voice on the same call only when its identity matches. I record the channel as mixed when both are used. I use parameterized SQL and derive the company from verified membership.

## How I handle a damaged order

I run `ticket_workflow.py` before the V2 classifier because a request to generate a ticket and a request to check one share the same keyword. I keep a reported problem in conversation memory and ask for missing details. I show a draft before submission. The customer can correct it, cancel or confirm. On confirmation I check the conversation revision and invoke the LangChain ticket tool inside the database transaction. I link the ticket to the company, customer and original conversation so the owner can review the context. A ticket records a request for review. It does not authorize a refund.

I tested the damaged order conversation through the customer API and checked the owner queue and a second customer's view. I also tested cancellation and asking for status without an ID. I limit recent results to three tickets for the authenticated customer in the connected company.

## How I connected live voice

I reused the browser's voice activity detection, microphone capture, playback queue and interruption controls. I add the company ID to the WebSocket URL for a desk call. The server validates the origin and authentication message and verifies membership before the session can use company data. The server rejects a missing company. For customer sockets it also verifies the conversation ID before accepting audio.

I pass each audio clip through Faster Whisper large-v3-turbo and remove the temporary input file. For CSR calls I send the recognized text to the same agent used by the text endpoint. I emit transcript, status, text, audio and done events. I synthesize speech with the existing local MMS models, encode WAV bytes as Base64 and send them to the browser. CSR replies are complete messages. I render the reply when the server sends text and let playback follow. I do not simulate token streaming.

Ending voice releases the microphone and returns to the same text conversation. New conversation starts fresh memory. History can reopen an earlier thread. An interruption can stop playback after an answer has already committed. Consequently the transcript represents the generated exchange and does not certify that the listener heard the full response. I store text and metadata, without adding a persistent recording archive. The existing single voice connection limit still applies.

## How I handle policy boundaries

I distinguish opening a support case from authorizing a return. In a replay, the customer knew the purchase date, while the published policy measured 14 days from delivery. I retrieve the current company policy, extract a supported delivery window and ask when the item arrived. I recheck the evidence on the follow-up. If the window is ambiguous or unsupported, I direct the customer to staff review. These rules cover common English phrases and simple relative times. They cannot adjudicate complex exceptions.

I check explicit policy override language before ticket drafting and confirmation. A request to ignore the policy clears the draft. A subsequent yes cannot submit it. I allow a separately confirmed staff review of an actual issue. I added versioned QA checks for overlooked ticket context, inappropriate greetings, unsupported eligibility decisions and policy override drafts or submissions. I preserved both existing company records and historical transcript text.

## How I tested voice tickets

I reduced the minimum detected speech from 400 to 160 milliseconds to capture short confirmations. I kept an 800 millisecond pause before ending a turn. I filter near-silent input and distinguish successful completion from a recognition failure in the call UI. I convert spoken references such as one zero zero two into lookup IDs and read ticket digits individually. I split mixed Urdu and English output by script for the two local voices.

I ran checks.voice_tickets with local synthesized customer speech, Whisper, the FastAPI WebSocket, actual ticket storage in a temporary database, local Qwen order routing and synthesized replies. I checked for decodable audio, corrected the ticket draft, confirmed it, retrieved it, cancelled another request and checked an order. A short status request was misheard in this run. Asking the full question worked. I used a simulated identity and did not measure physical microphone performance, room echo or real speaker intelligibility.

I separately queried the demo data through the agent. Local Qwen grounded the return answer in the published 14 day policy. The lookup tools returned Dispatched for order 1002 and Open for ticket TKT-2003.

## How I measure quality and latency

I implemented an inspectable workflow score for each committed turn. I chose these initial weights as a demonstration rubric.

| Outcome | Base score |
| --- | ---: |
| Answer, acknowledgement, cancellation or confirmed ticket | 100 |
| Necessary clarification, including the first request for an order ID | 100 |
| Unclear confirmation that needs another attempt | 75 |
| Workflow error such as ignoring a reference or losing payment context | 30 |
| Missing record, insufficient evidence or unsupported request | 40 |

I subtract 10 points when the agent takes more than 3,000 ms. I treat the score as a workflow signal. A high score cannot verify the factual accuracy of the reply. I compute call QA as the rounded mean of its turns. I group customer conversations by first recorded turn in UTC. I average all their turn scores for the selected date range, so longer calls have more weight. I exclude owner sessions from this chart. I count currently open tickets separately from the date filter. I also report distinct calls, total turns, fallback count and mean agent milliseconds.

I reproduced a five-turn failure in which the customer supplied 1-0-0-5, repeated the reference in a status request and then disputed a refund. The previous checks assigned 85 because they counted a greeting as a successful answer. I now check the actual request and previous route in [service_checks.py](backend/service_checks.py). The greeting, repeated ID request and lost payment context each score 30. The initial clarification and correct lookup each score 100. This gives 58 overall. I retain historical scores and store the new review score and reasons separately. In the owner dashboard I sort flagged conversations by lowest QA first.

I now recognize supported order status patterns before model routing and resolve standalone digits only when waiting for a reference. I recheck the order against the signed-in customer's records before drafting a payment trace request. An order marked Refunded cannot establish whether a bank credited the customer. I require confirmation before filing a ticket.

I start the timer when the agent receives text and sample it before inserting the transcript. The value includes routing, applicable retrieval or generation and part of the database work. It excludes microphone capture, transcription, synthesis, network delivery and final commit time. I would measure time to first audible reply separately before making a customer-facing latency claim.

A confident but incorrect response can receive 100. A necessary clarification can receive 75. I use the dashboard to select conversations for review. I would calibrate the weights against human judgments of correctness, empathy and resolution before using them for agent evaluation.

## How I designed the two experiences

I chose one sign-in page and two role-based layouts. I looked at how [Intercom places calls in the conversation](https://www.intercom.com/help/en/articles/8488920-make-outbound-calls) and how [Zendesk limits QA visibility by role](https://support.zendesk.com/hc/en-us/articles/7043760141978-Understanding-roles-and-permissions-in-Zendesk-QA). In CSRvoiceBot, a customer needs to resolve a problem. An owner needs to operate the service and understand what went wrong. Giving both users the same navigation had made the app confusing.

I use [app/page.tsx](frontend/app/page.tsx) to display the account type choice after Clerk verifies a new sign-in. I store one role per identity in support_accounts. The company option creates a new tenant and owner membership in one transaction. Existing customers cannot claim ownership or call Add company. I migrate existing memberships, customer codes and the previous live company at startup. Each owner publishes one company through support_channels. I expose only connected businesses to the customer selector and validate the selected provider again before committing a turn. Choosing a role does not verify a business name or legal ownership of a brand. Before public deployment I would add business verification.

I tested both signup paths with simulated Clerk sessions and the real FastAPI routes against temporary SQLite data. [See account selection](docs/screenshots/signup.png).

| What the user wants to do | How I handle access |
| --- | --- |
| Connect customers | An owner explicitly chooses the active company in Company settings. The selector only changes the owner's working context. Other owners keep their own published company. |
| Ask for help | I issue a stable customer code for the signed-in identity and active company. I check both company and identity when continuing a conversation. |
| Look up an order | I include the server-resolved customer code in the record lookup. The code is a label for assigning records, not a login credential. Unassigned legacy records are hidden from customers. |
| Review a transcript | Owners can review conversations for their own company. Customers can read only their own question, answer, timing and pending confirmation. I keep the route, QA and evidence out of customer replies. |
| Confirm a complaint | I show the proposed text with submit, edit and cancel controls. A correction replaces the draft and requires a fresh confirmation. The ticket stores its source conversation and customer assignment. |

I added support_settings for the live company, support_customers for account-to-code mapping and csr_index_state for policy processing information. I use additive schema checks so pre-existing records survive startup. Missing historical timestamps or source associations remain unavailable.

## How I built the visual system

I use graphite, porcelain and vermilion as the main palette. In [globals.css](frontend/app/globals.css), semantic variables control backgrounds, text, borders, focus, destructive actions and selection. The application reads the saved theme before first paint and falls back to the system color scheme. I bundle Geist Sans, Geist Mono and Noto Sans Arabic locally. I use tabular numbers for comparisons, explicit labels beside status colors and automatic text direction for mixed English and Urdu.

I designed the mark as a five-stroke M. I repeated its vertical rhythm in the sign-in illustration and the interactive waveform. The sign-in graphic is static. It never suggests that the microphone is active.

| Module | Design decision I made |
| --- | --- |
| [Conversation](frontend/app/Conversation.tsx) | I use a narrow reading column, message suggestions that disappear after the first question, an expanding composer, history, corrections and a single voice switch. |
| [Transcript](frontend/src/components/Transcript.tsx) | I label each speaker, support copying and preserve scroll position when the reader moves away from the latest message. |
| [Voice](frontend/app/Voice.tsx) | I put the call duration, state and controls around the waveform. The desktop transcript can collapse. On a phone I make it a dedicated view so it cannot squeeze the controls. |
| [Owner workspace](frontend/app/desk/Workspace.tsx) | I keep management navigation in a 236-pixel sidebar. Ctrl+K or Cmd+K opens workspace search. On small screens I use a native dialog for the navigation drawer. |
| [Analytics](frontend/app/desk/Analytics.tsx) | I group conversations by first turn in UTC, offer 7, 14 and 30-day windows, and show empty states when there are no customer interactions. |
| [Review](frontend/app/desk/Review.tsx) | I put a searchable history beside the exchange and its evaluation. Each deduction links to its turn. The first-to-last turn span is different from actual phone connection duration. |
| [Records](frontend/app/desk/Records.tsx) | I use a searchable table with status filters, reference sorting, 12-row pages and an editing drawer. A complaint links to its originating conversation when available. |
| [Documents](frontend/app/desk/Documents.tsx) | I separate policy editing from Test knowledge. A reviewer can inspect the source, similarity, threshold and latency before expanding keyword and rank details. |

I use [shared controls](frontend/src/components/UI.tsx) for authentication-aware requests, theme selection, copy feedback, empty states and modal dialogs. I load the voice console, editor, records and investigation components on demand. The [owner styles](frontend/app/desk/desk.css) and [voice styles](frontend/src/styles/voice.css) share the same tokens. I removed the legacy landing page, personal assistant screen, old orb and hero animation, duplicate headers, personal knowledge hook, unused WebSocket and VAD wrappers, starter icons and retired styles. I kept redirects for the older web addresses.

## How my waveform actually works

I keep the existing microphone stream and audio context in [useVoiceBot](frontend/src/hooks/useVoiceBot.ts). One AnalyserNode observes the input stream without a connection to the speakers. A second analyser taps each decoded reply buffer while the normal playback path continues to the destination. The meter does not capture an extra microphone stream. Silero continues to use its original stream and speech callbacks.

In [VoiceVisualizer](frontend/src/components/VoiceVisualizer.tsx) I read 1,024 time-domain samples. Each of 97 strokes, or 65 on a small canvas, uses the root mean square of 32 nearby samples. I multiply by a center-weighted envelope. The next height moves 45 percent toward a rising target and 19 percent toward a falling target. That makes speech respond quickly and decay smoothly. I let interruptions settle faster. I use different accent coverage for listening and speaking.

Thinking and connecting use a traveling mathematical pattern. That pattern indicates work in progress. I never present it as recorded sound. When muted the trace settles. On an idle screen the drawing loop stops after settling. I cap the canvas resolution at twice the CSS size, use requestAnimationFrame at roughly 30 updates per second, suspend work in hidden tabs and clean up observers when the component unmounts. Ref-backed sample buffers avoid per-frame React updates.

I chose short button presses, 140 ms hover transitions, roughly 200 to 260 ms panel transitions and a 400 ms chart entrance. These transitions use opacity and transforms where possible. A grid transition resizes the transcript alongside the console. Reduced motion suppresses travel and repeated movement. I use native dialogs for focus containment and Escape dismissal. Pressing M toggles mute during an active call.

## What I checked visually

I tested the real sign-in form separately from the signed-in simulation. I used a local browser bundle with a test-only Clerk adapter and an isolated FastAPI client. I checked both themes at nine widths, from 360 to 1920 pixels. I found and corrected a stylesheet encoding issue, a misleading first-publication label, a mobile transcript covering call controls after a resize, and narrow QA text wrapping. I tested history, policy processing, deletion, customer order assignment, ticket updates and complaint confirmation. I also exercised the actual audio worklet with a synthetic Chrome microphone, then sent a test waveform through the player to verify interruption.

The [screenshot guide](docs/INTERFACE.md) records the distinction between production screens and test data and explains how I reproduce these checks.



## How I run and test the project

I keep Clerk and model configuration in the existing local environment files. In this checkout the frontend uses port 3000 and both backend URLs use port 8001. I use one model process because this machine has a 6 GiB GPU. I only start the following services if they are stopped.

```powershell
# From the repository root in terminal one
Set-Location backend
../.venv/Scripts/python -m uvicorn api:app --host 127.0.0.1 --port 8001

# From the repository root in terminal two
Set-Location frontend
npm.cmd run dev -- --hostname localhost
```

I verify [API health](http://127.0.0.1:8001/health) and open [the desk](http://localhost:3000/). Local inference still requires a valid Clerk session for the user interface. I use these commands to reproduce the core checks.

```powershell
Set-Location backend
$env:PYTHONUTF8 = "1"
../.venv/Scripts/python -m unittest discover -s tests

# Only with the inference server stopped and the GPU available
$env:HF_HUB_OFFLINE = "1"
../.venv/Scripts/python -m checks.smoke_desk

Set-Location ../frontend
npm.cmd run lint
node_modules/.bin/tsc.cmd --noEmit --incremental false
npm.cmd run build
# With the Next.js dev server on localhost port 3000
npm.cmd run test:visual
```

| Check I ran | Evidence |
| --- | --- |
| Company, relevance and service desk suites | 73 tests passed. The socket test used a simulated token, recognition and synthesis. |
| Existing standalone checks | Database, knowledge API, RAG context, BM25, vector store, hybrid search, semantic search, extraction validation and ingestion scripts passed. I used UTF-8 output for the Urdu hybrid test. |
| Local inference smoke test | I used temporary SQLite storage and an in-memory Chroma client. I indexed a return policy, received a 14-day answer and verified the stored order status. |
| Audio round trip | I synthesized an English greeting, transcribed it with Whisper and obtained a text response and WAV audio event. In a follow-up run Whisper heard Aloha instead of Hello. It reported 1.04 s and response synthesis reported 1.21 s. These are single observations. |
| Frontend | ESLint and the Next.js production build passed. I excluded the vendored ONNX runtime bundles from linting and retained the browser VAD assets. |
| Running services | The desk page returned HTTP 200, the API reported ready, the Clerk sign-in form loaded and an unauthenticated support request returned 401. The localhost preflight succeeded. |

I removed the unreferenced legacy home and auth demo components, starter SVG files and an editor scratch file. I stopped tracking Python bytecode and ignored startup logs. I kept the learning experiments, existing audio, model files and benchmark artifacts.

## What I would verify before wider use

I opened the real Clerk sign-in form. I exercised authenticated views through a separate UI test bundle with test identities and a simulated microphone. I did not enter account credentials or use a physical microphone. I would test real accents, background noise, spoken ticket digits, interruptions and Urdu confirmations with human callers. I would also check the use of long ticket numbers in speech before relying on voice alone.

The lookup checks a customer-specific code derived from a signed-in account. I would verify each real customer against the commerce provider before assigning any existing order. I would define transcript consent, redaction, retention, deletion and access auditing with the company. The current implementation keeps transcripts until managed separately. I would add pagination as call counts grow, integrate an authorized commerce or ticket provider if required and evaluate the workflow with a larger labeled multilingual dataset.
