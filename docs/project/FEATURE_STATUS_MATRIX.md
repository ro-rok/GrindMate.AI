# Feature status (2026-12-25)

**Done** = built and covered by automated tests or exercised in a browser against a local database and a
stand-in model. **Partial** = some of it is missing or unproven, as stated. No row has been proven in
production or against a live model.

| Area | Status | Notes |
|---|---|---|
| Security hardening | Done in code |  |
| Canonical catalog, solved-everywhere | Done | Migration also run on the owner's hosted database, 2026-12-25 |
| Dataset updates: approved sources, preview, history, compare, rollback | Done | No source is approved; real fetch not run |
| Data date, source, new and overlap marks in the app | Done | Seen in a browser with invented data |
| Admin ingestion: preview, approve, history, rollback | Done | |
| Real company data | Loaded at the owner's instruction | In the owner's databases only; no licence on either source |
| Six help levels, one tutor pipeline | Done | Level check is pattern based |
| Groq, OpenAI, Anthropic adapters and keys | Partial | Groq checked live on the server key; OpenAI, Anthropic and saved keys mocked only |
| Account sync, conflict choice, versions | Done | Two-device case simulated, not two real devices |
| Attempt outcomes, timeline | Done | |
| Multi-company comparison, daily plan | Done | |
| Adaptive review schedule | Done | |
| Knowledge map and learning paths | Done | Hand-written topics; not expert reviewed |
| Approach-first, blind pattern, explain-back | Done | |
| Constraint challenger, edge-case lab | Done | Forms submitted in the browser journeys, with a stand-in model |
| Interview memory, mistakes, flashcards | Done | Mistake search and editing and card editing added 2026-12-25; observation editing not clicked through |
| Timed interview, replay, retrospective | Done | |
| Evaluation benchmark and comparison tab | Partial | Small live Groq run; no human review |
| Hint reports, preparation report | Done | |
| Web screens, desktop and phone | Done | 17 screens checked at 375 px for overflow |
| Accessibility | Partial | Automated: control names, visible focus, one dialog, 375 px. No screen-reader or full keyboard audit |
| Automated end-to-end browser tests | Done, local | 15 journeys in headless Chrome; not in CI, no Safari or Firefox |
| Browser extension (optional) | **Not built** | Left until the core is proven |
| Removing the old Rails and React code | **Not done** | Not verified safe |
| Deployment | **Not done** | Not authorised |
