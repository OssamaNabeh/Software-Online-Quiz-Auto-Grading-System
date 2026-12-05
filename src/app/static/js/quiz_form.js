
let selectedQuestions = [];

async function api(url, method = "GET", data = null) {

    const options = {
        method,
        headers: {
            "Content-Type": "application/json"
        },
        credentials: "same-origin"
    };

    if (data !== null) {
        options.body = JSON.stringify(data);
    }

    const response = await fetch(url, options);
    const result = await response.json();

    if (!response.ok) {
        throw new Error(result.error || "Request failed");
    }

    return result;
}

const mode = document.getElementById("selectionMode");

mode.addEventListener("change", function() {

    document.getElementById("manualSection").hidden = this.value !== "manual";
    document.getElementById("generateSection").hidden = this.value !== "generate";
});

document.getElementById("loadQuestionsButton").addEventListener("click", async function() {

    const bankId = document.getElementById("manualBank").value;

    if (!bankId) {
        showQuizMessage("Please select a question bank", true);
        return;
    }

    try {

        const result = await api(`/question-banks/${bankId}`);
        const container = document.getElementById("availableQuestions");

        container.innerHTML = "";

        result.questions.forEach(question => {

            const row = document.createElement("div");
            row.className = "question-card";

            const checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.value = question.question_id;

            checkbox.addEventListener("change", function() {

                if (this.checked) {
                    selectedQuestions.push({
                        question_id: question.question_id,
                        points_override: null,
                        text: question.text
                    });
                } else {
                    selectedQuestions = selectedQuestions.filter(
                        q => q.question_id !== question.question_id
                    );
                }

                displaySelectedQuestions();
            });

            const label = document.createElement("label");
            label.textContent = question.text;

            row.append(checkbox, label);
            container.appendChild(row);
        });

    } catch (error) {
        showQuizMessage(error.message, true);
    }
});

function displaySelectedQuestions() {

    const container = document.getElementById("selectedQuestions");
    container.innerHTML = "";

    selectedQuestions.forEach((question, index) => {

        const row = document.createElement("div");
        row.className = "question-card";

        const title = document.createElement("span");
        title.textContent = `${index + 1}. ${question.text}`;

        const points = document.createElement("input");
        points.type = "number";
        points.min = "0.01";
        points.step = "0.01";
        points.placeholder = "Default points";

        points.addEventListener("change", function() {
            question.points_override = this.value ? Number(this.value) : null;
        });

        const up = document.createElement("button");
        up.textContent = "Up";
        up.disabled = index === 0;

        up.addEventListener("click", function() {
            [selectedQuestions[index - 1], selectedQuestions[index]] =
                [selectedQuestions[index], selectedQuestions[index - 1]];
            displaySelectedQuestions();
        });

        const down = document.createElement("button");
        down.textContent = "Down";
        down.disabled = index === selectedQuestions.length - 1;

        down.addEventListener("click", function() {
            [selectedQuestions[index], selectedQuestions[index + 1]] =
                [selectedQuestions[index + 1], selectedQuestions[index]];
            displaySelectedQuestions();
        });

        const remove = document.createElement("button");
        remove.textContent = "Remove";
        remove.className = "danger";

        remove.addEventListener("click", function() {
            selectedQuestions.splice(index, 1);
            displaySelectedQuestions();
        });

        row.append(title, points, up, down, remove);
        container.appendChild(row);
    });
}

function getQuizData() {

    const opensAt = document.getElementById("opensAt").value;
    const closesAt = document.getElementById("closesAt").value;

    if (!opensAt || !closesAt) {
        throw new Error("Opening and closing dates are required");
    }

    return {
        title: document.getElementById("quizTitle").value,
        description: document.getElementById("quizDescription").value,
        course_id: Number(document.getElementById("courseId").value),
        duration_minutes: Number(document.getElementById("duration").value),
        opens_at: new Date(opensAt).toISOString(),
        closes_at: new Date(closesAt).toISOString(),
        grade_policy: document.getElementById("gradePolicy").value,
        shuffle_questions: document.getElementById("shuffleQuestions").checked,
        mode: mode.value,
        questions: selectedQuestions.map(q => ({
            question_id: q.question_id,
            points_override: q.points_override
        })),
        bank_id: Number(document.getElementById("generateBank").value),
        topic: document.getElementById("generateTopic").value || null,
        difficulty: document.getElementById("generateDifficulty").value || null,
        question_count: Number(document.getElementById("questionCount").value)
    };
}

async function saveQuiz(publish) {

    try {

        const data = getQuizData();

        const result = await api("/quizzes/", "POST", data);

        if (publish) {
            await api(`/quizzes/${result.quiz_id}/publish`, "PATCH");
            showQuizMessage("Quiz created and published successfully");
        } else {
            showQuizMessage("Quiz draft saved successfully");
        }

        document.getElementById("quizForm").reset();
        selectedQuestions = [];
        displaySelectedQuestions();

    } catch (error) {
        showQuizMessage(error.message, true);
    }
}

document.getElementById("saveDraftButton").addEventListener("click", function() {
    saveQuiz(false);
});

document.getElementById("publishButton").addEventListener("click", function() {
    saveQuiz(true);
});

function showQuizMessage(message, error = false) {

    const element = document.getElementById("quizMessage");
    element.textContent = message;
    element.className = error ? "message error" : "message success";
}
