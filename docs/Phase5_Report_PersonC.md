# Phase 5 Report Contribution — Member C (Osama)

> Covers: **Student User Documentation**, **NFR-01 & NFR-03 Verification**, **FR-16 / FR-17 / FR-19 Implementation Notes**, and **Automated Test & Coverage Summary**.

---

## 1. Student User Documentation

### 1.1 Logging In and Viewing Available Quizzes
1. Open the Online Quiz System login page (`/login`) and sign in with your university email and password.
2. You are taken to **My Quizzes** (`/student/dashboard`), which lists only published quizzes belonging to courses you are enrolled in.
3. Use the status filter bar (**All**, **Upcoming**, **Available**, **In progress**, **Completed**) to locate a quiz.
   - **Available**: The quiz window is open and you are eligible to start (either your first attempt or an instructor-authorized extra attempt).
   - **In progress**: You already started the quiz and still have time remaining; click **Resume** to return with your saved answers and original countdown.
   - **Attempt used / Completed**: Your attempt has been finalized. If you need another attempt (e.g., due to a technical issue), contact your instructor.

### 1.2 Taking a Quiz (Countdown, Navigator & Autosave)
1. Click **Start** on an available quiz. The server starts your attempt and calculates a fixed deadline (`started_at + duration_minutes`).
2. The **Time Remaining** countdown stays visible at the top of the screen and turns red in the final 60 seconds. Refreshing the page or re-logging in does not reset the timer.
3. Use the **Question Navigator** at the top to jump directly to any question and track how many questions are answered (green pills indicate answered questions).
4. Every time you select or change an answer (Single Choice, Multiple Select, or True/False), it is **automatically saved** to the server; the question badge updates from *Saving...* to *Saved*.
5. If your internet connection drops while answering, a friendly red notification toast appears (*"Network connection lost, please try again."*) without losing your page state; once reconnected, a confirmation toast appears and you can continue.

### 1.3 Submitting and Viewing Results
1. Click **Submit Quiz**. A confirmation dialog shows how many questions (if any) remain unanswered.
2. Click **Confirm & submit**. The submit button disables immediately and displays *Submitting...* to prevent duplicate submissions.
3. If the countdown reaches `00:00`, the system automatically submits all saved answers at the exact deadline.
4. Once submitted, answers are locked and graded automatically. Results remain **hidden** until your instructor explicitly releases them, after which your released scores appear on your results view.

---

## 2. Non-Functional Requirement Verification (NFR-01 & NFR-03)

| NFR ID | Requirement | Verification Procedure | Observed Result | Status |
|---|---|---|---|---|
| **NFR-01: Double Submission Prevention** | Disable the Submit button immediately on click to prevent multiple submissions and duplicate backend requests. | 1. Client-side: `quiz_take.js` enforces a single-flight `isSubmitting` lock, disables `#submit-btn`, `#confirm-submit-btn`, `#cancel-submit-btn`, and all `.answer-input` controls immediately on click, and sets `aria-busy="true"`.<br>2. Server-side: `POST /attempts/<id>/submit` performs an atomic conditional `UPDATE ... WHERE status = 'IN_PROGRESS'`; replayed requests return `already_submitted: true` without creating duplicate grades. Verified in `tests/test_attempts.py`. | Rapid repeated clicks emit at most one `POST /attempts/<id>/submit` request; replayed API calls are idempotent and produce exactly one immutable `Grade` row. | **PASS** |
| **NFR-03: Graceful Error Handling** | Display friendly notification toasts/alerts for network and validation errors without crashing the UI or exposing stack traces. | 1. Client-side: `quiz_take.js` wraps every `fetch` and JSON parse (`safeParseJson`), listens for `offline`/`online` events, and displays accessible `role="alert"` notification toasts (`showToast`) with *"Network connection lost, please try again."* on network failure while preserving page structure and re-enabling retry if submission did not complete.<br>2. Server-side: JSON endpoints return structured `{"error": "..."}` responses with appropriate 4xx status codes (never raw tracebacks). Verified in `tests/test_attempts.py`. | Simulated offline/error states display clean dismissible toasts with zero console or UI crashes. | **PASS** |

