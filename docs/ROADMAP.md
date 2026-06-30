> 🤖 Auto-generated from `~/Repos/courier`. Don't hand-edit — a launchd
> agent sweeps this file like a Roomba every 15 minutes, and your edits
> will end up in the dust bin along with the cheerios. Instead:
> - Planned rows → edit `docs/roadmap-planned.yaml`
> - Shipped rows → update `CHANGELOG.md` (you do this per release anyway)
> - Bugs / enhancements → [open or close a GitHub issue](https://github.com/iamdadzilla/courier/issues)
>
> Last regenerated: 2026-06-28 23:31 UTC

# Courier MCP — Feature Roadmap (v0.8.4)

## Shipped

| Version | Date | Tools |
|---------|------|-------|
| ✅ v0.8.4 | 2026-06-10 | _(no new tools)_ |
| ✅ v0.8.3 | 2026-06-10 | _(no new tools)_ |
| ✅ v0.8.2 | 2026-06-10 | _(no new tools)_ |
| ✅ v0.8.1 | 2026-06-10 | _(no new tools)_ |
| ✅ v0.8.0 | 2026-06-10 | _(no new tools)_ |
| ✅ v0.7.0 | 2026-06-10 | _(no new tools)_ |
| ✅ v0.6.0 | 2026-05-29 | `email_search`, `email_drafts`, `contact_lookup`, `contact_search` |
| ✅ v0.5.5 | 2026-04-29 | `email_archive` |
| ✅ v0.5.4 | 2026-04-28 | _(no new tools)_ |
| ✅ v0.5.3 | 2026-04-28 | _(no new tools)_ |
| ✅ v0.5.2.1 | 2026-04-22 | _(no new tools)_ |
| ✅ v0.5.2 | 2026-04-22 | _(no new tools)_ |
| ✅ v0.5.1 | 2026-04-22 | `email_inbox` |
| ✅ v0.5.0 | 2026-04-21 | `calendar_update`, `calendar_delete`, `calendar_move` |
| ✅ v0.4.1 | 2026-04-19 | `calendar_free_both` |
| ✅ v0.4.0 | 2026-04-19 | `email_sent_since`, `email_thread_digest`, `email_forward`, `calendar_rsvp` |
| ✅ v0.3.3 | 2026-04-17 | _(no new tools)_ |
| ✅ v0.3.2 | 2026-04-17 | _(no new tools)_ |
| ✅ v0.3.1 | 2026-04-17 | _(no new tools)_ |
| ✅ v0.3.0 | 2026-04-17 | _(no new tools)_ |
| ✅ v0.2.0 | 2026-04-16 | _(no new tools)_ |
| ✅ v0.1.0 | 2026-04-13 | _(no new tools)_ |

## Planned

### 📋 v0.9 — Trust levels — graduated agent autonomy
_Target: TBD_

- **Configurable trust levels: read / file / correspond / manage** (infra) — Server-side capability gating beneath the model — tier-filtered list_tools, loud denials, agent cannot self-escalate, setup defaults to 'file'. Spec at docs/superpowers/specs/2026-06-10-courier-v0.9-trust-levels.md. Tiers mirror how Courier's own operators extended autonomy over two months of production use.
- **Tier modifiers — outbound send allowlist + daily send cap** (infra) — Stretch; may slip to v0.9.x

### 📋 v0.10 — Docs / first-run polish
_Target: TBD_

- **mkdocs documentation site** (infra)
- **courier setup UX improvements** (infra)
- **README security / threat-model section** (infra)

### 📋 v1.0 — Public announcement
_Target: TBD_

- **HN Show + blog post ("Your AI Agent Deserves Its Own Email Client")** (infra)

## Open Enhancements

- 💡 **Fake JMAP harness + replay mode** (infra)
- 💡 **Exponential backoff on JMAP/CalDAV network errors** (infra)
- 💡 **Per-occurrence recurrence editing (RECURRENCE-ID overrides)** (calendar) — [#50](https://github.com/iamdadzilla/courier/issues/50)
- 💡 **iTIP REQUEST follow-ups — SEQUENCE bump on update, CANCEL on delete** (calendar)
- 💡 **Triage calibration wizard** (email) — [#5](https://github.com/iamdadzilla/courier/issues/5)
- 💡 **Gmail / Workspace provider** (multi-account) — [#2](https://github.com/iamdadzilla/courier/issues/2)
- 💡 **iCloud provider** (multi-account) — [#3](https://github.com/iamdadzilla/courier/issues/3)
- 💡 **Exchange / Graph provider** (multi-account) — [#1](https://github.com/iamdadzilla/courier/issues/1)
