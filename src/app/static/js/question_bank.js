
let selectedBankId = null;
let editingQuestionId = null;

const message = document.getElementById("message");

function showMessage(text, error = false) {
    message.textContent = text;
    message.className = error ? "message error" : "message success";
}

async function api(url, method = "GET", data = null) {

    const options = {
        method: method,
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
        throw new Error(result.error || "Something went wrong");
    }

    return result;
}

async function loadBanks() {

    try {
        const banks = await api("/question-banks/");
        const list = document.getElementById("bankList");

        list.innerHTML = "";

        banks.forEach(bank => {

            const card = document.createElement("div");
            card.className = "bank-card";

            const title = document.createElement("h3");
            title.textContent = bank.name;

            const topic = document.createElement("p");
            topic.textContent = bank.topic || "No topic";

            const count = document.createElement("p");
            count.textContent = bank.question_count + " questions";

            const openButton = document.createElement("button");
            openButton.textContent = "Open";
            openButton.addEventListener("click", () => openBank(bank.bank_id, bank.name));

            card.append(title, topic, count, openButton);
            list.appendChild(card);
        });

    } catch (error) {
        showMessage(error.message, true);
    }
}

document.getElementById("bankForm").addEventListener("submit", async function(event) {

    event.preventDefault();

    try {
        await api("/question-banks/", "POST", {
            name: document.getElementById("bankName").value,
            topic: document.getElementById("bankTopic").value
        });

        this.reset();
        showMessage("Question bank created successfully");
        loadBanks();

    } catch (error) {
        showMessage(error.message, true);
    }
});

async function openBank(bankId, bankName) {

    selectedBankId = bankId;

    document.getElementById("questionSection").hidden = false;
    document.getElementById("selectedBankName").textContent = bankName;

    await loadQuestions();
}

async function loadQuestions() {

    if (!selectedBankId) return;

    try {
        const topic = document.getElementById("topicFilter").value;
        const difficulty = document.getElementById("difficultyFilter").value;

        const params = new URLSearchParams();

        if (topic) params.set("topic", topic);
        if (difficulty) params.set("difficulty", difficulty);

        const result = await api(
            `/question-banks/${selectedBankId}?${params.toString()}`
        );

        const list = document.getElementById("questionList");
        list.innerHTML = "";

        result.questions.forEach(question => {

            const card = document.createElement("div");
            card.className = "question-card";

            const title = document.createElement("h4");
            title.textContent = question.text;

            const details = document.createElement("p");
            details.textContent =
                `${question.type} | ${question.difficulty} | ${question.points} points`;

            const editButton = document.createElement("button");
            editButton.textContent = "Edit";
            editButton.disabled = question.status === "ARCHIVED";

            editButton.addEventListener("click", () => {
                editQuestion(question.question_id);
            });

            const archiveButton = document.createElement("button");
            archiveButton.textContent = "Archive";
            archiveButton.className = "danger";

            archiveButton.addEventListener("click", () => {
                archiveQuestion(question.question_id);
            });

            card.append(title, details, editButton, archiveButton);
            list.appendChild(card);
        });

    } catch (error) {
        showMessage(error.message, true);
    }
}

document.getElementById("filterButton").addEventListener("click", loadQuestions);

document.getElementById("questionForm").addEventListener("submit", async function(event) {

    event.preventDefault();

    const data = {
        bank_id: selectedBankId,
        text: document.getElementById("questionText").value,
        type: document.getElementById("questionType").value,
        options: document.getElementById("questionOptions").value
            .split("\n").map(x => x.trim()).filter(Boolean),
        correct_answer: document.getElementById("correctAnswers").value
            .split("\n").map(x => x.trim()).filter(Boolean),
        points: Number(document.getElementById("questionPoints").value),
        difficulty: document.getElementById("questionDifficulty").value,
        topic: document.getElementById("questionTopic").value || null
    };

    try {

        if (editingQuestionId) {
            await api(`/questions/${editingQuestionId}`, "PUT", data);
            showMessage("Question updated successfully");
        } else {
            await api("/questions/", "POST", data);
            showMessage("Question created successfully");
        }

        resetQuestionForm();
        loadQuestions();
        loadBanks();

    } catch (error) {
        showMessage(error.message, true);
    }
});

async function editQuestion(questionId) {

    try {
        const question = await api(`/questions/${questionId}`);

        editingQuestionId = questionId;

        document.getElementById("questionText").value = question.text;
        document.getElementById("questionType").value = question.type;
        document.getElementById("questionOptions").value = question.options.join("\n");
        document.getElementById("correctAnswers").value = question.correct_answer.join("\n");
        document.getElementById("questionPoints").value = question.points;
        document.getElementById("questionDifficulty").value = question.difficulty;
        document.getElementById("questionTopic").value = question.topic || "";

        document.getElementById("questionFormTitle").textContent = "Edit Question";
        document.getElementById("saveQuestionButton").textContent = "Update Question";
        document.getElementById("cancelEditButton").hidden = false;

    } catch (error) {
        showMessage(error.message, true);
    }
}

async function archiveQuestion(questionId) {

    if (!confirm("Are you sure you want to archive this question?")) return;

    try {
        await api(`/questions/${questionId}/archive`, "PATCH");
        showMessage("Question archived successfully");
        loadQuestions();
        loadBanks();

    } catch (error) {
        showMessage(error.message, true);
    }
}

document.getElementById("cancelEditButton").addEventListener("click", resetQuestionForm);

function resetQuestionForm() {

    editingQuestionId = null;

    document.getElementById("questionForm").reset();
    document.getElementById("questionFormTitle").textContent = "Add Question";
    document.getElementById("saveQuestionButton").textContent = "Save Question";
    document.getElementById("cancelEditButton").hidden = true;
}

document.getElementById("archiveBankButton").addEventListener("click", async function() {

    if (!selectedBankId) return;

    if (!confirm("Archive this question bank?")) return;

    try {
        await api(`/question-banks/${selectedBankId}/archive`, "PATCH");

        selectedBankId = null;
        document.getElementById("questionSection").hidden = true;

        showMessage("Question bank archived successfully");
        loadBanks();

    } catch (error) {
        showMessage(error.message, true);
    }
});

loadBanks();
