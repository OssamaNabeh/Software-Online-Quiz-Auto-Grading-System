/**
 * Quiz-Taking Client Script (FR-12 Countdown & Autosave, FR-13 / NFR-01 Submit Lock,
 * NFR-03 Graceful Error Handling via Notification Toasts).
 * Sends X-CSRF-Token header on every POST request to match Person A's CSRF protection.
 */

(function () {
  // -------------------------------------------------------------------------
  // NFR-03: Reusable accessible toast notifications (zero crashes on errors)
  // -------------------------------------------------------------------------
  function getToastContainer() {
    let container = document.getElementById("toast-container");
    if (!container) {
      container = document.createElement("div");
      container.id = "toast-container";
      container.className = "toast-container";
      container.setAttribute("aria-live", "polite");
      container.setAttribute("aria-atomic", "true");
      document.body.appendChild(container);
    }
    return container;
  }

  function showToast(message, type = "info", durationMs) {
    const container = getToastContainer();
    const toast = document.createElement("div");
    toast.className = `js-toast js-toast-${type}`;
    toast.setAttribute("role", type === "error" ? "alert" : "status");

    const text = document.createElement("span");
    text.textContent = message;

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "js-toast-close";
    closeBtn.setAttribute("aria-label", "Dismiss notification");
    closeBtn.textContent = "×";
    closeBtn.addEventListener("click", () => toast.remove());

    toast.appendChild(text);
    toast.appendChild(closeBtn);
    container.appendChild(toast);

    const ttl = typeof durationMs === "number" ? durationMs : type === "error" ? 6000 : 4000;
    if (ttl > 0) {
      setTimeout(() => {
        if (toast.parentNode) toast.remove();
      }, ttl);
    }
    return toast;
  }

  window.showToast = showToast;

  async function safeParseJson(res) {
    try {
      return await res.json();
    } catch (_err) {
      return {};
    }
  }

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
  const csrfToken = timerBox.dataset.csrfToken || "";
  const questionCards = Array.from(document.querySelectorAll(".question-card"));
  let remainingSeconds = parseInt(timerBox.dataset.remainingSeconds, 10) || 0;
  let isSubmitting = false;
  let isSubmitted = false;

  // NFR-03: Friendly offline/online status toasts
  window.addEventListener("offline", () => {
    showToast("Network connection lost, please try again.", "error");
  });
  window.addEventListener("online", () => {
    showToast("Connection restored. You may continue your quiz.", "success");
  });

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
    if (!banner) return;
    banner.textContent = message;
    banner.className = `banner ${type}`;
  }

  function setInputsDisabled(disabled) {
    document.querySelectorAll(".answer-input").forEach((input) => {
      input.disabled = disabled;
    });
    if (submitBtn) {
      submitBtn.disabled = disabled;
      submitBtn.setAttribute("aria-busy", disabled ? "true" : "false");
    }
    if (confirmSubmitBtn) confirmSubmitBtn.disabled = disabled;
    if (cancelSubmitBtn) cancelSubmitBtn.disabled = disabled;
  }

  function tickTimer() {
    countdownEl.textContent = formatTime(remainingSeconds);
    if (remainingSeconds <= 60) timerBox.classList.add("warning");
    if (remainingSeconds <= 0) {
      clearInterval(timerInterval);
      if (!isSubmitted && !isSubmitting) submitQuiz(true);
      return;
    }
    remainingSeconds -= 1;
  }

  tickTimer();
  const timerInterval = setInterval(tickTimer, 1000);

  document.querySelectorAll(".answer-input").forEach((input) => {
    input.addEventListener("change", async () => {
      if (isSubmitted || isSubmitting) return;
      const qqId = input.dataset.qqId;
      const badge = document.getElementById(`save-badge-${qqId}`);
      const selected = Array.from(
        document.querySelectorAll(`input[name="q_${qqId}"]:checked`)
      ).map((el) => el.value);

      if (badge) {
        badge.textContent = "Saving...";
        badge.className = "save-badge saving";
      }

      try {
        const res = await fetch(`/attempts/${attemptId}/answer`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRF-Token": csrfToken,
          },
          body: JSON.stringify({
            quiz_question_id: Number(qqId),
            selected_options: selected,
          }),
        });
        const data = await safeParseJson(res);
        if (!res.ok) {
          const errMsg = data.error || "Could not save answer. Please try again.";
          if (badge) {
            badge.textContent = "Save failed";
            badge.className = "save-badge error";
          }
          showBanner(errMsg, "error");
          showToast(errMsg, "error");
          if (res.status === 409) {
            isSubmitted = true;
            setInputsDisabled(true);
          }
          return;
        }
        if (badge) {
          badge.textContent = "Saved";
          badge.className = "save-badge saved";
        }
        updateNavigatorProgress();
        if (typeof data.remaining_seconds === "number") {
          remainingSeconds = data.remaining_seconds;
        }
      } catch (_err) {
        if (badge) {
          badge.textContent = "Save failed";
          badge.className = "save-badge error";
        }
        const netMsg = "Network connection lost, please try again.";
        showBanner(netMsg, "error");
        showToast(netMsg, "error");
      }
    });
  });

  // NFR-01: Single-flight double-submission guard
  async function submitQuiz(isAuto) {
    if (isSubmitted || isSubmitting) return;
    isSubmitting = true;
    if (confirmModal) confirmModal.classList.add("hidden");
    setInputsDisabled(true);
    if (submitBtn) {
      submitBtn.textContent = isAuto ? "Time Expired — Submitting..." : "Submitting...";
    }

    try {
      const res = await fetch(`/attempts/${attemptId}/submit`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrfToken,
        },
      });
      const data = await safeParseJson(res);
      if (res.ok) {
        isSubmitted = true;
        clearInterval(timerInterval);
        const okMsg = data.message || "Answers received.";
        showBanner(okMsg, "success");
        showToast(okMsg, "success");
        if (submitBtn) {
          submitBtn.textContent = "Submitted";
          submitBtn.setAttribute("aria-busy", "false");
        }
      } else {
        const errMsg = data.error || "Submission failed. Please try again.";
        showBanner(errMsg, "error");
        showToast(errMsg, "error");
        if (res.status === 409) {
          isSubmitted = true;
        } else {
          isSubmitting = false;
          setInputsDisabled(false);
          if (submitBtn) submitBtn.textContent = "Submit Quiz";
        }
      }
    } catch (_err) {
      isSubmitting = false;
      setInputsDisabled(false);
      if (submitBtn) submitBtn.textContent = "Submit Quiz";
      const netMsg = "Network connection lost, please try again.";
      showBanner(netMsg, "error");
      showToast(netMsg, "error");
    }
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (isSubmitted || isSubmitting) return;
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
      if (!isSubmitting && confirmModal) confirmModal.classList.add("hidden");
    });
  }
  if (confirmSubmitBtn) {
    confirmSubmitBtn.addEventListener("click", () => {
      if (isSubmitted || isSubmitting) return;
      submitQuiz(false);
    });
  }
})();
