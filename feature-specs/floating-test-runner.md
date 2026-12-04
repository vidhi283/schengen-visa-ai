# PRD — Floating Test Runner FAB

## Why
The visual test runner lives at `/tests`, but there is no way to reach it from the
chat interface without typing the URL. A persistent floating button gives any developer
one-click access to the full test suite from wherever they are in the app — and a
quick health check without leaving the chat page.

## Behavior

### Floating Action Button (FAB)
- A circular FAB fixed at **bottom-right** of every page (chat, admin).
- Shows a ✓ checkmark icon with a **"Tests"** tooltip on hover.
- Background: `--blue-900`; hover: `--blue-700`. EU-gold ring on hover.
- Clicking navigates to `http://localhost:8000/tests`.

### Quick-status chip (above the FAB)
- When the FAB is hovered, a small chip slides up showing the last known test
  result: **"15 / 15 passing"** (green) or **"12 / 15 — 3 failing"** (red).
- Fetched from `GET /api/tests/cases` (count only) on page load; full results only
  load when the user visits `/tests`.
- If the server is unreachable, the chip shows nothing (silent — FAB still navigates).

### Test runner page (`/tests`) enhancements
- **"← Back to Chat"** link in the header (already present).
- After all tests complete, show a **"Share Results"** button that copies a plain-text
  summary to clipboard.

## Implementation notes
- FAB rendered as a fixed `<a href="/tests">` in `chat.html` and `admin.html`.
- Styles in `static/style.css` under a `.fab` block.
- Chip populated by a small inline `<script>` on page load — no framework needed.
- The `/tests` "Share Results" button lives in `static/tests.html` and calls
  `navigator.clipboard.writeText(summary)`.

## Done when
Open the chat page → see the FAB bottom-right → hover to see test count chip →
click → land on `/tests` → click "Run All Tests" → all pass → click "Share Results"
→ clipboard holds the plain-text summary.
