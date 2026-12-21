import pandas as pd
import streamlit as st

from app_model.ai import ask_ai
from app_model.db import connect_database
from app_model.records import (
    add_record, delete_record, get_all_records, update_record,
)
from app_model.schema import create_reset_table, create_user_table
from app_model.users import login_user, register_user, request_reset, reset_password

st.set_page_config(page_title="COVID-19 dashboard", page_icon="🦠", layout="wide")

PASSWORD_HINT = "Min. 8 chars, 1 uppercase, 1 lowercase, 1 digit, 1 special character, no spaces."

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.username = ""
if "messages" not in st.session_state:
    st.session_state.messages = []


# login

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
        password = st.text_input("Password", type="password", key="reg_pass")
        st.caption(PASSWORD_HINT)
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
        st.caption(PASSWORD_HINT)
        if st.button("Change password"):
            conn = connect_database()
            create_reset_table(conn)
            ok, message = reset_password(conn, username, code, new_password)
            conn.close()
            (st.success if ok else st.error)(message)


# help

def load_df():
    conn = connect_database()
    df = get_all_records(conn)
    conn.close()
    return df


def to_python(value):
    """numpy -> plain Python (sqlite3 cannot store numpy numbers); NaN -> None."""
    if pd.isna(value):
        return None
    return value.item() if hasattr(value, "item") else value


def save_changes(original, edited):
    """Compare the table before/after editing and apply UPDATE / INSERT / DELETE."""
    conn = connect_database()
    columns = [c for c in original.columns if c != "row_id"]
    old = original.set_index("row_id")
    kept_ids = set(edited["row_id"].dropna().astype(int))
    updated = added = deleted = 0

    for row_id in old.index:                       # rows removed in the editor
        if int(row_id) not in kept_ids:
            deleted += delete_record(conn, int(row_id))

    for _, row in edited.iterrows():
        if pd.isna(row["row_id"]):                 # new row
            values = {c: to_python(row[c]) for c in columns if to_python(row[c]) is not None}
            if values:
                add_record(conn, values)
                added += 1
            continue
        row_id = int(row["row_id"])
        for c in columns:                          # changed cells
            new, previous = to_python(row[c]), to_python(old.at[row_id, c])
            if new != previous:
                updated += update_record(conn, row_id, c, new)

    conn.close()
    return updated, added, deleted


# dashboard 

def dashboard_page():
    st.title("🦠 Dashboard COVID-19")
    st.sidebar.write(f"Logged in as: **{st.session_state.username}**")
    df = load_df()
    st.sidebar.subheader("📊 Dashboard")
    st.sidebar.metric("Countries", len(df))
    st.sidebar.metric("Total cases", f"{int(df['cases'].sum()):,}")
    st.sidebar.metric("Total deaths", f"{int(df['deaths'].sum()):,}")
    st.sidebar.divider()

    if st.sidebar.button("Log out"):
        st.session_state.logged_in = False
        st.session_state.username = ""
        st.session_state.messages = []
        st.rerun()

    tab_stats, tab_edit, tab_chat = st.tabs(["📊 Stats", "✏️ Edit data", "🤖 AI chat"])

    # Stats 
    with tab_stats:
        continents = sorted(df["continent"].dropna().unique())
        chosen = st.multiselect("Continents", continents, default=continents)
        view = df[df["continent"].isin(chosen)]

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Countries", len(view))
        c2.metric("Total cases", f"{int(view['cases'].sum()):,}")
        c3.metric("Total deaths", f"{int(view['deaths'].sum()):,}")
        rate = view["deaths"].sum() / view["cases"].sum() * 100 if view["cases"].sum() else 0
        c4.metric("Death rate", f"{rate:.2f}%")

        left, right = st.columns(2)
        with left:
            st.subheader("Cases by continent")
            st.bar_chart(view.groupby("continent")["cases"].sum())
        with right:
            st.subheader("Deaths by continent")
            st.bar_chart(view.groupby("continent")["deaths"].sum())

        n = st.slider("Top N countries", 5, 30, 10)
        metric = st.selectbox("Rank by", ["cases", "deaths", "active", "recovered", "tests"])
        st.subheader(f"Top {n} countries by {metric}")
        st.bar_chart(view.nlargest(n, metric).set_index("country")[metric])

        st.subheader("Data")
        st.dataframe(view, use_container_width=True)

    #  Edit 
    with tab_edit:
        st.caption("Edit cells, add rows at the bottom, or select a row and press Delete. "
                   "Then click Save.")
        edited = st.data_editor(
            df, num_rows="dynamic", disabled=["row_id"],
            use_container_width=True, key="editor",
        )
        if st.button("💾 Save changes", type="primary"):
            updated, added, deleted = save_changes(df, edited)
            st.success(f"{updated} cell(s) updated, {added} row(s) added, {deleted} row(s) deleted.")
            st.rerun()

    # --- AI chat ---
    with tab_chat:
        st.caption("Ask anything about the data (it sees your latest edits).")
        if st.button("Clear chat"):
            st.session_state.messages = []
            st.rerun()

        for msg in st.session_state.messages:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        question = st.chat_input("e.g. Which continent has the highest death rate?")
        if question:
            st.session_state.messages.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown(question)
            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    answer = ask_ai(df, st.session_state.messages)
                st.markdown(answer)
            st.session_state.messages.append({"role": "assistant", "content": answer})


if st.session_state.logged_in:
    dashboard_page()
else:
    login_page()