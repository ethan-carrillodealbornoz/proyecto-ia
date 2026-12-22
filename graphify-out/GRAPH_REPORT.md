# Graph Report - proyecto-ia  (2026-12-21)

## Corpus Check
- cluster-only mode — file stats not available

## Summary
- 1093 nodes · 2368 edges · 56 communities (26 shown, 30 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 114 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `3821f78a`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- Community 0
- Community 1
- Community 2
- Community 3
- Community 4
- Community 6
- Community 7
- Community 8
- Community 9
- Community 10
- Community 11
- Community 12
- Community 13
- Community 14
- Community 15
- Community 16
- Community 17
- Community 18
- Community 19
- Community 20
- Community 21
- Community 22
- Community 23
- Community 24
- Community 26
- Community 27
- Community 28
- Community 29
- Community 30
- Community 32
- Community 33
- Community 34
- Community 35
- Community 36
- Community 37
- Community 38
- Community 40
- Community 41
- Community 42
- Community 43
- Community 45
- Community 48
- Community 49
- Community 50
- Community 51
- Community 52

## God Nodes (most connected - your core abstractions)
1. `_ServicesAPIHandler` - 62 edges
2. `ServiceRegistry` - 33 edges
3. `w` - 28 edges
4. `JarvisWindow` - 27 edges
5. `handleEvent()` - 25 edges
6. `se` - 24 edges
7. `log()` - 24 edges
8. `VisionOrchestrator` - 23 edges
9. `ServiceManager` - 20 edges
10. `sendPrompt()` - 20 edges

## Surprising Connections (you probably didn't know these)
- `JarvisWindow` --uses--> `AIConsoleError`  [INFERRED]
  src/jarvis_pro/ui/window.py → src/jarvis_pro/ai_console/console_window.py
- `JarvisWindow` --uses--> `AIConsoleWindow`  [INFERRED]
  src/jarvis_pro/ui/window.py → src/jarvis_pro/ai_console/console_window.py
- `JarvisWindow` --uses--> `AILaunchError`  [INFERRED]
  src/jarvis_pro/ui/window.py → src/jarvis_pro/ai_launcher.py
- `JarvisWindow` --uses--> `ServiceManager`  [INFERRED]
  src/jarvis_pro/ui/window.py → src/jarvis_pro/services.py
- `ServiceCard` --uses--> `ServiceConfig`  [INFERRED]
  src/jarvis_pro/ui/window.py → src/jarvis_pro/config.py

## Import Cycles
- None detected.

## Communities (56 total, 30 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.05
Nodes (127): abortCurrent(), activateGlobalSession(), actualizarVisibilidadLuces(), addBubble(), addErrorBubble(), addSystemBubble(), adoptGlobalSession(), appendInforme() (+119 more)

### Community 1 - "Community 1"
Cohesion: 0.05
Nodes (6): ServiceState, FuturisticButton, LogPanel, StatusIndicator, JarvisWindow, ServiceCard

### Community 2 - "Community 2"
Cohesion: 0.05
Nodes (8): clean_markdown(), _find_vosk_model(), get_voice(), _probe_module(), STT, TTS, Voice, voice_status()

### Community 3 - "Community 3"
Cohesion: 0.08
Nodes (5): get_default_manager(), SessionConflictError, SessionError, SessionManager, _utc_now_iso()

### Community 4 - "Community 4"
Cohesion: 0.09
Nodes (3): port_open(), ServiceEntry, ServiceRegistry

### Community 8 - "Community 8"
Cohesion: 0.17
Nodes (31): activate(), analyzeResultText(), anyStarting(), api(), apiTimeout(), applyInterval(), buildAnalyzeOpts(), finishAnalyze() (+23 more)

### Community 9 - "Community 9"
Cohesion: 0.07
Nodes (6): _context_limit(), _FrontendServer, _local_ip(), _make_temp_frontend(), _resolve_web_dir(), _SessionStore

### Community 10 - "Community 10"
Cohesion: 0.09
Nodes (5): r(), b(), c(), w, x()

### Community 11 - "Community 11"
Cohesion: 0.09
Nodes (3): ServiceConfig, entries_from_configs(), ServiceManager

### Community 12 - "Community 12"
Cohesion: 0.12
Nodes (11): _api_http_error(), ask(), _ask_api(), _ask_cli(), _build_prompt(), cli_executable(), _extract_text(), GeminiError (+3 more)

### Community 13 - "Community 13"
Cohesion: 0.11
Nodes (9): AIConsoleError, AIConsoleWindow, AILaunchError, open_ai(), check(), main(), build_default_entries(), get_default_registry() (+1 more)

### Community 14 - "Community 14"
Cohesion: 0.22
Nodes (27): act(), api(), applyCyberState(), buildCard(), buildQuickRow(), byId(), clearCyberNote(), el() (+19 more)

### Community 15 - "Community 15"
Cohesion: 0.13
Nodes (3): CalendarError, CalendarStore, get_default_store()

### Community 16 - "Community 16"
Cohesion: 0.25
Nodes (26): addEvent(), api(), bindEvents(), dateKey(), deleteEvent(), el(), errMsg(), eventsOn() (+18 more)

### Community 17 - "Community 17"
Cohesion: 0.09
Nodes (7): a(), Ci(), ei(), ii(), l(), ri(), x()

### Community 18 - "Community 18"
Cohesion: 0.21
Nodes (24): autoSendCheckbox(), bridge(), disableForNoBridge(), fetchVoiceStatus(), init(), initBridge(), insertIntoInput(), loadAutoSendPreference() (+16 more)

### Community 23 - "Community 23"
Cohesion: 0.32
Nodes (16): clearAll(), clearResults(), clearRoute(), clearSearchMarkers(), doSearch(), el(), ensureMap(), fetchRoute() (+8 more)

### Community 26 - "Community 26"
Cohesion: 0.20
Nodes (14): be(), c(), De(), e(), hi(), m(), p(), pe() (+6 more)

### Community 28 - "Community 28"
Cohesion: 0.21
Nodes (12): F(), G(), h(), j(), k(), ke(), me(), Oe() (+4 more)

### Community 30 - "Community 30"
Cohesion: 0.18
Nodes (10): Ae(), ee(), Ie(), Jt(), Le(), O(), Qt(), Re() (+2 more)

### Community 36 - "Community 36"
Cohesion: 0.44
Nodes (8): addBubble(), api(), apiTimeout(), el(), init(), refreshStatus(), renderStatus(), sendPrompt()

### Community 41 - "Community 41"
Cohesion: 0.33
Nodes (6): at(), d(), ht(), Li(), v(), W()

### Community 42 - "Community 42"
Cohesion: 0.40
Nodes (6): i(), Mi(), ne(), e(), zi(), n()

### Community 43 - "Community 43"
Cohesion: 0.47
Nodes (4): b(), C(), R(), w()

### Community 45 - "Community 45"
Cohesion: 0.40
Nodes (5): bi(), Pi(), Ti(), u(), k()

### Community 48 - "Community 48"
Cohesion: 0.67
Nodes (4): Je(), ni(), oi(), si()

## Knowledge Gaps
- **30 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `_ServicesAPIHandler` connect `Community 19` to `Community 5`, `Community 6`, `Community 7`, `Community 20`, `Community 25`, `Community 31`, `Community 39`?**
  _High betweenness centrality (0.078) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `_ServicesAPIHandler` (e.g. with `ServiceError` and `VisionOrchestrator`) actually correct?**
  _`_ServicesAPIHandler` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `Community 0` be split into smaller, more focused modules?**
  _Cohesion score 0.05068574836016696 - nodes in this community are weakly interconnected._
- **Why does `VisionOrchestrator` connect `Community 6` to `Community 4`, `Community 5`, `Community 13`, `Community 19`, `Community 25`?**
  _High betweenness centrality (0.034) - this node is a cross-community bridge._
- **Are the 2 inferred relationships involving `ServiceRegistry` (e.g. with `ServiceManager` and `VisionOrchestrator`) actually correct?**
  _`ServiceRegistry` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Should `Community 1` be split into smaller, more focused modules?**
  _Cohesion score 0.05222734254992319 - nodes in this community are weakly interconnected._
- **Why does `JarvisWindow` connect `Community 1` to `Community 11`, `Community 13`, `Community 27`?**
  _High betweenness centrality (0.030) - this node is a cross-community bridge._