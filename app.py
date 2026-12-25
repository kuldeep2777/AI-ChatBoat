
import streamlit as st
import os
import json
import copy
from dotenv import load_dotenv
from google import genai
from pypdf import PdfReader

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer
)
from reportlab.lib.styles import getSampleStyleSheet
from io import BytesIO
from xml.sax.saxutils import escape
from auth import authentication_page

# ==========================================
# PDF CREATION FUNCTION
# ==========================================

def create_chat_pdf(messages):
    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=50,
        leftMargin=50,
        topMargin=50,
        bottomMargin=50
    )

    styles = getSampleStyleSheet()
    story = []

    story.append(
        Paragraph("AI StudyMate - Chat History", styles["Title"])
    )
    story.append(Spacer(1, 20))

    for message in messages:
        role = (
            "You" if message["role"] == "user"
            else "AI StudyMate"
        )

        story.append(
            Paragraph(f"<b>{role}</b>", styles["Heading3"])
        )

        safe_text = escape(message["content"])
        safe_text = safe_text.replace("\n", "<br/>")

        story.append(
            Paragraph(safe_text, styles["BodyText"])
        )
        story.append(Spacer(1, 12))

    doc.build(story)
    buffer.seek(0)

    return buffer.getvalue()


# ==========================================
# JSON CLEANING FUNCTION
# ==========================================

def clean_json_response(raw_text):
    if not raw_text:
        raise ValueError("AI returned an empty response.")

    raw_text = raw_text.strip()

    if raw_text.startswith("```"):
        raw_text = raw_text.replace("```json", "", 1)
        raw_text = raw_text.replace("```", "")
        raw_text = raw_text.strip()

    return raw_text

# ==========================================
# STUDENT-WISE DATA STORAGE
# ==========================================

USER_DATA_FILE = "student_data.json"

USER_DATA_DEFAULTS = {
    "chats": {"Chat 1": []},
    "current_chat": "Chat 1",
    "pdf_text": "",
    "pdf_name": "",
    "generated_notes": "",
    "generated_mcqs": "",
    "quiz_questions": [],
    "quiz_history": [],
    "quiz_submitted": False,
    "active_quiz_topic": "",
    "active_quiz_level": "",
    "flashcards": [],
    "flashcard_index": 0,
    "show_flashcard_answer": False
}


def load_student_data(email):
    if os.path.exists(USER_DATA_FILE):
        try:
            with open(USER_DATA_FILE, "r") as file:
                all_data = json.load(file)

            return all_data.get(email, {})

        except (json.JSONDecodeError, OSError):
            return {}

    return {}


def save_student_data(email):
    if not email:
        return

    all_data = {}

    if os.path.exists(USER_DATA_FILE):
        try:
            with open(USER_DATA_FILE, "r") as file:
                all_data = json.load(file)

        except (json.JSONDecodeError, OSError):
            all_data = {}

    student_data = {}

    for key in USER_DATA_DEFAULTS:
        student_data[key] = st.session_state.get(
            key,
            copy.deepcopy(USER_DATA_DEFAULTS[key])
        )

    all_data[email] = student_data

    with open(USER_DATA_FILE, "w") as file:
        json.dump(all_data, file, indent=4)


def reset_student_session():
    # Clear previous student's saved session data
    for key in USER_DATA_DEFAULTS:
        if key in st.session_state:
            del st.session_state[key]

    # Clear previous student's widget answers and inputs
    widget_prefixes = (
        "quiz_answer_",
        "quiz_topic",
        "quiz_count",
        "quiz_level",
        "mcq_topic",
        "flashcard_topic",
        "flashcard_count"
    )

    for key in list(st.session_state.keys()):
        if key.startswith(widget_prefixes):
            del st.session_state[key]
# ==========================================
# LOAD API KEY
# ==========================================

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

try:
    if "GEMINI_API_KEY" in st.secrets:
        api_key = st.secrets["GEMINI_API_KEY"]
except Exception:
    pass

# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="AI StudyMate",
    page_icon="🤖",
    layout="wide"
)
# LOGIN SESSION
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "user_name" not in st.session_state:
    st.session_state.user_name = ""

if "user_email" not in st.session_state:
    st.session_state.user_email = ""
if "user_id" not in st.session_state:
    st.session_state.user_id = ""
# ==========================================
# LIGHT THEME CSS
# ==========================================

st.markdown("""
<style>
.stApp {
    background-color: #f7f8fc;
}

[data-testid="stSidebar"] {
    background-color: #ffffff;
    border-right: 1px solid #e8e8f0;
}

.main-title {
    font-size: 34px;
    font-weight: 750;
    color: #25234a;
}

.subtitle {
    color: #77778c;
    font-size: 15px;
}

[data-testid="stChatMessage"] {
    background-color: #ffffff;
    border: 1px solid #ededf5;
    border-radius: 14px;
    padding: 15px;
    margin-bottom: 12px;
}

.stButton > button {
    border-radius: 10px;
    border: 1px solid #dedcf7;
    background-color: #ffffff;
    color: #5546c7;
    font-weight: 600;
}

.stButton > button:hover {
    background-color: #eeeaff;
    border-color: #8b7cf6;
    color: #4033a5;
}
</style>
""", unsafe_allow_html=True)
# ==========================================
# LOGIN CHECK
# ==========================================

if not st.session_state.logged_in:
    authentication_page()
    st.stop()

# ==========================================
# LOAD LOGGED-IN STUDENT DATA
# ==========================================

current_email = st.session_state.user_email

if st.session_state.get("active_user_email", "") != current_email:

    reset_student_session()

    student_data = load_student_data(current_email)

    for key, default_value in USER_DATA_DEFAULTS.items():
        st.session_state[key] = student_data.get(
            key,
            copy.deepcopy(default_value)
        )

    # Make sure current chat exists
    if not isinstance(st.session_state.chats, dict):
        st.session_state.chats = {"Chat 1": []}

    if not st.session_state.chats:
        st.session_state.chats = {"Chat 1": []}

    if st.session_state.current_chat not in st.session_state.chats:
        st.session_state.current_chat = next(
            iter(st.session_state.chats)
        )

    st.session_state.active_user_email = current_email

# ==========================================
# GEMINI CONNECTION
# ==========================================

if not api_key:
    st.error("API key not found. Check your .env file.")
    st.stop()

client = genai.Client(api_key=api_key)

MODEL_NAME = "gemini-3.5-flash-lite"


# ==========================================
# HEADER
# ==========================================

st.markdown(
    '<div class="main-title">🤖 AI StudyMate</div>',
    unsafe_allow_html=True
)

st.markdown(
    '<div class="subtitle">Your Personal AI Learning Assistant</div>',
    unsafe_allow_html=True
)

st.divider()


# ==========================================
# SESSION STATE
# ==========================================





# ==========================================
# SIDEBAR
# ==========================================


with st.sidebar:

    st.title("👋 Welcome!")

    st.write(f"Student: **{st.session_state.user_name}**")

    if st.button("🚪 Logout", use_container_width=True):

        save_student_data(st.session_state.user_email)

        st.session_state.logged_in = False
        st.session_state.user_name = ""
        st.session_state.user_email = ""
        st.session_state.user_id = ""
        st.session_state.active_user_email = ""

        st.rerun()

    st.divider()

    st.title("💬 Chat History")

    if st.button("➕ New Chat", use_container_width=True):

        new_number = len(st.session_state.chats) + 1
        new_name = f"Chat {new_number}"

        while new_name in st.session_state.chats:
            new_number += 1
            new_name = f"Chat {new_number}"

        st.session_state.chats[new_name] = []
        st.session_state.current_chat = new_name
        st.rerun()

    st.divider()

    st.subheader("📄 Upload PDF")

    uploaded_pdf = st.file_uploader(
        "Choose a PDF file",
        type=["pdf"]
    )

    if uploaded_pdf:
        try:
            reader = PdfReader(uploaded_pdf)

            pdf_text = "\n".join(
                page.extract_text() or ""
                for page in reader.pages
            )

            if not pdf_text.strip():
                st.warning("No readable text found in this PDF.")

            else:
                if st.session_state.pdf_name != uploaded_pdf.name:
                    st.session_state.pdf_text = pdf_text
                    st.session_state.pdf_name = uploaded_pdf.name

                st.success("PDF uploaded successfully!")

        except Exception as e:
            st.error(f"PDF Error: {e}")

    if st.session_state.pdf_name:

        st.caption(f"📎 {st.session_state.pdf_name}")

        if st.button("Remove PDF"):
            st.session_state.pdf_text = ""
            st.session_state.pdf_name = ""
            st.rerun()

    st.divider()

    st.subheader("Your Conversations")

    for chat_name in st.session_state.chats:

        if st.button(
            f"💬 {chat_name}",
            use_container_width=True,
            key=f"select_{chat_name}"
        ):
            st.session_state.current_chat = chat_name
            st.rerun()

    st.divider()

    st.caption("✨ Powered by Gemini AI")