---

## 3. Part C API & Model Integration Contract (for Members A & B)

- **Derived Grade Queries (`src/app/models/attempt.py`):**
  - `first_grade(quiz_id, student_id)`, `latest_grade(quiz_id, student_id)`, `best_grade(quiz_id, student_id)`, `official_grade(quiz_or_id, student_id)` (also available as classmethods on `Grade`).
  - ORM `before_update` and `before_delete` listeners enforce `ImmutableRecordError` on finalized `QuizAttempt`, `Grade`, graded `Answer`, and `AttemptAuthorization` deletion (FR-16 & FR-17).
- **Result Visibility (`src/app/models/visibility.py`):**
  - `ResultVisibilitySetting.is_released(grade)` and `ResultVisibilitySetting.shows_answer_feedback(grade)` (used by Member A for FR-20).
- **Instructor Endpoints (`src/app/controllers/attempt_controller.py`):**
  - `POST /quizzes/<quiz_id>/authorizations`, `GET /quizzes/<quiz_id>/authorizations`, `POST /authorizations/<authorization_id>/revoke` (FR-16).
  - `GET /quizzes/<quiz_id>/students/<student_id>/history` (FR-17).
  - `POST /quizzes/<quiz_id>/visibility`, `POST /quizzes/<quiz_id>/results/release`, `POST /quizzes/<quiz_id>/results/hide`, `GET /quizzes/<quiz_id>/visibility` (FR-19, used by Member B's results page).

---

## 4. Automated Test Results & Coverage Summary

All **50 / 50** automated tests pass on the `osama` branch (`pytest -q`: 50 passed, 0 failed).

### 4.1 Test Suite Breakdown
| Test File | Owner | Scope / Requirements | Tests | Result |
|---|---|---|---|---|
| `tests/test_attempts.py` | C (Osama) | FR-11, FR-12, FR-13, FR-14, FR-15, NFR-01, NFR-03 | 5 | **PASS (5/5)** |
| `tests/test_grading.py` | C (Osama) | FR-14 Strategy pattern (Single, Multiple, T/F) | 4 | **PASS (4/4)** |
| `tests/test_authorizations_history.py` | C (Osama) | FR-16 (grant/revoke/RBAC), FR-17 (history, derived grades, immutability) | 5 | **PASS (5/5)** |
| `tests/test_visibility.py` | C (Osama) | FR-19 (default hidden, release/hide all & per-student, cutoff, RBAC) | 4 | **PASS (4/4)** |
| `tests/test_auth.py` | A (Eman) | FR-01, NFR-02 | 14 | **PASS (14/14)** |
| `tests/test_courses.py` | A (Eman) | FR-04 | 7 | **PASS (7/7)** |
| `tests/test_dashboard.py` | A (Eman) | FR-02, FR-10 | 5 | **PASS (5/5)** |
| `tests/test_rbac.py` | A (Eman) | FR-02 | 6 | **PASS (6/6)** |
| **Total (Part C)** | **C (Osama)** | **FR-11 – FR-17, FR-19, NFR-01, NFR-03** | **18** | **18 / 18 PASS** |
| **Total (Current Suite)** | **A + C** | **All merged suites (before B's 3 new files)** | **50** | **50 / 50 PASS** |

### 4.2 Statement Coverage (Part C Modules & Overall)
| Module | Executed / Executable Statements | Coverage |
|---|---|---|
| `src/app/strategies/grading_strategy.py` | 24 / 25 | **96.0%** |
| `src/app/controllers/grading_controller.py` | 37 / 40 | **92.5%** |
| `src/app/models/visibility.py` | 33 / 36 | **91.7%** |
| `src/app/models/attempt.py` | 96 / 105 | **91.4%** |
| `src/app/controllers/attempt_controller.py` | 271 / 354 | **76.6%** |
| **Part C Combined Backend Modules** | **461 / 560** | **82.3%** |
| **Overall `src/app/` (before Member B's quiz/question tests)** | **1090 / 1573** | **69.3%** |
