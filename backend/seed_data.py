import json
import datetime
from sqlalchemy.orm import Session
from database import engine, SessionLocal, Base
from models import (
    BusinessProfile,
    Customer,
    CustomerMeasurement,
    CustomerPreference,
    Order,
    OrderItem,
    HistoricalMeasurementSnapshot,
    Payment,
    Expense,
    LabourRecord,
    PersonalisedVocabulary,
    Reminder,
    ConfirmedAction,
    BusinessRecommendation,
)


def seed_database():
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()

    try:
        # Check if already seeded with Neha Sharma
        existing = db.query(Customer).filter(Customer.name == "Neha Sharma").first()
        if existing:
            print("Database already contains seed data. Skipping re-seed.")
            return

        print("Seeding 6 months of realistic tailoring demo data for Asha...")

        # 1. Business Profile
        profile = BusinessProfile(
            business_name="Asha Tailoring Studio",
            owner_name="Asha Devi",
            profession="Tailor",
            currency="₹",
            phone="+91 98112 34567",
            desired_hourly_earnings_paise=20000,  # ₹200.00 / hr
            daily_availability_hours=8.0,
            working_days_per_week=6,
            preferred_language="Hinglish",
            voice_playback_speed=1.0,
        )
        db.add(profile)
        db.flush()

        # 2. Customers
        # Neha Sharma (Key persona: 36 bust, 30 waist, past Diwali suit)
        neha_s = Customer(
            name="Neha Sharma",
            phone="+91 98765 11111",
            address="A-42, Sector 15, Rohini, Delhi",
            notes="Prefers comfortable cotton lining and neat piping.",
            is_repeat=True,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=120),
        )
        db.add(neha_s)
        db.flush()

        neha_s_meas = CustomerMeasurement(
            customer_id=neha_s.id,
            bust=36.0,
            waist=30.0,
            hips=38.0,
            length=40.0,
            shoulder=14.5,
            sleeves=7.0,  # half sleeves
            neck_front=6.5,
            neck_back=5.0,
            armhole=15.0,
            inseam=36.0,
            custom_json=json.dumps({"notes": "Comfortable fitting with side slits"}),
        )
        db.add(neha_s_meas)

        db.add(
            CustomerPreference(
                customer_id=neha_s.id,
                garment_category="Suit",
                preferred_fit="Regular Fit",
                preferred_neck="Round Neck",
                preferred_sleeves="Half Sleeves",
                fabric_notes="Pure cotton or chanderi",
            )
        )

        # Neha Verma (Key persona for ambiguity disambiguation)
        neha_v = Customer(
            name="Neha Verma",
            phone="+91 98765 22222",
            address="Flat 204, Green Park Enclave, Delhi",
            notes="College student, likes crop blouses and modern kurtis.",
            is_repeat=True,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=90),
        )
        db.add(neha_v)
        db.flush()

        neha_v_meas = CustomerMeasurement(
            customer_id=neha_v.id,
            bust=34.0,
            waist=28.0,
            hips=36.0,
            length=38.0,
            shoulder=14.0,
            sleeves=5.0,
            neck_front=7.0,
            neck_back=6.0,
            armhole=14.0,
        )
        db.add(neha_v_meas)

        # Other customers across 6 months
        priya = Customer(
            name="Priya Gupta",
            phone="+91 98100 33333",
            address="C-12, Model Town, Delhi",
            notes="Regular partywear customer, good paymaster.",
            is_repeat=True,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=150),
        )
        db.add(priya)

        sunita = Customer(
            name="Sunita Mehta",
            phone="+91 98200 44444",
            address="B-3, Shalimar Bagh, Delhi",
            notes="Strict on delivery timelines. Orders blouses and sarees.",
            is_repeat=True,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=180),
        )
        db.add(sunita)

        pooja = Customer(
            name="Pooja Sen",
            phone="+91 98300 55555",
            address="D-8, Pitampura, Delhi",
            notes="Wedding specialist. Orders Lehengas and Gowns.",
            is_repeat=True,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=160),
        )
        db.add(pooja)

        # Inactive customer (ordered > 60 days ago)
        anjali = Customer(
            name="Anjali Rao",
            phone="+91 98400 66666",
            address="Pocket 4, Sector 9, Rohini, Delhi",
            notes="Has not visited in over 2 months. Send re-engagement promo.",
            is_repeat=False,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=110),
        )
        db.add(anjali)

        rekha = Customer(
            name="Rekha Devi",
            phone="+91 98500 77777",
            address="Sector 16, Rohini, Delhi",
            notes="Needs follow-up for pending balance.",
            is_repeat=False,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=40),
        )
        db.add(rekha)

        db.flush()

        # Add measurements for other customers
        for cust, b, w in [(priya, 38.0, 32.0), (sunita, 40.0, 36.0), (pooja, 36.0, 29.0), (anjali, 35.0, 30.0), (rekha, 37.0, 33.0)]:
            db.add(
                CustomerMeasurement(
                    customer_id=cust.id,
                    bust=b,
                    waist=w,
                    hips=w + 8,
                    length=42.0,
                    shoulder=15.0,
                    sleeves=12.0,
                )
            )

        db.flush()

        # 3. Orders & Historical Snapshots
        # Order 1: Neha Sharma's previous paid Diwali suit (₹800 paid, half sleeves, Diwali theme)
        diwali_date = datetime.datetime.utcnow() - datetime.timedelta(days=45)
        order_neha_diwali = Order(
            order_number="ORD-2026-089",
            customer_id=neha_s.id,
            garment_type="Suit",
            specifications="Diwali festival special embroidered suit, half sleeves, round neck, cotton lining",
            design_preferences="Golden zari piping on hem and neckline",
            total_amount_paise=80000,  # ₹800
            advance_payment_paise=80000,  # ₹800 fully paid
            remaining_dues_paise=0,
            material_expense_paise=14000,  # ₹140
            labour_hours=3.5,
            delivery_date=diwali_date,
            status="delivered",
            work_progress_pct=100,
            created_at=diwali_date - datetime.timedelta(days=5),
        )
        db.add(order_neha_diwali)
        db.flush()

        db.add(
            HistoricalMeasurementSnapshot(
                order_id=order_neha_diwali.id,
                snapshot_json=json.dumps({
                    "bust": 36.0,
                    "waist": 30.0,
                    "hips": 38.0,
                    "sleeves": 7.0,  # half sleeves
                    "neck_front": 6.5,
                    "length": 40.0,
                    "garment_category": "Suit",
                }),
                created_at=order_neha_diwali.created_at,
            )
        )

        db.add(
            Payment(
                order_id=order_neha_diwali.id,
                customer_id=neha_s.id,
                amount_paise=80000,
                payment_method="UPI",
                payment_date=diwali_date - datetime.timedelta(days=1),
                notes="Diwali suit advance and final clearance",
            )
        )

        db.add(
            Expense(
                order_id=order_neha_diwali.id,
                category="Material",
                description="Zari thread, lining fabric, buttons for Neha Diwali suit",
                amount_paise=14000,  # ₹140
                expense_date=diwali_date - datetime.timedelta(days=3),
            )
        )

        db.add(
            LabourRecord(
                order_id=order_neha_diwali.id,
                hours_spent=3.5,
                activity_description="Cutting, stitching, and finishing Diwali suit",
                logged_date=diwali_date - datetime.timedelta(days=1),
            )
        )

        # Order 2: Neha Verma's previous Kurti
        order_neha_v = Order(
            order_number="ORD-2026-074",
            customer_id=neha_v.id,
            garment_type="Kurti",
            specifications="A-line floral kurti with boat neck",
            total_amount_paise=55000,  # ₹550
            advance_payment_paise=55000,
            remaining_dues_paise=0,
            material_expense_paise=8000,  # ₹80
            labour_hours=2.0,
            delivery_date=datetime.datetime.utcnow() - datetime.timedelta(days=60),
            status="delivered",
            work_progress_pct=100,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=66),
        )
        db.add(order_neha_v)

        # Order 3: Priya Gupta - Wedding Lehenga (High yield: ₹3,500, 9 hours)
        order_priya_lehenga = Order(
            order_number="ORD-2026-095",
            customer_id=priya.id,
            garment_type="Lehenga",
            specifications="Bridal sister lehenga, heavy can-can, double dupatta fitting",
            total_amount_paise=350000,  # ₹3,500
            advance_payment_paise=310000,  # ₹3,100 paid
            remaining_dues_paise=40000,   # ₹400 pending!
            material_expense_paise=65000,  # ₹650
            labour_hours=9.0,
            delivery_date=datetime.datetime.utcnow() - datetime.timedelta(days=8),
            status="completed",
            work_progress_pct=100,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=20),
        )
        db.add(order_priya_lehenga)

        # Order 4: Sunita Mehta - Designer Blouses (Demonstrating underpricing: ₹450, 3 hours -> ₹120/hr!)
        order_sunita_blouse = Order(
            order_number="ORD-2026-102",
            customer_id=sunita.id,
            garment_type="Blouse",
            specifications="Princess cut padded blouse with dori latkan",
            total_amount_paise=45000,  # ₹450
            advance_payment_paise=45000,
            remaining_dues_paise=0,
            material_expense_paise=9000,  # ₹90
            labour_hours=3.0,  # 3 hrs -> earnings = 360 / 3 = 120/hr! Below 200/hr target
            delivery_date=datetime.datetime.utcnow() - datetime.timedelta(days=12),
            status="delivered",
            work_progress_pct=100,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=18),
        )
        db.add(order_sunita_blouse)

        # Order 5: Pooja Sen - Anarkali Gown
        order_pooja_anarkali = Order(
            order_number="ORD-2026-108",
            customer_id=pooja.id,
            garment_type="Anarkali",
            specifications="Floor length 32-kali georgette anarkali with santoon lining",
            total_amount_paise=180000,  # ₹1,800
            advance_payment_paise=100000,  # ₹1,000 paid
            remaining_dues_paise=80000,   # ₹800 pending
            material_expense_paise=35000,  # ₹350
            labour_hours=5.5,
            delivery_date=datetime.datetime.utcnow() - datetime.timedelta(days=3),
            status="delivered",
            work_progress_pct=100,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=15),
        )
        db.add(order_pooja_anarkali)

        # Order 6: Anjali Rao - Past Kurti (Inactive customer example)
        order_anjali = Order(
            order_number="ORD-2026-052",
            customer_id=anjali.id,
            garment_type="Kurti",
            specifications="Daily wear cotton straight kurti",
            total_amount_paise=45000,  # ₹450
            advance_payment_paise=45000,
            remaining_dues_paise=0,
            material_expense_paise=6000,
            labour_hours=1.5,
            delivery_date=datetime.datetime.utcnow() - datetime.timedelta(days=75),
            status="delivered",
            work_progress_pct=100,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=80),
        )
        db.add(order_anjali)

        # Order 7: Rekha Devi - Overdue / In Progress Suit with pending dues
        order_rekha = Order(
            order_number="ORD-2026-114",
            customer_id=rekha.id,
            garment_type="Suit",
            specifications="Patiala salwar suit with contrast dupatta",
            total_amount_paise=85000,  # ₹850
            advance_payment_paise=20000,  # ₹200 advance
            remaining_dues_paise=65000,   # ₹650 pending!
            material_expense_paise=15000,  # ₹150
            labour_hours=3.5,
            delivery_date=datetime.datetime.utcnow() + datetime.timedelta(days=1),
            status="in_progress",
            work_progress_pct=60,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=4),
        )
        db.add(order_rekha)

        # Order 8: Sunita Mehta - Upcoming delivery (Tomorrow)
        order_sunita_upcoming = Order(
            order_number="ORD-2026-118",
            customer_id=sunita.id,
            garment_type="Suit",
            specifications="Chiffon suit with interlock and invisible hem",
            total_amount_paise=90000,  # ₹900
            advance_payment_paise=40000,
            remaining_dues_paise=50000,  # ₹500
            material_expense_paise=16000,
            labour_hours=3.5,
            delivery_date=datetime.datetime.utcnow() + datetime.timedelta(days=1),
            status="pending",
            work_progress_pct=30,
            created_at=datetime.datetime.utcnow() - datetime.timedelta(days=2),
        )
        db.add(order_sunita_upcoming)

        db.flush()

        # Add payments for past orders
        db.add(Payment(order_id=order_priya_lehenga.id, customer_id=priya.id, amount_paise=310000, payment_method="UPI", notes="Lehenga advance payment"))
        db.add(Payment(order_id=order_sunita_blouse.id, customer_id=sunita.id, amount_paise=45000, payment_method="Cash", notes="Blouse full payment"))
        db.add(Payment(order_id=order_pooja_anarkali.id, customer_id=pooja.id, amount_paise=100000, payment_method="UPI", notes="Anarkali advance"))
        db.add(Payment(order_id=order_rekha.id, customer_id=rekha.id, amount_paise=20000, payment_method="Cash", notes="Suit advance"))
        db.add(Payment(order_id=order_sunita_upcoming.id, customer_id=sunita.id, amount_paise=40000, payment_method="Cash", notes="Suit advance"))

        # Add overhead expenses (shop electricity, sewing machine oil)
        db.add(Expense(order_id=None, category="Maintenance", description="Sewing machine oil, needles and servicing", amount_paise=35000, expense_date=datetime.datetime.utcnow() - datetime.timedelta(days=15)))
        db.add(Expense(order_id=None, category="Electricity", description="Workshop power bill", amount_paise=75000, expense_date=datetime.datetime.utcnow() - datetime.timedelta(days=25)))

        # Add Reminders
        db.add(
            Reminder(
                customer_id=priya.id,
                order_id=order_priya_lehenga.id,
                reminder_type="payment",
                title="Priya Gupta - Pending Dues ₹400",
                message="Lehenga delivered 8 days ago. Balance ₹400 pending.",
                draft_whatsapp_text="Namaste Priya ji! Asha Tailors se. Aapka lehenga deliver ho gaya tha. Baaki ₹400 jab suvidha ho bhej dijiyega. Dhanyawad!",
                due_date=datetime.datetime.utcnow() + datetime.timedelta(days=1),
                status="pending",
            )
        )
        db.add(
            Reminder(
                customer_id=sunita.id,
                order_id=order_sunita_upcoming.id,
                reminder_type="delivery",
                title="Sunita Mehta - Chiffon Suit Delivery Kal",
                message="Chiffon suit finishing and pressing pending.",
                draft_whatsapp_text="Namaste Sunita ji, aapka suit kal shaam tak tayyar ho jayega. Pick up karne aa sakti hain.",
                due_date=datetime.datetime.utcnow() + datetime.timedelta(days=1),
                status="pending",
            )
        )

        db.commit()
        print("Successfully seeded 6 months of demo data for Asha!")

    except Exception as e:
        db.rollback()
        print(f"Error seeding data: {e}")
        raise
    finally:
        db.close()


def reset_database():
    """Drops all tables and re-seeds cleanly."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    seed_database()


if __name__ == "__main__":
    seed_database()
