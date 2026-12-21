"""
users.py - Week 10: everything about users, now stored in the database.

generate_hash and is_valid_hash are the Week 9 functions, unchanged.
register_user and login_user keep the same shape: they return (True or False, message).
"""

import re
import secrets
import sqlite3
import time

import bcrypt


# ---- passwords (Week 9) -----------------------------------------------------

# Each rule = (regex, message shown if the password does NOT match it)
PASSWORD_RULES = [
    (r"^\S{8,}$",       "at least 8 characters, no spaces"),
    (r"[A-Z]",           "one uppercase letter"),
    (r"[a-z]",           "one lowercase letter"),
    (r"\d",              "one digit"),
    (r"[^\w\s]",         "one special character (!@#$...)"),
]


def validate_password(password):
    """Check a password against the regex rules. Returns (True or False, a message)."""
    missing = [msg for pattern, msg in PASSWORD_RULES if not re.search(pattern, password)]
    if missing:
        return False, "Password needs: " + ", ".join(missing) + "."
    return True, "OK"


def generate_hash(password):
    """Turn a password into a bcrypt hash (returned as text)."""
    byte_password = password.encode("utf-8")
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(byte_password, salt)
    return hashed.decode("utf-8")


def is_valid_hash(password, hashed):
    """True if the password matches the stored hash."""
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


# ---- SQL: create, read, update, delete -------------------------------------

def add_user(conn, username, password_hash, role="user"):
    """INSERT one user. Raises sqlite3.IntegrityError if the username is taken."""
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        (username, password_hash, role),
    )
    conn.commit()


def get_user(conn, username):
    """SELECT one user: (id, username, password_hash, role), or None."""
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE username = ?", (username,))
    return cur.fetchone()


def get_all_users(conn):
    """SELECT every user."""
    cur = conn.cursor()
    cur.execute("SELECT * FROM users")
    return cur.fetchall()


def update_role(conn, username, new_role):
    """UPDATE one user's role."""
    cur = conn.cursor()
    cur.execute("UPDATE users SET role = ? WHERE username = ?", (new_role, username))
    conn.commit()


def delete_user(conn, username):
    """DELETE one user. (Without the WHERE it would delete everybody!)"""
    cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE username = ?", (username,))
    conn.commit()


# ---- register and log in (Week 9, now using the database) --------------------

def register_user(conn, username, password):
    """Add a new user. Returns (True or False, a message)."""
    username = username.strip()
    if username == "":
        return False, "Username cannot be empty."
    ok, message = validate_password(password)
    if not ok:
        return False, message
    try:
        add_user(conn, username, generate_hash(password))
    except sqlite3.IntegrityError:          # the UNIQUE rule on username
        return False, "That username is already taken."
    return True, "Registered. You can log in now."


def login_user(conn, username, password):
    """Check a username and password. Returns (True or False, a message)."""
    user = get_user(conn, username.strip())
    if user is not None and is_valid_hash(password, user[2]):
        return True, "Welcome back!"
    return False, "Wrong username or password."      # same message for both problems


def migrate_users_file(conn, path):
    """Copy the users from the Week 9 users.txt into the database. Returns how many were added."""
    if not path.exists():
        return 0
    added = 0
    with open(path, "r") as file:
        for line in file:
            name, password_hash = line.strip().split(",", 1)
            if get_user(conn, name) is None:
                add_user(conn, name, password_hash)
                added += 1
    return added


# ---- password reset ---------------------------------------------------------

def request_reset(conn, username):
    """Make an 8-digit code valid for 5 minutes. Returns the code, or None if the user does not exist."""
    if get_user(conn, username.strip()) is None:
        return None
    code = "".join(secrets.choice("0123456789") for _ in range(8))
    cur = conn.cursor()
    cur.execute(
        "INSERT OR REPLACE INTO password_resets (username, code_hash, expires_at) VALUES (?, ?, ?)",
        (username.strip(), generate_hash(code), time.time() + 300),
    )
    conn.commit()
    return code


def reset_password(conn, username, code, new_password):
    """Check the code, then set the new password. Returns (True or False, a message)."""
    ok, message = validate_password(new_password)
    if not ok:
        return False, message
    cur = conn.cursor()
    cur.execute("SELECT code_hash, expires_at FROM password_resets WHERE username = ?", (username.strip(),))
    row = cur.fetchone()
    if row is None or time.time() > row[1] or not is_valid_hash(code.strip(), row[0]):
        return False, "Invalid or expired code."
    cur.execute("UPDATE users SET password_hash = ? WHERE username = ?",
                (generate_hash(new_password), username.strip()))
    cur.execute("DELETE FROM password_resets WHERE username = ?", (username.strip(),))
    conn.commit()
    return True, "Password changed. You can log in now."
