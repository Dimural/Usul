# Usul Build Specification (MVP v1)

Status: Build-ready specification  
Source: PRD v1.0 (Feb 2026)  
Product: Usul (working title)

## 1. Product Definition

Usul is a LeetCode-style Islamic knowledge platform where users solve structured problems and track mastery over time.

Core rule: this is a problem-solving system, not a quiz app.

### 1.1 In-Scope (MVP, 8 weeks)
- Authentication (email/password + OAuth provider)
- Problem browsing and solving (Easy/Medium/Hard)
- Submission engine with pass/fail validation
- Heatmap activity tracking
- Profile metrics and streaks
- Badge awarding
- Editorial unlock after solve
- Initial seeded catalog of 100 curated problems

### 1.2 Out-of-Scope (MVP)
- AI semantic grading
- Audio Tajweed detection
- Discussions/comments
- Contests
- Full ELO ladder (basic ranking only in MVP)

## 2. Product Principles

### 2.1 Must-Have Learning Behavior
- High cognitive load problem types (reconstruction, constraint reasoning, error detection, fiqh scenarios).
- No child-style gamification.
- No low-effort MCQ-only design.

### 2.2 UX Pillars
- Dark mode default.
- Problem-first layout.
- Fast interaction loop: read -> solve -> submit -> feedback.
- Professional visual language (LeetCode-like minimalism).

## 3. Proposed Tech Stack

## 3.1 Frontend
- Next.js (App Router, TypeScript)
- Tailwind CSS
- React Query for server state
- Markdown renderer for problem/editorial content

## 3.2 Backend
- FastAPI (Python 3.12+, async)
- PostgreSQL 16 (primary data store)
- Redis (streak counters + short-term caching + queue support if needed)
- SQLAlchemy + Alembic migrations

## 3.3 Infra (MVP)
- Docker Compose for local dev
- Managed Postgres + Redis in production
- Object storage optional for static assets
- Observability: OpenTelemetry + structured logs

## 4. Functional Requirements

## 4.1 Problem System

Each problem includes:
- `title`
- `difficulty` (`easy|medium|hard`)
- `tags[]`
- `description_markdown`
- `constraints_markdown`
- `input_format`
- `output_format`
- `validation_type` (`exact|multi_answer|ordered_sequence`)
- `validator_config` (JSON)
- `editorial_markdown`

### 4.1.1 Validator Types (MVP)
- `exact`: normalized user text must equal one accepted answer.
- `multi_answer`: normalized user text must match any accepted answer in answer pool.
- `ordered_sequence`: user submits sequence; order must match canonical order.

Normalization in MVP:
- trim whitespace
- collapse repeated spaces
- lowercase Latin text
- optional punctuation stripping (configurable per problem)

## 4.2 Submission Flow
1. User submits answer.
2. Backend loads problem validator config.
3. Normalize and validate.
4. Create submission record (`accepted` or `rejected`).
5. On first accepted solve for that user/problem:
- create solve record
- update streak/activity
- recompute user aggregates
- unlock editorial
- evaluate badge grants
6. Return result payload (pass/fail + metadata).

## 4.3 Profile and Progress

Profile must expose:
- Total solved
- Easy/Medium/Hard solved counts
- Current streak + longest streak
- Rank score (MVP simple points formula)
- Per-tag solved counts
- Badge list

MVP rank score formula:
- Easy = 1 point
- Medium = 3 points
- Hard = 6 points
- Rank = sorted by total points then earliest account creation

## 4.4 Heatmap

Daily activity is solved-problem count per UTC date.

Rules:
- Count first accepted solve per problem only.
- Multiple unique solves in one day increase intensity.
- Feed UI with date/value tuples for the last 365 days.

## 4.5 Badges (MVP Rules)

Initial badge set:
- `tafsir_thinker`: solve >=50 Tafsir-tagged problems
- `hafiz_mode`: solve >=100 Quran-tagged problems
- `streak_30`: 30-day streak
- `hard_solver_25`: solve >=25 Hard problems

Badges are granted idempotently.

## 5. Data Model (PostgreSQL)

## 5.1 Core Tables

```sql
create table users (
  id uuid primary key,
  email text unique not null,
  password_hash text,
  oauth_provider text,
  oauth_subject text,
  display_name text not null,
  created_at timestamptz not null default now()
);

create table problems (
  id uuid primary key,
  slug text unique not null,
  title text not null,
  difficulty text not null check (difficulty in ('easy','medium','hard')),
  description_markdown text not null,
  constraints_markdown text,
  input_format text not null,
  output_format text not null,
  validation_type text not null check (validation_type in ('exact','multi_answer','ordered_sequence')),
  validator_config jsonb not null,
  editorial_markdown text not null,
  is_published boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table tags (
  id uuid primary key,
  name text unique not null
);

create table problem_tags (
  problem_id uuid references problems(id) on delete cascade,
  tag_id uuid references tags(id) on delete cascade,
  primary key (problem_id, tag_id)
);

create table submissions (
  id uuid primary key,
  user_id uuid not null references users(id) on delete cascade,
  problem_id uuid not null references problems(id) on delete cascade,
  raw_answer text not null,
  normalized_answer text not null,
  status text not null check (status in ('accepted','rejected')),
  feedback text,
  submitted_at timestamptz not null default now()
);

create table solves (
  user_id uuid not null references users(id) on delete cascade,
  problem_id uuid not null references problems(id) on delete cascade,
  first_accepted_submission_id uuid not null references submissions(id),
  solved_at timestamptz not null,
  primary key (user_id, problem_id)
);

create table activity_logs (
  user_id uuid not null references users(id) on delete cascade,
  activity_date date not null,
  solve_count integer not null default 0,
  primary key (user_id, activity_date)
);

create table badges (
  id uuid primary key,
  code text unique not null,
  name text not null,
  description text not null
);

create table user_badges (
  user_id uuid not null references users(id) on delete cascade,
  badge_id uuid not null references badges(id) on delete cascade,
  awarded_at timestamptz not null default now(),
  primary key (user_id, badge_id)
);
```