# ==========================================
# FEATURE TABS
# ==========================================

chat_tab, notes_tab, mcq_tab, quiz_tab, flashcard_tab, dashboard_tab = st.tabs([
    "💬 AI Chatbot",
    "📝 Notes Generator",
    "❓ MCQ Generator",
    "🧠 Quiz Mode",
    "🗂️ Flashcards",
    "📊 Progress Dashboard"
])


# ==========================================
# CHATBOT TAB
# ==========================================

with chat_tab:

    messages = st.session_state.chats[
        st.session_state.current_chat
    ]

    col1, col2 = st.columns([5, 1])

    with col1:
        st.subheader(st.session_state.current_chat)

    with col2:
        if st.button("🗑️ Clear Chat"):
            messages.clear()
            st.rerun()

    if messages:

        pdf_data = create_chat_pdf(messages)

        st.download_button(
            label="📥 Download Chat as PDF",
            data=pdf_data,
            file_name="AI_StudyMate_Chat.pdf",
            mime="application/pdf",
            use_container_width=True
        )

    if not messages:
        st.info(
            "👋 Hello! Welcome to AI StudyMate. "
            "Ask me anything or upload a PDF."
        )

    for message in messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Ask AI StudyMate anything...")

    if prompt:

        messages.append({
            "role": "user",
            "content": prompt
        })

        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):

            with st.spinner("AI is thinking..."):

                try:

                    if st.session_state.pdf_text:

                        full_prompt = f"""
                        Answer the user's question using
                        the following PDF content.
                        If the answer is not in the PDF,
                        clearly say so.

                        PDF Content:
                        {st.session_state.pdf_text}

                        User Question:
                        {prompt}
                        """

                    else:
                        full_prompt = prompt

                    response = client.models.generate_content(
                        model=MODEL_NAME,
                        contents=full_prompt
                    )

                    answer = response.text or (
                        "Sorry, I couldn't generate a response."
                    )

                    st.markdown(answer)

                    messages.append({
                        "role": "assistant",
                        "content": answer
                    })

                except Exception as e:

                    st.error(f"Error: {e}")

                    if messages and messages[-1]["role"] == "user":
                        messages.pop()


# ==========================================
# NOTES GENERATOR TAB
# ==========================================

