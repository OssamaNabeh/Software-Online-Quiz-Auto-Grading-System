/**
 * Quiz-Taking Client Script (FR-12 Countdown & Autosave, FR-13 / NFR-01 Submit Lock).
 * Note: The server clock is always the source of truth; this timer is synced from
 * `data-remaining-seconds` returned by the server.
 */

(function () {
  const timerBox = document.getElementById("timer-box");
  const countdownEl = document.getElementById("countdown");
  const form = document.getElementById("quiz-form");
  const submitBtn = document.getElementById("submit-btn");
  const banner = document.getElementById("status-banner");
  const navProgress = document.getElementById("nav-progress");
  const confirmModal = document.getElementById("confirm-modal");
  const confirmMessage = document.getElementById("confirm-message");
  const cancelSubmitBtn = document.getElementById("cancel-submit-btn");
  const confirmSubmitBtn = document.getElementById("confirm-submit-btn");

  if (!timerBox || !form) return;

  const attemptId = timerBox.dataset.attemptId;
  const questionCards = Array.from(document.querySelectorAll(".question-card"));
  let remainingSeconds = parseInt(timerBox.dataset.remainingSeconds, 10) || 0;
  let isSubmitted = false;

  function updateNavigatorProgress() {
    let answeredCount = 0;
    questionCards.forEach((card) => {
      const qqId = card.dataset.qqId;
      const checked = document.querySelectorAll(`input[name="q_${qqId}"]:checked`).length;
      const pill = document.getElementById(`nav-pill-${qqId}`);
      if (checked > 0) {
        answeredCount += 1;
        if (pill) pill.classList.add("answered");
      } else if (pill) {
        pill.classList.remove("answered");
      }
    });
    if (navProgress) {
      navProgress.textContent = `Answered: ${answeredCount} of ${questionCards.length}`;
    }
    return questionCards.length - answeredCount;
  }

  updateNavigatorProgress();

  function formatTime(totalSeconds) {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }

  function showBanner(message, type) {
    banner.textContent = message;
    banner.className = `banner ${type}`;
  }

  function lockAllInputs() {
    document.querySelectorAll(".answer-input").forEach((input) => {
      input.disabled = true;
    });
    submitBtn.disabled = true;
  }

  // 1. Live Countdown Timer (FR-12)
  function tickTimer() {
    countdownEl.textContent = formatTime(remainingSeconds);
    if (remainingSeconds <= 60) {
      timerBox.classList.add("warning");
    }
    if (remainingSeconds <= 0) {
      clearInterval(timerInterval);
      if (!isSubmitted) {
        submitQuiz(true);
      }
      return;
    }
    remainingSeconds -= 1;
  }

  tickTimer();
  const timerInterval = setInterval(tickTimer, 1000);

  // 2. Instant Autosave on every answer change (FR-12)
  document.querySelectorAll(".answer-input").forEach((input) => {
    input.addEventListener("change", async () => {
      if (isSubmitted) return;

      const qqId = input.dataset.qqId;
      const badge = document.getElementById(`save-badge-${qqId}`);
      const selected = Array.from(
        document.querySelectorAll(`input[name="q_${qqId}"]:checked`)
      ).map((el) => el.value);

      badge.textContent = "Saving...";
      badge.className = "save-badge saving";

      try {
        const res = await fetch(`/api/attempts/${attemptId}/answer`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            quiz_question_id: Number(qqId),
            selected_options: selected,
          }),
        });
        const data = await res.json();

        if (!res.ok) {
          showBanner(data.error || "Could not save answer.", "error");
          if (res.status === 409) {
            isSubmitted = true;
            lockAllInputs();
          }
          return;
        }

        badge.textContent = "Saved";
        badge.className = "save-badge saved";
        updateNavigatorProgress();
        if (typeof data.remaining_seconds === "number") {
          remainingSeconds = data.remaining_seconds;
        }
      } catch (_err) {
        badge.textContent = "Save failed";
        showBanner("Network error while saving answer. Please retry.", "error");
      }
    });
  });

  // 3. Submit Quiz with Confirmation Dialog (FR-13 / UC-18) & Double-Submit Lock (NFR-01)
  async function submitQuiz(isAuto) {
    if (isSubmitted) return;
    isSubmitted = true;
    if (confirmModal) confirmModal.classList.add("hidden");
    lockAllInputs();
    submitBtn.textContent = isAuto ? "Time Expired — Submitting..." : "Submitting...";

    try {
      const res = await fetch(`/api/attempts/${attemptId}/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      const data = await res.json();
      clearInterval(timerInterval);

      if (res.ok) {
        showBanner(
          data.message || "Answers received.",
          "success"
        );
        submitBtn.textContent = "Submitted";
      } else {
        showBanner(data.error || "Submission failed.", "error");
      }
    } catch (_err) {
      showBanner("Network error during submission.", "error");
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (isSubmitted) return;
    const unanswered = updateNavigatorProgress();
    if (confirmModal && confirmMessage) {
      confirmMessage.textContent =
        unanswered > 0
          ? `You have ${unanswered} unanswered question(s). Are you sure you want to submit?`
          : "All questions are answered. Are you sure you want to submit?";
      confirmModal.classList.remove("hidden");
    } else {
      submitQuiz(false);
    }
  });

  if (cancelSubmitBtn) {
    cancelSubmitBtn.addEventListener("click", () => {
      confirmModal.classList.add("hidden");
    });
  }

  if (confirmSubmitBtn) {
    confirmSubmitBtn.addEventListener("click", () => {
      submitQuiz(false);
    });
  }
})();
