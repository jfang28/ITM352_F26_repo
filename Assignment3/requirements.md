# Quiz Web Application Requirements

## Functional Requirements

### 1. User Interface Requirements
- Provide a welcome page that identifies the application and allows the user to start a quiz.
- Provide a page for selecting a quiz category.
- Display one question at a time in a clear and readable layout.
- Limit the whole quiz to 2 minutes and 30 seconds; when time expires, end the quiz and display the score earned so far.
- Randomize question order and answer-option order for each quiz session.
- Provide navigation controls for submitting answers and continuing to the next question.
- Display the most recent and highest scores for every category on the welcome page.
- Provide separate top-10 leaderboards for each category, with each player's category ranking.

### 2. Question Display Requirements
- Organize questions into distinct categories.
- Display the category name, question number, and total number of questions.
- Display the question text and all available answer choices.
- Display one hint at a time when requested.
- Allow at most one hint per quiz session.
- Prevent direct advancement until the current question has been answered.

### 3. Answer Submission and Feedback
- Accept answers only from the answer choices provided for the current question.
- Grade each submitted answer as either correct or incorrect.
- Display immediate feedback after an answer is submitted.
- For incorrect answers, display the correct answer.
- Allow an answer to be submitted only once per question.
- Require the user to continue after feedback before showing the next question.

### 4. Data Management Requirements
- Store quiz questions and answer choices in a structured data source.
- Track the active category, current question, score, hint usage, and feedback in the session.
- Record the most recent and highest scores for each completed category.
- Preserve category scores while the user navigates the application.
- Reset quiz progress when a new quiz is started.

### 5. Backend Requirements
- Implement the application using Flask.
- Serve the welcome, category selection, quiz, and result pages through appropriate routes.
- Validate category selections before starting a quiz.
- Validate submitted answer values before grading.
- Redirect users to the appropriate page when quiz state or category state is invalid.
- Store session data only for application state required by the quiz.

### 6. Score Tracking and Feedback
- Award one point for each correct answer.
- Initialize the score to zero when a quiz begins.
- Display the final score and total number of questions on the result page.
- Display the total time taken for the quiz on the result page.
- Provide result feedback based on quiz accuracy and completion speed, with distinct feedback for a perfect score.
- Ask for the player's name after quiz completion and add the result to the selected category leaderboard.
- Track and display the number of hints used.
- Update the category's most recent score after quiz completion and preserve its highest score.

### 7. Error Handling and Validations
- Reject a category that is not available.
- Display a clear error message when no valid category is selected.
- Reject answers that are not one of the available choices.
- Display a clear message when an answer has already been submitted.
- Redirect users who attempt to access a quiz or result page without valid quiz state.

## Non-Functional Requirements

### 1. User-Friendliness
- Use clear labels, instructions, and feedback throughout the application.
- Keep page navigation simple and predictable.
- Ensure all important quiz actions are easy to identify.
- Present question, feedback, and score information without unnecessary clutter.

### 2. Documentation
- Document how to install and run the application.
- Document the quiz categories and question data structure.
- Document the required functional and non-functional behavior.
- Include comments only where code behavior is not self-explanatory.

### 3. Performance
- Load quiz pages promptly using local question data.
- Avoid unnecessary repeated data processing.
- Keep session and page state small and limited to required values.

### 4. Quality Assurance
- Test category selection with valid and invalid values.
- Test correct and incorrect answer submissions.
- Test hint usage and hint limits.
- Test quiz completion and score updates.
- Test invalid quiz state and direct navigation attempts.

### 5. Maintainability
- Keep question data separate from application logic.
- Use clear route, function, template, and variable names.
- Follow consistent formatting and project structure.
- Avoid duplicating quiz logic across routes and templates.

## Data Files and Running the Application
- `questions.json` stores Geography, Mathematics, Astronomy, Chemistry, and Physics questions. Each question has a `question` string, an `options` array of letter-and-answer strings, an `answer` letter, and a `hint` array.
- `scores.json` stores each category's `most_recent` and `highest` scores. Older numeric entries are read as both scores until the category is played again.
- `leaderboard.json` stores quiz entries for the category leaderboards. Entries are ranked by score, with faster completion breaking ties.
- Install Flask with `pip install Flask`. From the `Assignment3` directory, run `python A3.py` to start the application.
- From the `Assignment3` directory, run `python -m unittest -v test_a3` to run the test suite.
