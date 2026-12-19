import streamlit as st
import sqlite3
import pandas as pd
from datetime import datetime

st.set_page_config(page_title="Primary School Management System", page_icon="🏫", layout="wide")

def init_db():
    conn = sqlite3.connect("primary_school.db")
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS pupils (
            admission_no TEXT PRIMARY KEY,
            upi_no TEXT,
            full_name TEXT NOT NULL,
            grade TEXT NOT NULL,
            guardian_name TEXT,
            guardian_phone TEXT,
            fee_balance REAL DEFAULT 0.0
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS fee_payments (
            receipt_id INTEGER PRIMARY KEY AUTOINCREMENT,
            admission_no TEXT,
            amount_paid REAL,
            payment_mode TEXT,
            reference_code TEXT,
            payment_date TEXT,
            recorded_by TEXT,
            FOREIGN KEY (admission_no) REFERENCES pupils(admission_no)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS cbc_assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admission_no TEXT,
            term TEXT,
            learning_area TEXT,
            rubric TEXT,
            teacher_comment TEXT,
            FOREIGN KEY (admission_no) REFERENCES pupils(admission_no)
        )
    """)
    conn.commit()
    conn.close()

USERS = {
    "headteacher": {
        "password": st.secrets["passwords"]["headteacher"],
        "role": "Headteacher",
        "name": "Headteacher"
    },
    "bursar": {
        "password": st.secrets["passwords"]["bursar"],
        "role": "Bursar",
        "name": "School Bursar"
    },
    "teacher": {
        "password": st.secrets["passwords"]["teacher"],
        "role": "Teacher",
        "name": "Class Teacher"
    }
}


if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_role = None
    st.session_state.user_name = None

def login_screen():
    st.title("🏫 Primary School Management Portal")
    st.subheader("Staff Login")
    with st.form("login_form"):
        username = st.text_input("Username (headteacher, bursar, or teacher)").strip().lower()
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Login"):
            if username in USERS and USERS[username]["password"] == password:
                st.session_state.logged_in = True
                st.session_state.user_role = USERS[username]["role"]
                st.session_state.user_name = USERS[username]["name"]
                st.rerun()
            else:
                st.error("Invalid username or password.")

if not st.session_state.logged_in:
    login_screen()
    st.stop()

init_db()

st.sidebar.title("🏫 School Portal")
st.sidebar.success(f"Logged in as: **{st.session_state.user_name}**")
if st.sidebar.button("Logout"):
    st.session_state.logged_in = False
    st.rerun()

st.sidebar.divider()

role = st.session_state.user_role
if role == "Headteacher":
    menu_options = ["Dashboard & Directory", "Register Pupil", "Fee Collection & Receipts", "CBC Assessments", "Admin Controls"]
elif role == "Bursar":
    menu_options = ["Dashboard & Directory", "Register Pupil", "Fee Collection & Receipts"]
else:
    menu_options = ["Dashboard & Directory", "CBC Assessments"]

menu = st.sidebar.radio("Navigation", menu_options)
GRADES = ["PP1", "PP2", "Grade 1", "Grade 2", "Grade 3", "Grade 4", "Grade 5", "Grade 6", "Grade 7 (JSS)", "Grade 8 (JSS)", "Grade 9 (JSS)"]

if menu == "Dashboard & Directory":
    st.title("📊 School Overview & Pupil Directory")
    conn = sqlite3.connect("primary_school.db")
    df = pd.read_sql_query("SELECT * FROM pupils", conn)
    conn.close()
    if df.empty:
        st.info("No pupils registered yet. Use 'Register Pupil' in the sidebar to add students.")
    else:
        col1, col2, col3 = st.columns(3)
        col1.metric("Total Enrolled Pupils", len(df))
        col2.metric("Total Pending Fees (Ksh)", f"{df['fee_balance'].sum():,.2f}")
        col3.metric("Pupils with Fee Balances", len(df[df['fee_balance'] > 0]))
        st.divider()
        f_col1, f_col2, f_col3 = st.columns([2, 1, 1])
        search = f_col1.text_input("Search by Name, Admission No, or UPI")
        grade_filter = f_col2.selectbox("Filter by Class", ["All Classes"] + GRADES)
        balance_only = f_col3.checkbox("Show Only Fee Balances > 0")
        if search:
            df = df[
                df["full_name"].str.contains(search, case=False, na=False) |
                df["admission_no"].str.contains(search, case=False, na=False) |
                df["upi_no"].str.contains(search, case=False, na=False)
            ]
        if grade_filter != "All Classes":
            df = df[df["grade"] == grade_filter]
        if balance_only:
            df = df[df["fee_balance"] > 0]
        st.dataframe(df, use_container_width=True, hide_index=True)

elif menu == "Register Pupil":
    st.title("📝 Register New Pupil")
    with st.form("reg_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        adm = c1.text_input("Admission Number * (e.g., ADM-101)")
        upi = c2.text_input("NEMIS / UPI Number (Optional)")
        name = st.text_input("Pupil Full Name *")
        grade = st.selectbox("Class / Grade *", GRADES)
        c3, c4 = st.columns(2)
        g_name = c3.text_input("Parent / Guardian Name")
        g_phone = c4.text_input("Guardian Phone (e.g., 0712345678)")
        init_fee = st.number_input("Term Fee & Lunch Balance (Ksh)", min_value=0.0, step=500.0)
        if st.form_submit_button("Save Pupil Record"):
            if not adm or not name:
                st.error("Admission Number and Pupil Name are required.")
            else:
                conn = sqlite3.connect("primary_school.db")
                c = conn.cursor()
                try:
                    c.execute(
                        "INSERT INTO pupils VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (adm.strip().upper(), upi.strip().upper(), name.strip(), grade, g_name.strip(), g_phone.strip(), init_fee)
                    )
                    conn.commit()
                    st.success(f"{name} ({adm.upper()}) added to {grade}!")
                except sqlite3.IntegrityError:
                    st.error("That Admission Number already exists.")
                finally:
                    conn.close()

elif menu == "Fee Collection & Receipts":
    st.title("💰 Fee Collection & Receipts")
    conn = sqlite3.connect("primary_school.db")
    pupils_df = pd.read_sql_query("SELECT admission_no, full_name, grade, fee_balance, guardian_phone FROM pupils", conn)
    if pupils_df.empty:
        st.info("Register pupils first before recording payments.")
    else:
        tab1, tab2 = st.tabs(["Record Payment", "Payment History & Receipts"])
        with tab1:
            pupils_df["label"] = pupils_df["admission_no"] + " - " + pupils_df["full_name"] + " (" + pupils_df["grade"] + ")"
            selected_label = st.selectbox("Select Pupil", pupils_df["label"].tolist())
            selected_adm = selected_label.split(" - ")[0]
            pupil_row = pupils_df[pupils_df["admission_no"] == selected_adm].iloc[0]
            st.info(f"Current Fee Balance for **{pupil_row['full_name']}**: **Ksh {pupil_row['fee_balance']:,.2f}**")
            with st.form("payment_form", clear_on_submit=True):
                amount = st.number_input("Amount Paid (Ksh)", min_value=1.0, step=500.0)
                mode = st.selectbox("Payment Mode", ["M-Pesa", "Cash", "Bank Deposit", "Cheque"])
                ref = st.text_input("Transaction / Receipt Reference (e.g., M-Pesa Code)")
                if st.form_submit_button("Confirm Payment & Generate Receipt"):
                    new_balance = pupil_row["fee_balance"] - amount
                    date_str = datetime.now().strftime("%Y-%m-%d %H:%M")
                    c = conn.cursor()
                    c.execute(
                        "INSERT INTO fee_payments (admission_no, amount_paid, payment_mode, reference_code, payment_date, recorded_by) VALUES (?, ?, ?, ?, ?, ?)",
                        (selected_adm, amount, mode, ref.strip().upper(), date_str, st.session_state.user_name)
                    )
                    c.execute("UPDATE pupils SET fee_balance = ? WHERE admission_no = ?", (new_balance, selected_adm))
                    conn.commit()
                    st.success("Payment recorded successfully!")
                    receipt_text = (
                        f"OFFICIAL FEE RECEIPT\n"
                        f"Pupil: {pupil_row['full_name']} ({selected_adm})\n"
                        f"Class: {pupil_row['grade']}\n"
                        f"Paid: Ksh {amount:,.2f} via {mode} ({ref.upper()})\n"
                        f"New Balance: Ksh {new_balance:,.2f}\n"
                        f"Date: {date_str}"
                    )
                    st.text_area("Copy & Send Receipt via WhatsApp/SMS:", receipt_text, height=160)
        with tab2:
            payments_df = pd.read_sql_query("""
                SELECT f.receipt_id AS Receipt_No, f.admission_no AS Adm_No, p.full_name AS Pupil, 
                       f.amount_paid AS Amount, f.payment_mode AS Mode, f.reference_code AS Ref, f.payment_date AS Date
                FROM fee_payments f
                JOIN pupils p ON f.admission_no = p.admission_no
                ORDER BY f.receipt_id DESC
            """, conn)
            st.dataframe(payments_df, use_container_width=True, hide_index=True)
    conn.close()

elif menu == "CBC Assessments":
    st.title("📚 CBC Learning Area Assessments")
    conn = sqlite3.connect("primary_school.db")
    pupils_df = pd.read_sql_query("SELECT admission_no, full_name, grade FROM pupils", conn)
    if pupils_df.empty:
        st.info("Register pupils first before entering CBC assessments.")
    else:
        tab1, tab2 = st.tabs(["Enter CBC Rubric", "View Learner Report"])
        with tab1:
            pupils_df["label"] = pupils_df["admission_no"] + " - " + pupils_df["full_name"] + " (" + pupils_df["grade"] + ")"
            selected_pupil = st.selectbox("Select Learner", pupils_df["label"].tolist())
            adm_no = selected_pupil.split(" - ")[0]
            with st.form("cbc_form", clear_on_submit=True):
                c1, c2 = st.columns(2)
                term = c1.selectbox("Term", ["Term 1", "Term 2", "Term 3"])
                subject = c2.selectbox("Learning Area", [
                    "Mathematics", "English", "Kiswahili", "Environmental Activities",
                    "Integrated Science", "Agriculture & Nutrition", "Social Studies",
                    "CRE / IRE", "Creative Arts & Sports"
                ])
                rubric = st.selectbox("Performance Level", [
                    "EE - Exceeding Expectations",
                    "ME - Meeting Expectations",
                    "AE - Approaching Expectations",
                    "BE - Below Expectations"
                ])
                comment = st.text_input("Teacher's Remark (Optional)")
                if st.form_submit_button("Save Assessment"):
                    c = conn.cursor()
                    c.execute(
                        "INSERT INTO cbc_assessments (admission_no, term, learning_area, rubric, teacher_comment) VALUES (?, ?, ?, ?, ?)",
                        (adm_no, term, subject, rubric, comment)
                    )
                    conn.commit()
                    st.success(f"Saved {subject} rubric for {selected_pupil}!")
        with tab2:
            report_df = pd.read_sql_query("""
                SELECT a.term AS Term, p.full_name AS Pupil, p.grade AS Class,
                       a.learning_area AS Learning_Area, a.rubric AS Rubric, a.teacher_comment AS Remark
                FROM cbc_assessments a
                JOIN pupils p ON a.admission_no = p.admission_no
                ORDER BY a.id DESC
            """, conn)
            st.dataframe(report_df, use_container_width=True, hide_index=True)
    conn.close()

elif menu == "Admin Controls":
    st.title("⚙️ Headteacher Admin Controls")
    st.subheader("Add Termly Fees to All Pupils")
    add_amount = st.number_input("Amount to Bill All Active Pupils (Ksh)", min_value=0.0, step=500.0)
    if st.button("Apply Termly Billing"):
        conn = sqlite3.connect("primary_school.db")
        c = conn.cursor()
        c.execute("UPDATE pupils SET fee_balance = fee_balance + ?", (add_amount,))
        conn.commit()
        conn.close()
        st.success(f"Added Ksh {add_amount:,.2f} to all pupils' balances.")