## 5.2 Recommended Indexes

```sql
create index idx_problems_difficulty on problems(difficulty) where is_published = true;
create index idx_problem_tags_tag_id on problem_tags(tag_id);
create index idx_submissions_user_time on submissions(user_id, submitted_at desc);
create index idx_submissions_problem_time on submissions(problem_id, submitted_at desc);
create index idx_solves_user_time on solves(user_id, solved_at desc);
create index idx_activity_user_date on activity_logs(user_id, activity_date desc);
```

## 6. API Contract (v1)

Base path: `/api/v1`

## 6.1 Auth
- `POST /auth/register`
- `POST /auth/login`
- `POST /auth/oauth/{provider}/callback`
- `POST /auth/logout`
- `GET /auth/me`

## 6.2 Problems
- `GET /problems?difficulty=&tag=&status=unsolved|solved&page=`
- `GET /problems/{slug}`
- `GET /problems/{slug}/editorial` (requires solved)

## 6.3 Submissions
- `POST /problems/{slug}/submit`
Request:
```json
{ "answer": "user answer text" }
```
Response:
```json
{
  "status": "accepted",
  "first_solve": true,
  "feedback": "Matched expected sequence.",
  "submitted_at": "2026-02-19T13:35:22Z"
}
```
- `GET /problems/{slug}/submissions?limit=20`

## 6.4 Profile and Stats
- `GET /users/{handle}`
- `GET /users/{handle}/heatmap?days=365`
- `GET /users/{handle}/badges`
- `GET /leaderboard?period=all|monthly`

## 7. Validation Engine Specification

## 7.1 `validator_config` Examples

Exact match:
```json
{
  "accepted_answers": ["allah is patient with the steadfast"],
  "strip_punctuation": true
}
```

Multi-answer:
```json
{
  "accepted_answers": ["answer a", "answer b", "answer c"],
  "strip_punctuation": true
}
```

Ordered sequence:
```json
{
  "canonical_sequence": ["fragment_1", "fragment_2", "fragment_3"],
  "delimiter": ","
}
```

## 7.2 Determinism Requirement
- Validator output must be deterministic for identical input/config.
- Each validation stores the normalized answer for auditability.

## 8. Frontend Screen Requirements

## 8.1 Problem List
- Filters: difficulty, tags, solved status
- Sort: newest, most solved, difficulty
- Cards show: title, tags, difficulty, acceptance rate (optional MVP+)

## 8.2 Problem Detail
- Problem statement first
- Input area + submit action pinned
- Submission result panel with attempt history
- Editorial tab locked until solve

## 8.3 Profile
- Total solved, breakdown by difficulty
- Streak widgets
- Badges section
- Heatmap panel (365 days)

## 8.4 Leaderboard
- Rank, user, score, solved totals
- Filter by period (all-time monthly)

## 9. Non-Functional Requirements

- API p95 response time < 300ms for core read endpoints
- Mobile responsive (>=360px width)
- Authentication security:
- hashed passwords (Argon2id)
- short-lived JWT access + refresh token rotation
- audit log for auth events
- Content authenticity workflow:
- problems created from verified sources only
- scholar-review flag before publishing (admin backoffice can be basic in MVP)

## 10. Content Pipeline (100 Initial Problems)

Required metadata per problem:
- source references
- category + tag mapping
- difficulty calibration notes
- validator config
- editorial explanation

Publishing states:
- `draft -> review -> approved -> published`

MVP can keep simple admin interface or SQL seed workflow, but `review` and `approved` states must exist.

## 11. Delivery Plan (8 Weeks)

## Week 1
- Repo scaffolding (frontend/backend)
- DB schema + migrations
- Auth foundation

## Week 2
- Problem CRUD (internal)
- Problem listing + filtering API
- Seed first 20 problems

## Week 3
- Submission engine v1 (exact + multi-answer)
- Attempt history UI

## Week 4
- Ordered-sequence validator
- First-solve logic + solves table
- Editorial unlock flow

## Week 5
- Heatmap aggregation + API
- Profile metrics aggregation endpoints

## Week 6
- Badge evaluator job/service
- Leaderboard endpoint + UI

## Week 7
- Performance pass (indexes/cache)
- Security hardening + auth QA
- Content import to 100 problems

## Week 8
- End-to-end QA + bug fixing
- Analytics/KPI instrumentation
- Deployment + launch checklist

## 12. Acceptance Criteria (MVP Exit)

- User can register/login and solve problems.
- Submission returns deterministic pass/fail for supported validators.
- First accepted solve updates profile stats and heatmap same request cycle.
- Editorial is inaccessible before solve and accessible after first solve.
- Profile displays solved totals, streak, badges, and 365-day heatmap.
- System serves core read requests under p95 300ms in staging load test.
- 100 scholar-reviewed problems are published.

## 13. Open Decisions With Default Recommendations

1. Multiple textual formats allowed?
- Recommendation: Yes, via normalized matching and accepted-answer arrays.

2. Arabic-only input or transliteration allowed?
- Recommendation: Allow both in MVP; enforce per-problem via validator config.

3. AI semantic validation in MVP?
- Recommendation: No. Keep deterministic non-AI validators for v1 and add semantic scoring in v2.

## 14. MVP Definition of Done

MVP is complete when the platform behaves like a structured problem-solving system with measurable progression, not a quiz interface.  
The release is blocked if problem formats drift into low-effort MCQ-only patterns.