with notes_tab:

    st.subheader("📝 AI Notes Generator")

    st.write(
        "Generate study notes on any topic using Gemini AI."
    )

    topic = st.text_input(
        "Enter your topic",
        placeholder="Example: Artificial Intelligence"
    )

    notes_type = st.selectbox(
        "Select notes type",
        [
            "Short Notes",
            "Detailed Notes",
            "Exam Preparation Notes"
        ]
    )

    if st.button("✨ Generate Notes", use_container_width=True):

        if not topic.strip():
            st.warning("Please enter a topic first.")

        else:

            with st.spinner("Generating your notes..."):

                try:

                    notes_prompt = f"""
                    Create educational study notes
                    about: {topic}

                    Notes type: {notes_type}

                    Instructions:
                    - Use clear headings.
                    - Explain in simple language.
                    - Use bullet points.
                    - Include important definitions.
                    - Give examples where useful.
                    - Make notes useful for students.
                    """

                    response = client.models.generate_content(
                        model=MODEL_NAME,
                        contents=notes_prompt
                    )

                    notes = response.text or (
                        "Sorry, notes could not be generated."
                    )

                    st.session_state.generated_notes = notes

                except Exception as e:
                    st.error(f"Error: {e}")

    if st.session_state.generated_notes:

        st.divider()
        st.subheader("📚 Generated Study Notes")

        st.markdown(st.session_state.generated_notes)

        st.download_button(
            label="📥 Download Notes as TXT",
            data=st.session_state.generated_notes,
            file_name="AI_StudyMate_Notes.txt",
            mime="text/plain",
            use_container_width=True
        )


# ==========================================
# MCQ GENERATOR TAB
# ==========================================

with mcq_tab:

    st.subheader("❓ AI MCQ Generator")

    st.write(
        "Generate multiple-choice questions "
        "for your exam preparation using Gemini AI."
    )

    mcq_topic = st.text_input(
        "Enter your topic",
        placeholder="Example: Artificial Intelligence",
        key="mcq_topic"
    )

    col1, col2 = st.columns(2)

    with col1:
        number_of_questions = st.selectbox(
            "Number of Questions",
            [5, 10, 15, 20]
        )

    with col2:
        difficulty = st.selectbox(
            "Difficulty Level",
            ["Easy", "Medium", "Hard"]
        )

    if st.button("✨ Generate MCQs", use_container_width=True):

        if not mcq_topic.strip():
            st.warning("Please enter a topic first.")

        else:

            with st.spinner("Generating MCQs..."):

                try:

                    mcq_prompt = f"""
                    Create {number_of_questions} multiple
                    choice questions (MCQs) about:
                    {mcq_topic}

                    Difficulty Level: {difficulty}

                    Instructions:
                    1. Give each question a number.
                    2. Provide exactly four options:
                       A, B, C and D.
                    3. Clearly mention the correct answer.
                    4. Give a short explanation for each answer.
                    5. Use simple and understandable language.
                    6. Make questions educational and useful
                       for student exam preparation.
                    7. Avoid repeating questions.
                    8. Ensure the answer matches the question.
                    """

                    response = client.models.generate_content(
                        model=MODEL_NAME,
                        contents=mcq_prompt
                    )

                    st.session_state.generated_mcqs = (
                        response.text or
                        "Sorry, MCQs could not be generated."
                    )

                except Exception as e:
                    st.error(f"Error: {e}")

    if st.session_state.generated_mcqs:

        st.divider()
        st.subheader("📚 Your Generated MCQs")

        st.markdown(st.session_state.generated_mcqs)

        st.download_button(
            label="📥 Download MCQs as TXT",
            data=st.session_state.generated_mcqs,
            file_name="AI_StudyMate_MCQs.txt",
            mime="text/plain",
            use_container_width=True
        )


# ==========================================
# INTERACTIVE QUIZ MODE
# ==========================================

