# CSRvoiceBot interface and verification guide

[Open the local app](http://localhost:3000) · [Read the engineering report](../CSR_REPORT.md)

The signup and signed-in examples use a separate test bundle, demo identities, and a temporary SQLite database. I generated the records through the real FastAPI handlers. Test model decisions, authentication and the socket transport are simulated. The times, codes, scores and volumes in these images are test results only. Screenshot tests use temporary companies.

## Customer support

[Sign-in screen](screenshots/welcome.png) / [Account type](screenshots/signup.png) · [Start a chat](screenshots/customer.png) · [Complaint confirmation on mobile](screenshots/confirmation.png) · [Text transcript](screenshots/chat.png)

![Voice console with transcript during a synthetic playback test](screenshots/playback.png)

[Ready state](screenshots/voice.png) · [Live input meter](screenshots/listening.png) · [Phone controls](screenshots/voice-mobile.png)

The voice meter shows the signal from a synthetic Chrome capture device or a test WAV playing in the browser. These examples illustrate the live controls. The owner cannot replay a customer's call. The app retains a text transcript.

## Owner workspace

![Owner overview with temporary test records](screenshots/overview.png)

[Mobile overview](screenshots/overview-mobile.png) · [Mobile navigation](screenshots/navigation.png) · [Empty workspace](screenshots/empty.png) · [Company settings](screenshots/settings.png)

![Transcript and quality deductions](screenshots/review.png)

[Quality trends](screenshots/quality.png) · [Ticket inspector](screenshots/ticket.png) · [Order table](screenshots/orders.png) · [Policy editor](screenshots/knowledge.png)

## Reproducing the checks

I start the frontend on localhost port 3000 so Chrome can fetch the real audio worklet and ONNX files. I keep the main API independent of this test. With the configured Windows Python environment, installed Chrome and frontend packages, I run the following from the repository root.

```powershell
Set-Location frontend
npm.cmd run test:visual
```

The [browser test](../frontend/tests/visual.mjs) bundles the application components with temporary accounts. It intercepts test API calls and talks to [an isolated FastAPI client](../backend/checks/ui_fixture.py) over standard input and output. The test-only identity provider is never registered in the production application. No test HTTP listener is opened. I regenerate the screenshots in this folder each time. The actual Clerk landing-page check is separate.

I check horizontal overflow at 1920, 1440, 1366, 1280, 1024, 768, 430, 390 and 360 CSS pixels. I also exercise theme persistence, command search, compact and mobile navigation, company selection, review, status updates, order creation, document creation and deletion, no-match feedback, complaint correction, browser microphone initialization, mute, playback interruption and hang-up. A width check does not prove accessibility, localization, device compatibility or response correctness. Those need separate tests.
