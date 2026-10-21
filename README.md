# Samridh

**An autonomous agent that does the whole job hunt for you: find roles, apply, reach the founders, and keep track of every reply.**

Job hunting is a volume problem wrapped in an honesty problem. Samridh handles the volume, and refuses to compromise on the honesty: it answers only from your profile and resume, and it never invents a skill, a number or an employer.

> Built and used in anger: in its first weeks it screened **21,000+ job listings**, sent **2,000+ personalised emails to 1,600+ companies**, submitted **100+ applications**, and tracked every reply, rejection and bounce in one dashboard.

---

## What it does

| | |
|---|---|
| **Finds roles everywhere** | Y Combinator job pages and the YC company directory, Hacker News "Who is hiring", LinkedIn, public ATS boards (Ashby, Greenhouse, Lever, Workable and more), VC and accelerator portfolios. |
| **Goes to the source** | For every company it looks for the real careers page or hiring board first, so the application lands where the company actually reads it. |
| **Applies for you** | A Playwright form-filler completes application forms, uploads a resume tailored to the job, answers questions from your profile, and stops cleanly at anything it can't answer truthfully. |
| **Reaches the founders** | Finds founders and hiring inboxes from public sources, verifies each address over SMTP before sending, and writes a short personalised line about what the company really builds. |
| **Tracks everything** | A local dashboard shows applications, outreach, replies, rejections, bounces and follow-ups due. |
| **Protects your sender reputation** | Rolling 24-hour send cap, verified addresses first, guessed addresses held back, and automatic bounce tracking. |

## How it works

```
 sources ──► filters & scoring ──► resolve careers page ──► apply (Playwright)
   │                                       │                       │
   │                                       └──► founders / HR ─────┤
   ▼                                              │                ▼
 YC · HN · LinkedIn                       verify address       SQLite + dashboard
 ATS boards · VC portfolios               personalise          replies · bounces · follow-ups
                                          send (SMTP)
```

- **Sources** are pluggable: add a portfolio URL or job board and the pipeline picks it up.
- **Filters** drop roles that don't fit (seniority, location, sponsorship phrases) before anything is spent on them.
- **Resume tailoring** rewrites only the skills block to match the job, from skills already in your resume. Nothing is invented.
- **Outreach** uses your own template; only the name, company and one factual sentence about the company change.
- **Inbox tracker** reads your mailbox (IMAP) and classifies replies, rejections, interview invites and bounces.

## Principles

1. **Truth over volume.** Answers come from your profile and resume. If a required question has no grounded answer, the application pauses for you.
2. **Verify before you send.** Addresses are checked over SMTP; low-confidence guesses are capped or held back.
3. **Never spam.** Daily limits, per-company limits, and a cap that follows Gmail's rolling 24-hour window.
4. **You stay in charge.** CAPTCHAs, logins and judgement calls are yours. The agent hands them back.

## Quick start

```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
playwright install chromium

copy .env.example .env                 # add your SMTP app password and API key
copy profile.example.yaml profile.yaml # your details and search preferences
# put your resume PDF(s) in data/

python -m jobagent serve               # dashboard at http://localhost:8765
python -m jobagent daemon              # runs the loops (hunt, apply, outreach, inbox)
```

Useful commands: `apply-url <link>`, `outreach-send`, `yc-outreach`, `accel-outreach`, `inbox`, `assist` (finish a CAPTCHA by hand).

## Stack

Python · Playwright · SQLite (WAL) · OpenAI-compatible LLMs · Chroma (RAG over your resume) · SMTP/IMAP · a tiny local web dashboard · optional Chrome extension that fills any form from your profile.

## Status

Working and in daily use. It is a personal automation project: configuration lives in `.env` and `profile.yaml`, and nothing personal ships in this repository. Contributions and ideas are welcome.

---

*If it saves you a week of copy-pasting into application forms, it did its job.*
