import streamlit as st
import sqlite3
from datetime import datetime
from fpdf import FPDF
import pandas as pd
import os

# ---------------- DB ----------------
conn = sqlite3.connect("vehicle.db", check_same_thread=False)
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS mechanic(
    id INTEGER PRIMARY KEY,
    name TEXT,
    specialization TEXT,
    password TEXT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS service(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_name TEXT,
    phone TEXT,
    vehicle_no TEXT,
    vehicle_type TEXT,
    repair TEXT,
    status TEXT,
    mechanic_id INTEGER,
    date TEXT,
    invoice TEXT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS stock(
    part TEXT PRIMARY KEY,
    qty INTEGER
)
""")

# Initial stock
stock_items = [
    ("Brake Pad", 10),
    ("Engine Oil", 15),
    ("Clutch Wire", 8),
    ("Air Filter", 12)
]
cur.executemany("INSERT OR IGNORE INTO stock VALUES (?,?)", stock_items)
conn.commit()

# ---------------- SESSION ----------------
if "role" not in st.session_state:
    st.session_state.role = None

def logout():
    st.session_state.clear()
    st.rerun()

# ---------------- LOGIN ----------------
def login():
    st.title("🔐 Vehicle Service Login")
    role = st.selectbox("Login As", ["Admin", "Mechanic", "Customer"])

    if role == "Admin":
        aid = st.text_input("Admin ID")
        pwd = st.text_input("Password", type="password")
        if st.button("Login"):
            if aid == "admin" and pwd == "admin123":
                st.session_state.role = "admin"
                st.rerun()
            else:
                st.error("Invalid Admin Login")

    elif role == "Mechanic":
        mid = st.text_input("Mechanic ID")
        pwd = st.text_input("Password", type="password")
        if st.button("Login"):
            cur.execute(
                "SELECT * FROM mechanic WHERE id=? AND password=?",
                (mid, pwd)
            )
            mech = cur.fetchone()
            if mech:
                st.session_state.role = "mechanic"
                st.session_state.mid = mid
                st.session_state.mname = mech[1]
                st.rerun()
            else:
                st.error("Invalid Mechanic Login")

    else:
        cname = st.text_input("Customer Name")
        phone = st.text_input("Phone Number")
        if st.button("Login"):
            if cname and phone:
                st.session_state.role = "customer"
                st.session_state.cname = cname
                st.session_state.phone = phone
                st.rerun()
            else:
                st.error("Enter all details")

# ---------------- ADMIN ----------------
def admin_dashboard():
    st.header("👨‍💼 Admin Dashboard")
    st.button("🚪 Logout", on_click=logout)

    tab1, tab2, tab3 = st.tabs(
        ["➕ Add Mechanic", "📋 Services", "📦 Stock"]
    )

    with tab1:
        st.subheader("Add Mechanic")
        mid = st.number_input("Mechanic ID", step=1)
        name = st.text_input("Name")
        spec = st.selectbox(
            "Specialization",
            ["Bike", "Car", "Electrical", "General"]
        )
        pwd = st.text_input("Password", type="password")
        if st.button("Add Mechanic"):
            cur.execute(
                "INSERT OR IGNORE INTO mechanic VALUES (?,?,?,?)",
                (mid, name, spec, pwd)
            )
            conn.commit()
            st.success("Mechanic Added")

        cur.execute("SELECT id,name,specialization FROM mechanic")
        df = pd.DataFrame(
            cur.fetchall(),
            columns=["ID", "Name", "Specialization"]
        )
        st.table(df)

    with tab2:
        cur.execute("SELECT * FROM service")
        df = pd.DataFrame(
            cur.fetchall(),
            columns=[
                "ID","Customer","Phone","Vehicle No",
                "Vehicle Type","Repair","Status",
                "Mechanic ID","Date","Invoice"
            ]
        )
        st.table(df)

    with tab3:
        cur.execute("SELECT * FROM stock")
        df = pd.DataFrame(
            cur.fetchall(),
            columns=["Part", "Quantity"]
        )
        st.table(df)

# ---------------- MECHANIC ----------------
def mechanic_dashboard():
    st.header(f"🔧 Mechanic Dashboard ({st.session_state.mname})")
    st.button("🚪 Logout", on_click=logout)

    cur.execute(
        "SELECT * FROM service WHERE status='Pending'"
    )
    services = cur.fetchall()

    if services:
        df = pd.DataFrame(
            services,
            columns=[
                "ID","Customer","Phone","Vehicle No",
                "Vehicle Type","Repair","Status",
                "Mechanic ID","Date","Invoice"
            ]
        )
        st.table(df)

    for s in services:
        if st.button(f"Complete Service ID {s[0]}"):
            pdf = FPDF()
            pdf.add_page()
            pdf.set_font("Arial", size=12)
            pdf.cell(200, 10, "Vehicle Service Invoice", ln=1)
            pdf.cell(200, 10, f"Customer: {s[1]}", ln=1)
            pdf.cell(200, 10, f"Vehicle No: {s[3]}", ln=1)
            pdf.cell(200, 10, f"Repair: {s[5]}", ln=1)

            fname = f"invoice_{s[0]}.pdf"
            pdf.output(fname)

            cur.execute("""
                UPDATE service
                SET status='Completed',
                    mechanic_id=?,
                    invoice=?
                WHERE id=?
            """, (st.session_state.mid, fname, s[0]))

            cur.execute(
                "UPDATE stock SET qty = qty-1 WHERE part=?",
                (s[5],)
            )
            conn.commit()
            st.success("Service Completed")
            st.rerun()

# ---------------- CUSTOMER ----------------
def customer_dashboard():
    st.header("👤 Customer Dashboard")
    st.button("🚪 Logout", on_click=logout)

    vno = st.text_input("Vehicle Number")
    vtype = st.selectbox("Vehicle Type", ["Bike", "Car"])
    repair = st.selectbox(
        "Repair Type",
        ["Brake Pad", "Engine Oil", "Clutch Wire", "Air Filter"]
    )

    if st.button("Apply Service"):
        cur.execute("""
            INSERT INTO service
            (customer_name, phone, vehicle_no,
             vehicle_type, repair, status, date)
            VALUES (?,?,?,?,?,'Pending',?)
        """, (
            st.session_state.cname,
            st.session_state.phone,
            vno, vtype, repair,
            datetime.now()
        ))
        conn.commit()
        st.success("Service Requested")

    cur.execute(
        "SELECT * FROM service WHERE phone=?",
        (st.session_state.phone,)
    )
    rows = cur.fetchall()
    if rows:
        df = pd.DataFrame(
            rows,
            columns=[
                "ID","Customer","Phone","Vehicle No",
                "Vehicle Type","Repair","Status",
                "Mechanic ID","Date","Invoice"
            ]
        )
        st.table(df)

        for r in rows:
            if r[9] and os.path.exists(r[9]):
                with open(r[9], "rb") as f:
                    st.download_button(
                        "⬇ Download Invoice",
                        f,
                        file_name=r[9]
                    )

# ---------------- ROUTER ----------------
if st.session_state.role is None:
    login()
elif st.session_state.role == "admin":
    admin_dashboard()
elif st.session_state.role == "mechanic":
    mechanic_dashboard()
else:
    customer_dashboard()