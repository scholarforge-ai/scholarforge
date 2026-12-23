---
name: scholarforge-setup
description: Install, update, repair or diagnose ScholarForge (Python runtime, Quarto, TinyTeX/LuaLaTeX, epubcheck, license). Use when ScholarForge tools are unavailable, fail to start, report that they are still getting ready, or the user asks to set up or update ScholarForge.
---

# ScholarForge setup

Nothing has to be installed by hand. Never ask the user to install Python, Quarto or TeX themselves.

On its first start the plugin prepares everything in the background, in the user profile, without
administrator rights and without changing PATH:

1. a private Python (about 22-35 MB, checksum-verified) - before the server answers;
2. ScholarForge and its Python libraries (about 300 MB) - a few minutes;
3. Quarto (~140 MB) and TinyTeX/LuaLaTeX (several hundred MB), and epubcheck when Java 11+ is present -
   once a subscription is active, in a separate background installer that keeps running after the session ends.

The server answers at once. While step 2 runs, a tool call can come back with "ScholarForge is still getting
ready ... call the tool again in a minute": tell the user it is the one-time setup, wait about a minute and
call again. Later starts take seconds. A build that needs Quarto or LuaLaTeX while they are still being
installed waits for them.

What to do:

1. Call `diagnostics`. `tools_auto_install` shows the background installation (`running`, `current`, `done`,
   `failed`, log file); `checks` show what is present. `waits_for_subscription` is no fault: Quarto and TinyTeX
   are downloaded when a license key is activated.
2. If a tool failed to install (usually no internet connection), it is retried on the next start. To retry
   now, tell the user what will be downloaded and its size, then call `install_tools` with the names and
   `confirm=true`.
3. EPUB validation needs Java 11+. Without Java the EPUB is still built, only not validated; mention it once,
   do not insist.
4. Optional: an OpenAlex API key for higher bibliographic lookup limits (the plugin's configuration, or
   `scholarforge secret set openalex_api_key`).

If the server does not start at all (the client reports a failed MCP server), the private Python could not be
downloaded: check that github.com is reachable, then reconnect (Claude Code: `/mcp`; Codex: a new session).
The start-up log lines begin with `[scholarforge-bootstrap]` or `[scholarforge-launcher]`.

## Update

A new version comes through the client's own commands, in a terminal. Run both: the first one fetches the list of
versions, and without it the second finds nothing new.

- Claude Code: `claude plugin marketplace update scholarforge`, then
  `claude plugin update scholarforge@scholarforge`. Or the user runs `/plugin`, opens the Marketplaces tab, selects
  scholarforge and chooses Update marketplace; auto-update is turned on in the same menu.
- Codex: `codex plugin marketplace upgrade scholarforge`, then `codex plugin add scholarforge@scholarforge`.

Then the client has to be restarted. The first start of the new version downloads its libraries (a few minutes);
license, books and settings stay, and the libraries of the version before are deleted by themselves.

## Subscription

Writing and new projects need ScholarForge Pro ($20 a month or $200 a year; $600 a year for a department of up to
five teachers); opening, reading, building and exporting books the user already has never do. When a tool answers `waiting_for_subscription` or refuses with "ScholarForge Pro
subscription required":

1. Pass on what the answer says: what is missing, the steps and their links (also in `license_status`, as
   `to_start_writing`). The website shows the license key once, right after the payment.
2. When the user gives you the key, call `activate_license` with it. If it returns a `waiting_request`, call
   `create_project` with its arguments; otherwise repeat the call that was waiting.
3. Lost key, cancellation or a changed card: `manage_url` (cancel or change the card with the license key)
   and `support_url`. A key can be active on up to 3 devices; `license_status` shows when it is paid until.

Never invent a license key or retry activation with variations of one.