with quiz_tab:

    st.subheader("🧠 AI Interactive Quiz")

    st.write(
        "Test your knowledge with an AI-generated quiz!"
    )

    quiz_topic = st.text_input(
        "Enter Quiz Topic",
        placeholder="Example: Python Programming",
        key="quiz_topic"
    )

    col1, col2 = st.columns(2)

    with col1:
        quiz_count = st.selectbox(
            "Number of Questions",
            [5, 10, 15],
            key="quiz_count"
        )

    with col2:
        quiz_level = st.selectbox(
            "Difficulty Level",
            ["Easy", "Medium", "Hard"],
            key="quiz_level"
        )

    if st.button("🚀 Start New Quiz", use_container_width=True):

        if not quiz_topic.strip():
            st.warning("Please enter a topic first.")

        else:

            with st.spinner("Preparing your quiz..."):

                try:

                    quiz_prompt = f"""
                    Create exactly {quiz_count} multiple
                    choice quiz questions about {quiz_topic}.

                    Difficulty: {quiz_level}

                    Return ONLY valid JSON.
                    Do not use markdown code fences.

                    Use this exact structure:

                    {{
                      "questions": [
                        {{
                          "question": "Question text",
                          "options": {{
                            "A": "First option",
                            "B": "Second option",
                            "C": "Third option",
                            "D": "Fourth option"
                          }},
                          "answer": "A",
                          "explanation": "Short explanation"
                        }}
                      ]
                    }}

                    Rules:
                    - Exactly four options per question.
                    - Answer must be A, B, C or D.
                    - Questions must be educational.
                    - Avoid duplicate questions.
                    - Ensure the correct answer is accurate.
                    """

                    response = client.models.generate_content(
                        model=MODEL_NAME,
                        contents=quiz_prompt
                    )

                    raw_text = clean_json_response(response.text)
                    quiz_data = json.loads(raw_text)

                    questions = quiz_data.get("questions", [])

                    valid_questions = (
                        isinstance(questions, list)
                        and len(questions) == quiz_count
                    )

                    if valid_questions:

                        for q in questions:

                            if not isinstance(q, dict):
                                valid_questions = False
                                break

                            options = q.get("options")

                            if (
                                not isinstance(q.get("question"), str)
                                or not q["question"].strip()
                                or not isinstance(options, dict)
                                or set(options.keys()) != {"A", "B", "C", "D"}
                                or any(
                                    not isinstance(options.get(k), str)
                                    or not options[k].strip()
                                    for k in ["A", "B", "C", "D"]
                                )
                                or q.get("answer") not in ["A", "B", "C", "D"]
                                or not isinstance(q.get("explanation"), str)
                            ):
                                valid_questions = False
                                break

                    if not valid_questions:
                        raise ValueError(
                            "AI returned an invalid quiz format. Please try again."
                        )

                    st.session_state.quiz_questions = questions
                    st.session_state.quiz_submitted = False
                    st.session_state.active_quiz_topic = quiz_topic
                    st.session_state.active_quiz_level = quiz_level

                    for i in range(15):
                        key = f"quiz_answer_{i}"
                        if key in st.session_state:
                            del st.session_state[key]

                except Exception as e:
                    st.error(f"Quiz generation failed: {e}")

    # DISPLAY QUIZ

    if st.session_state.quiz_questions:

        st.divider()
        st.subheader("📝 Answer the Questions")

        st.info(
            "Select one option for every question "
            "and submit your quiz."
        )

        for i, question in enumerate(st.session_state.quiz_questions):

            st.markdown(
                f"**Q{i + 1}. {question['question']}**"
            )

            st.radio(
                "Choose your answer:",
                options=["A", "B", "C", "D"],
                format_func=lambda option, q=question:
                    f"{option}) {q['options'][option]}",
                key=f"quiz_answer_{i}",
                index=None,
                disabled=st.session_state.quiz_submitted
            )

            st.divider()

        if not st.session_state.quiz_submitted:

            if st.button("✅ Submit Quiz", use_container_width=True):

                unanswered = [
                    i for i in range(len(st.session_state.quiz_questions))
                    if st.session_state.get(f"quiz_answer_{i}") is None
                ]

                if unanswered:
                    st.warning(
                        "Please answer all questions before submitting."
                    )

                else:
                    questions = st.session_state.quiz_questions

                    score = sum(
                        st.session_state.get(f"quiz_answer_{i}") == question["answer"]
                        for i, question in enumerate(questions)
                    )

                    total = len(questions)
                    percentage = (score / total) * 100

                    quiz_record = {
                        "topic": st.session_state.active_quiz_topic,
                        "difficulty": st.session_state.active_quiz_level,
                        "score": score,
                        "total": total,
                        "percentage": percentage
                    }

                    st.session_state.quiz_history.append(quiz_record)

                    st.session_state.quiz_submitted = True
                    st.rerun()

        # SHOW RESULTS

        if st.session_state.quiz_submitted:

            questions = st.session_state.quiz_questions

            score = sum(
                st.session_state.get(f"quiz_answer_{i}") == question["answer"]
                for i, question in enumerate(questions)
            )

            total = len(questions)
            percentage = (score / total) * 100

            st.divider()
            st.subheader("🏆 Your Quiz Result")

            col1, col2, col3 = st.columns(3)

            col1.metric("Total Questions", total)
            col2.metric("Correct Answers", score)
            col3.metric("Percentage", f"{percentage:.1f}%")

            st.progress(percentage / 100)

            if percentage >= 80:
                st.success("Excellent work! Great performance!")

            elif percentage >= 50:
                st.info("Good effort! Keep practising.")

            else:
                st.warning("Keep learning. You can improve!")

            st.divider()
            st.subheader("📖 Answer Review")

            for i, question in enumerate(questions):

                selected = st.session_state.get(f"quiz_answer_{i}")
                correct = question["answer"]

                st.markdown(
                    f"**Q{i + 1}. {question['question']}**"
                )

                if selected == correct:
                    st.success(f"Correct! Your answer: {selected}")

                else:
                    st.error(
                        f"Your answer: {selected} | "
                        f"Correct answer: {correct}"
                    )

                st.write(
                    f"**Explanation:** {question['explanation']}"
                )

                st.divider()

            if st.button("🔄 Create Another Quiz", use_container_width=True):

                st.session_state.quiz_questions = []
                st.session_state.quiz_submitted = False

                for i in range(15):
                    key = f"quiz_answer_{i}"
                    if key in st.session_state:
                        del st.session_state[key]

                st.rerun()


