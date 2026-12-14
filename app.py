from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import sqlite3
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).parent
DB = ROOT / "garage.db"
app = FastAPI(title="AutoPilot Garage AI", version="0.1.0")
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
templates = Jinja2Templates(directory=ROOT / "templates")

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS customers(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            phone TEXT NOT NULL, created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS vehicles(
            id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER NOT NULL,
            make_model TEXT NOT NULL, registration TEXT, year INTEGER,
            FOREIGN KEY(customer_id) REFERENCES customers(id))""")
        con.execute("""CREATE TABLE IF NOT EXISTS bookings(
            id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER NOT NULL,
            vehicle_id INTEGER, service TEXT NOT NULL, appointment_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Заявка',
            FOREIGN KEY(customer_id) REFERENCES customers(id),
            FOREIGN KEY(vehicle_id) REFERENCES vehicles(id))""")

init_db()

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    with db() as con:
        customers = con.execute("SELECT COUNT(*) n FROM customers").fetchone()["n"]
        vehicles = con.execute("SELECT COUNT(*) n FROM vehicles").fetchone()["n"]
        bookings = con.execute("SELECT COUNT(*) n FROM bookings").fetchone()["n"]
        recent = con.execute("""SELECT b.id, c.name, c.phone, v.make_model, b.service,
            b.appointment_at, b.status FROM bookings b
            JOIN customers c ON c.id=b.customer_id
            LEFT JOIN vehicles v ON v.id=b.vehicle_id
            ORDER BY b.id DESC LIMIT 10""").fetchall()
    return templates.TemplateResponse("index.html", {"request": request,
        "customers": customers, "vehicles": vehicles, "bookings": bookings, "recent": recent})

@app.get("/booking", response_class=HTMLResponse)
def booking_form(request: Request):
    with db() as con:
        customers = con.execute("SELECT id,name,phone FROM customers ORDER BY name").fetchall()
        vehicles = con.execute("SELECT id,make_model,registration,customer_id FROM vehicles ORDER BY make_model").fetchall()
    return templates.TemplateResponse("booking.html", {"request": request, "customers": customers, "vehicles": vehicles})

@app.post("/booking")
def create_booking(customer_id: int = Form(...), vehicle_id: int = Form(None),
                   service: str = Form(...), appointment_at: str = Form(...)):
    with db() as con:
        con.execute("INSERT INTO bookings(customer_id,vehicle_id,service,appointment_at) VALUES(?,?,?,?)",
                    (customer_id, vehicle_id or None, service.strip(), appointment_at))
    return RedirectResponse("/", status_code=303)

@app.get("/customers", response_class=HTMLResponse)
def customers_page(request: Request):
    with db() as con:
        customers = con.execute("""SELECT c.*, COUNT(v.id) vehicle_count FROM customers c
            LEFT JOIN vehicles v ON v.customer_id=c.id GROUP BY c.id ORDER BY c.id DESC""").fetchall()
    return templates.TemplateResponse("customers.html", {"request": request, "customers": customers})

@app.post("/customers")
def add_customer(name: str = Form(...), phone: str = Form(...)):
    with db() as con:
        con.execute("INSERT INTO customers(name,phone,created_at) VALUES(?,?,?)",
                    (name.strip(), phone.strip(), datetime.now().isoformat(timespec="minutes")))
    return RedirectResponse("/customers", status_code=303)

@app.get("/vehicles", response_class=HTMLResponse)
def vehicles_page(request: Request):
    with db() as con:
        customers = con.execute("SELECT id,name FROM customers ORDER BY name").fetchall()
        vehicles = con.execute("""SELECT v.*,c.name customer_name FROM vehicles v
            JOIN customers c ON c.id=v.customer_id ORDER BY v.id DESC""").fetchall()
    return templates.TemplateResponse("vehicles.html", {"request": request, "customers": customers, "vehicles": vehicles})

@app.post("/vehicles")
def add_vehicle(customer_id: int = Form(...), make_model: str = Form(...),
                registration: str = Form(""), year: int = Form(None)):
    with db() as con:
        con.execute("INSERT INTO vehicles(customer_id,make_model,registration,year) VALUES(?,?,?,?)",
                    (customer_id, make_model.strip(), registration.strip(), year or None))
    return RedirectResponse("/vehicles", status_code=303)

@app.get("/health")
def health():
    return {"status": "ok", "product": "AutoPilot Garage AI", "version": "0.1.0"}
