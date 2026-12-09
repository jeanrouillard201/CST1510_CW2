"""
app.py - Streamlit : login + reset password + dashboard sur DATA/app.db

Lancer :  python -m streamlit run app.py
"""

import streamlit as st

from app_model.db import connect_database
from app_model.records import get_all_records
from app_model.schema import create_reset_table, create_user_table
from app_model.users import login_user, register_user, request_reset, reset_password

st.set_page_config(page_title="Earthquakes dashboard", page_icon="")

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.username = ""


def login_page():
    st.title("🔐 Login")
    tab_login, tab_register, tab_reset = st.tabs(["Login", "Register", "Reset Password"])

    with tab_login:
        username = st.text_input("Username", key="login_user")
        password = st.text_input("Password", type="password", key="login_pass")
        if st.button("Login"):
            conn = connect_database()
            create_user_table(conn)
            ok, message = login_user(conn, username, password)
            conn.close()
            if ok:
                st.session_state.logged_in = True
                st.session_state.username = username.strip()
                st.rerun()
            else:
                st.error(message)

    with tab_register:
        username = st.text_input("Username", key="reg_user")
        password = st.text_input("Password (8 characters min.)", type="password", key="reg_pass")
        if st.button("Create account"):
            conn = connect_database()
            create_user_table(conn)
            ok, message = register_user(conn, username, password)
            conn.close()
            (st.success if ok else st.error)(message)

    with tab_reset:
        username = st.text_input("Username", key="reset_user")
        if st.button("Generate code"):
            conn = connect_database()
            create_user_table(conn)
            create_reset_table(conn)
            code = request_reset(conn, username)
            conn.close()
            if code:
                st.info(f"Your code (valid 5 min): **{code}**")
            else:
                st.error("User not found.")

        code = st.text_input("Code", key="reset_code")
        new_password = st.text_input("New password", type="password", key="reset_new")
        if st.button("Change password"):
            conn = connect_database()
            create_reset_table(conn)
            ok, message = reset_password(conn, username, code, new_password)
            conn.close()
            (st.success if ok else st.error)(message)


def dashboard_page():
    st.title("🌍 Dashboard earthquake")
    st.sidebar.write(f"Logged in as: **{st.session_state.username}**")
    if st.sidebar.button("Log out"):
        st.session_state.logged_in = False
        st.session_state.username = ""
        st.rerun()

    conn = connect_database()
    df = get_all_records(conn)
    conn.close()

    col1, col2, col3 = st.columns(3)
    col1.metric("Earthquake", len(df))
    col2.metric("Magnitude average", round(df["mag"].mean(), 2))
    col3.metric("Magnitude maximum", df["mag"].max())

    st.subheader("Number of earthquake by magnitude type")
    st.bar_chart(df.groupby("mag_type").size())

    st.subheader("Average magnitude by type")
    st.bar_chart(df.groupby("mag_type")["mag"].mean())

    st.subheader("Data")
    st.dataframe(df)


if st.session_state.logged_in:
    dashboard_page()
else:
    login_page()