# ==========================================
# AI FLASHCARD GENERATOR
# ==========================================

with flashcard_tab:

    st.subheader("🗂️ AI Flashcard Generator")

    st.write(
        "Create smart question-and-answer flashcards "
        "for quick revision."
    )

    flashcard_topic = st.text_input(
        "Enter your topic",
        placeholder="Example: Python Programming",
        key="flashcard_topic"
    )

    flashcard_count = st.selectbox(
        "Number of Flashcards",
        [5, 10, 15, 20],
        key="flashcard_count"
    )

    if st.button("✨ Generate Flashcards", use_container_width=True):

        if not flashcard_topic.strip():
            st.warning("Please enter a topic first.")

        else:

            with st.spinner("Creating your flashcards..."):

                try:

                    flashcard_prompt = f"""
                    Create exactly {flashcard_count} educational
                    flashcards about {flashcard_topic}.

                    Return ONLY valid JSON without markdown.

                    Use this format:

                    {{
                        "flashcards": [
                            {{
                                "question": "What is Python?",
                                "answer": "Python is a programming language."
                            }}
                        ]
                    }}

                    Instructions:
                    - Create exactly {flashcard_count} cards.
                    - Questions should cover important concepts.
                    - Answers should be clear and concise.
                    - Use simple student-friendly language.
                    - Avoid duplicate questions.
                    """

                    response = client.models.generate_content(
                        model=MODEL_NAME,
                        contents=flashcard_prompt
                    )

                    raw_text = clean_json_response(response.text)
                    flashcard_data = json.loads(raw_text)

                    cards = flashcard_data.get("flashcards", [])

                    valid_cards = (
                        isinstance(cards, list)
                        and len(cards) == flashcard_count
                    )

                    if valid_cards:

                        for card in cards:

                            if (
                                not isinstance(card, dict)
                                or not isinstance(card.get("question"), str)
                                or not card["question"].strip()
                                or not isinstance(card.get("answer"), str)
                                or not card["answer"].strip()
                            ):
                                valid_cards = False
                                break

                    if not valid_cards:
                        raise ValueError(
                            "Invalid flashcard format. Please try again."
                        )

                    st.session_state.flashcards = cards
                    st.session_state.flashcard_index = 0
                    st.session_state.show_flashcard_answer = False

                except Exception as e:
                    st.error(f"Flashcard generation failed: {e}")

    # DISPLAY FLASHCARDS

    if st.session_state.flashcards:

        cards = st.session_state.flashcards
        index = st.session_state.flashcard_index
        total_cards = len(cards)

        current_card = cards[index]

        st.divider()
        st.subheader("📚 Your Flashcards")

        st.progress((index + 1) / total_cards)

        st.caption(f"Card {index + 1} of {total_cards}")

        card_heading = (
            "ANSWER"
            if st.session_state.show_flashcard_answer
            else "QUESTION"
        )

        card_content = (
            current_card["answer"]
            if st.session_state.show_flashcard_answer
            else current_card["question"]
        )

        st.markdown(
            f"""
            <div style="
                background-color: white;
                border: 2px solid #dedcf7;
                border-radius: 18px;
                padding: 35px 20px;
                text-align: center;
                min-height: 180px;
            ">
                <h3 style="color:#5546c7;">{card_heading}</h3>
                <p style="font-size:20px;color:#25234a;">
                    {escape(card_content)}
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )

        st.write("")

        if not st.session_state.show_flashcard_answer:

            if st.button("👀 Show Answer", use_container_width=True):
                st.session_state.show_flashcard_answer = True
                st.rerun()

        else:

            if st.button("🔄 Show Question", use_container_width=True):
                st.session_state.show_flashcard_answer = False
                st.rerun()

        col1, col2 = st.columns(2)

        with col1:

            if st.button(
                "⬅️ Previous",
                use_container_width=True,
                disabled=(index == 0)
            ):
                st.session_state.flashcard_index -= 1
                st.session_state.show_flashcard_answer = False
                st.rerun()

        with col2:

            if st.button(
                "Next ➡️",
                use_container_width=True,
                disabled=(index == total_cards - 1)
            ):
                st.session_state.flashcard_index += 1
                st.session_state.show_flashcard_answer = False
                st.rerun()

        st.divider()

        if st.button("🔄 Generate New Flashcards", use_container_width=True):

            st.session_state.flashcards = []
            st.session_state.flashcard_index = 0
            st.session_state.show_flashcard_answer = False
            st.rerun()


# ==========================================
# STUDY PROGRESS DASHBOARD
# ==========================================

with dashboard_tab:

    st.subheader("📊 Your Study Progress")

    history = st.session_state.quiz_history

    if not history:

        st.info(
            "You haven't completed any quizzes yet. "
            "Complete your first quiz to see your progress!"
        )

    else:

        total_quizzes = len(history)

        average_score = sum(
            item["percentage"] for item in history
        ) / total_quizzes

        best_score = max(
            item["percentage"] for item in history
        )

        total_correct = sum(
            item["score"] for item in history
        )

        total_questions = sum(
            item["total"] for item in history
        )

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Quizzes Completed",
            total_quizzes
        )

        col2.metric(
            "Average Score",
            f"{average_score:.1f}%"
        )

        col3.metric(
            "Best Score",
            f"{best_score:.1f}%"
        )

        st.divider()

        st.subheader("📚 Overall Performance")

        st.write(
            f"Total Correct Answers: **{total_correct}/{total_questions}**"
        )

        st.progress(total_correct / total_questions)

        st.divider()

        st.subheader("📝 Quiz History")

        for i, item in enumerate(reversed(history), 1):

            with st.expander(
                f"Quiz {total_quizzes - i + 1}: {item['topic']}"
            ):

                st.write(
                    f"**Difficulty:** {item['difficulty']}"
                )

                st.write(
                    f"**Score:** {item['score']}/{item['total']}"
                )

                st.write(
                    f"**Percentage:** {item['percentage']:.1f}%"
                )

        st.divider()

        if st.button("🗑️ Clear Progress History"):

            st.session_state.quiz_history = []
            st.rerun()

# ==========================================
# SAVE CURRENT STUDENT DATA
# ==========================================

if st.session_state.logged_in and st.session_state.user_email:
    save_student_data(st.session_state.user_email)
