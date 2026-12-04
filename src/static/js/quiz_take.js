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

  if (!timerBox || !form) return;

  const attemptId = timerBox.dataset.attemptId;
  let remainingSeconds = parseInt(timerBox.dataset.remainingSeconds, 10) || 0;
  let isSubmitted = false;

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
        if (typeof data.remaining_seconds === "number") {
          remainingSeconds = data.remaining_seconds;
        }
      } catch (_err) {
        badge.textContent = "Save failed";
        showBanner("Network error while saving answer. Please retry.", "error");
      }
    });
  });

  // 3. Submit Quiz with Double-Submit Lock (FR-13 & NFR-01)
  async function submitQuiz(isAuto) {
    if (isSubmitted) return;
    isSubmitted = true;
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
          data.message || "Quiz submitted successfully.",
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
    submitQuiz(false);
  });
})();
