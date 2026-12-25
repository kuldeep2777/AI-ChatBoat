
import streamlit as st
import json
import os
import hashlib

USER_FILE = "users.json"


# PASSWORD HASH FUNCTION
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


# LOAD USERS
def load_users():
    if os.path.exists(USER_FILE):
        try:
            with open(USER_FILE, "r") as file:
                return json.load(file)
        except (json.JSONDecodeError, OSError):
            return {}

    return {}


# SAVE USERS
def save_users(users):
    with open(USER_FILE, "w") as file:
        json.dump(users, file, indent=4)


# AUTHENTICATION PAGE
def authentication_page():

    st.title("📚 AI StudyMate")
    st.subheader("Welcome to AI StudyMate")

    tab1, tab2 = st.tabs(["🔐 Login", "📝 Sign Up"])

    users = load_users()

    # LOGIN TAB
    with tab1:

        st.subheader("Student Login")

        email = st.text_input(
            "Email",
            key="login_email"
        )

        password = st.text_input(
            "Password",
            type="password",
            key="login_password"
        )

        if st.button("Login", key="login_button"):

            email_key = email.strip().lower()

            user = users.get(email_key)

            if user and user["password"] == hash_password(password):

                st.session_state.logged_in = True
                st.session_state.user_email = email_key
                st.session_state.user_name = user["name"]
                st.session_state.user_id = email_key

                st.rerun()

            else:
                st.error("Invalid email or password.")

    # SIGNUP TAB
    with tab2:

        st.subheader("Create New Account")

        name = st.text_input(
            "Full Name",
            key="signup_name"
        )

        new_email = st.text_input(
            "Email",
            key="signup_email"
        )

        new_password = st.text_input(
            "Create Password",
            type="password",
            key="signup_password"
        )

        confirm_password = st.text_input(
            "Confirm Password",
            type="password",
            key="confirm_password"
        )

        if st.button("Create Account", key="signup_button"):

            email_key = new_email.strip().lower()

            if not name.strip() or not email_key or not new_password:
                st.warning("Please fill all fields.")

            elif "@" not in email_key or "." not in email_key:
                st.warning("Please enter a valid email.")

            elif len(new_password) < 8:
                st.warning("Password must be at least 8 characters.")

            elif new_password != confirm_password:
                st.error("Passwords do not match.")

            elif email_key in users:
                st.warning("This email is already registered.")

            else:

                users[email_key] = {
                    "name": name.strip(),
                    "password": hash_password(new_password)
                }

                save_users(users)

                st.success(
                    "Account created successfully! Please login."
                )
