# Instructor User Documentation

## 1. Instructor Login

1. Open the Online Quiz & Auto-Grading System.
2. Navigate to the login page.
3. Enter your instructor email and password.
4. Click Login.
5. After successful authentication, the Instructor Dashboard will appear.

Only authenticated instructors can access instructor management features.

## 2. Instructor Dashboard

The Instructor Dashboard provides access to the instructor's assigned courses and quizzes.

From the dashboard, instructors can:

- View their assigned courses.
- View course codes, titles, and terms.
- Manage course enrollments.
- View their created quizzes.
- Check quiz status and opening and closing dates.
- Export quiz grades using the Export Grades button.

## 3. Creating Question Banks

1. Open the Question Bank Management page.
2. Locate the Create Question Bank section.
3. Enter a name in the Bank Name field.
4. Enter an optional topic.
5. Click Create Bank.
6. The new bank will appear under Your Question Banks.

Each instructor can manage their own question banks.

## 4. Creating Questions

1. Open the required question bank by clicking Open.
2. Enter the question text.
3. Select the question type:
   - Single Choice
   - Multiple Select
   - True / False
4. Enter the available options, one option per line.
5. Enter the correct answers, each on a separate line.
6. Enter the question points.
7. Select the difficulty:
   - Easy
   - Medium
   - Hard
8. Enter an optional topic.
9. Click Save Question.

The system validates question information before saving it.

### Editing Questions

1. Open the question bank.
2. Locate the required question.
3. Click Edit.
4. Update the required information.
5. Click Update Question.

Questions that are locked because they are used in quizzes with attempts are preserved. Editing them creates a new version instead of changing the original question.

### Archiving Questions

1. Locate the required question.
2. Click Archive.
3. Confirm the action.

Archived questions are not displayed as active questions.

## 5. Creating Quizzes

Instructors can create quizzes for their assigned courses.

The quiz configuration includes:

- Quiz title and description.
- Course selection.
- Duration in minutes.
- Opening date and time.
- Closing date and time.
- Question selection.
- Question order.
- Grade policy.

The instructor should provide valid quiz information and select the questions to include.

The quiz duration must be between 1 and 300 minutes.

## 6. Publishing and Unpublishing Quizzes

### Publishing

Before publishing a quiz, make sure that:

- The quiz information is valid.
- The duration is within the allowed range.
- The opening date is before the closing date.
- At least one question has been added.

When a quiz is published, its questions become locked to preserve their content for student attempts.

### Unpublishing

An instructor can unpublish a published quiz to return it to Draft status.

Previously recorded student attempts and locked question versions must remain preserved.

## 7. Reviewing Student Attempts

Instructors can review attempts belonging to their own quizzes.

The review functionality provides:

- Student ID and student name.
- Attempt number.
- Attempt status.
- Attempt start time.
- Submission time.
- Attempt score.

Instructors can also open an individual attempt to review:

- The question text.
- The student's selected answer.
- The correct answer.
- Whether the answer was correct.
- The awarded points.

Only the instructor who owns the quiz can access its attempts.

## 8. Viewing Quiz Statistics

The quiz statistics functionality provides an overview of student performance.

Available statistics include:

- Number of enrolled students.
- Total number of attempts.
- Completion rate.
- Mean grade.
- Median grade.
- Minimum grade.
- Maximum grade.
- Grade distribution in 10-point ranges.
- Correct-answer rate for each question.

The official grade is calculated according to the quiz grade policy:

- FIRST: Uses the first completed attempt.
- LATEST: Uses the latest completed attempt.
- BEST: Uses the highest completed attempt score.

Statistics are calculated using completed attempts.

## 9. Exporting Grades to CSV

Instructors can export quiz grades for offline processing.

1. Open the Instructor Dashboard.
2. Locate the required quiz under My Quizzes.
3. Click Export Grades.
4. The system generates and downloads a CSV file.

The exported file contains:

- Student ID.
- Student Name.
- Score.

The exported score follows the quiz's configured grade policy.

The CSV file can be opened using spreadsheet applications such as Microsoft Excel.