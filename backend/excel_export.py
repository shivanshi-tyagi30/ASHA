import io
import datetime
from sqlalchemy.orm import Session
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from models import Customer, Order, Payment, Expense, LabourRecord
from schemas import paise_to_rupees
from analytics_engine import calculate_category_profitability


def create_excel_report(db: Session) -> io.BytesIO:
    wb = openpyxl.Workbook()
    # Remove default sheet
    wb.remove(wb.active)

    # Style definitions matching warm professional theme
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    title_font = Font(name="Calibri", size=14, bold=True, color="242321")
    regular_font = Font(name="Calibri", size=10, color="242321")
    bold_font = Font(name="Calibri", size=10, bold=True, color="242321")
    header_fill = PatternFill(start_color="6B4EFF", end_color="6B4EFF", fill_type="solid")
    subtle_fill = PatternFill(start_color="EEE9FF", end_color="EEE9FF", fill_type="solid")
    border_thin = Border(
        left=Side(style="thin", color="DED9CF"),
        right=Side(style="thin", color="DED9CF"),
        top=Side(style="thin", color="DED9CF"),
        bottom=Side(style="thin", color="DED9CF"),
    )

    def style_table(ws, headers, row_data, start_row=3, title=None):
        if title:
            ws.cell(row=1, column=1, value=title).font = title_font
            ws.cell(row=1, column=1).alignment = Alignment(vertical="center")

        # Header row
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=start_row, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = border_thin

        # Data rows
        current_row = start_row + 1
        for row in row_data:
            for col_idx, val in enumerate(row, 1):
                cell = ws.cell(row=current_row, column=col_idx, value=val)
                cell.font = regular_font
                cell.border = border_thin
                if isinstance(val, (int, float)):
                    cell.alignment = Alignment(horizontal="right")
                elif isinstance(val, datetime.datetime):
                    cell.value = val.strftime("%Y-%m-%d %H:%M")
                    cell.alignment = Alignment(horizontal="center")
                elif isinstance(val, datetime.date):
                    cell.value = val.strftime("%Y-%m-%d")
                    cell.alignment = Alignment(horizontal="center")
            current_row += 1

        # Auto fit column widths
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

    # 1. Sheet: Customers
    ws_customers = wb.create_sheet(title="Customers")
    cust_headers = ["ID", "Name", "Phone", "Address", "Repeat Customer", "Total Orders", "Registered Date"]
    customers = db.query(Customer).all()
    cust_rows = []
    for c in customers:
        cust_rows.append([
            c.id, c.name, c.phone or "-", c.address or "-",
            "Yes" if c.is_repeat else "No", len(c.orders), c.created_at
        ])
    style_table(ws_customers, cust_headers, cust_rows, title="Asha Platform — Customer Directory")

    # 2. Sheet: Orders
    ws_orders = wb.create_sheet(title="Orders")
    order_headers = [
        "Order #", "Customer", "Garment Type", "Specifications", "Total (₹)",
        "Advance (₹)", "Dues (₹)", "Material Exp (₹)", "Labour (Hrs)", "Status", "Delivery Date"
    ]
    orders = db.query(Order).order_by(Order.created_at.desc()).all()
    order_rows = []
    for o in orders:
        order_rows.append([
            o.order_number, o.customer.name, o.garment_type, o.specifications or "-",
            paise_to_rupees(o.total_amount_paise), paise_to_rupees(o.advance_payment_paise),
            paise_to_rupees(o.remaining_dues_paise), paise_to_rupees(o.material_expense_paise),
            o.labour_hours or 0.0, o.status.title(), o.delivery_date
        ])
    style_table(ws_orders, order_headers, order_rows, title="Asha Platform — All Orders")

    # 3. Sheet: Payments
    ws_payments = wb.create_sheet(title="Payments")
    pay_headers = ["Payment ID", "Customer", "Order #", "Amount (₹)", "Method", "Notes", "Date"]
    payments = db.query(Payment).order_by(Payment.payment_date.desc()).all()
    pay_rows = []
    for p in payments:
        pay_rows.append([
            p.id, p.customer.name, p.order.order_number if p.order else "-",
            paise_to_rupees(p.amount_paise), p.payment_method, p.notes or "-", p.payment_date
        ])
    style_table(ws_payments, pay_headers, pay_rows, title="Asha Platform — Payments Received")

    # 4. Sheet: Pending Dues
    ws_dues = wb.create_sheet(title="Pending Dues")
    due_headers = ["Order #", "Customer", "Phone", "Total Value (₹)", "Outstanding Dues (₹)", "Delivery Date", "Status"]
    unpaid_orders = db.query(Order).filter(Order.remaining_dues_paise > 0, Order.status != "cancelled").all()
    due_rows = []
    for o in unpaid_orders:
        due_rows.append([
            o.order_number, o.customer.name, o.customer.phone or "-",
            paise_to_rupees(o.total_amount_paise), paise_to_rupees(o.remaining_dues_paise),
            o.delivery_date, o.status.title()
        ])
    style_table(ws_dues, due_headers, due_rows, title="Asha Platform — Outstanding Market Dues")

    # 5. Sheet: Expenses
    ws_expenses = wb.create_sheet(title="Expenses")
    exp_headers = ["Expense ID", "Category", "Description", "Order #", "Amount (₹)", "Date"]
    expenses = db.query(Expense).order_by(Expense.expense_date.desc()).all()
    exp_rows = []
    for e in expenses:
        exp_rows.append([
            e.id, e.category, e.description,
            e.order.order_number if e.order else "General Overhead",
            paise_to_rupees(e.amount_paise), e.expense_date
        ])
    style_table(ws_expenses, exp_headers, exp_rows, title="Asha Platform — Recorded Expenses")

    # 6. Sheet: Labour Hours
    ws_labour = wb.create_sheet(title="Labour Hours")
    lab_headers = ["Record ID", "Order #", "Customer", "Garment", "Hours Logged", "Activity", "Date"]
    labour_recs = db.query(LabourRecord).order_by(LabourRecord.logged_date.desc()).all()
    lab_rows = []
    for lr in labour_recs:
        lab_rows.append([
            lr.id, lr.order.order_number, lr.order.customer.name, lr.order.garment_type,
            lr.hours_spent, lr.activity_description or "-", lr.logged_date
        ])
    style_table(ws_labour, lab_headers, lab_rows, title="Asha Platform — Labour Hours Log")

    # 7. Sheet: Monthly Earnings
    ws_monthly = wb.create_sheet(title="Monthly Earnings")
    month_headers = ["Month", "Completed Revenue (₹)", "Material Costs (₹)", "Earnings After Costs (₹)", "Labour Hours", "₹ / Working Hour"]
    # Group by month
    month_groups = {}
    for o in orders:
        if o.status in ["completed", "delivered"]:
            m_key = o.created_at.strftime("%Y-%m")
            if m_key not in month_groups:
                month_groups[m_key] = {"rev": 0, "mat": 0, "hours": 0.0}
            month_groups[m_key]["rev"] += o.total_amount_paise
            month_groups[m_key]["mat"] += o.material_expense_paise
            month_groups[m_key]["hours"] += (o.labour_hours or 0.0)

    month_rows = []
    for m, vals in sorted(month_groups.items(), reverse=True):
        rev = paise_to_rupees(vals["rev"])
        mat = paise_to_rupees(vals["mat"])
        earnings = round(rev - mat, 2)
        hrs = round(vals["hours"], 2)
        rate = round(earnings / hrs, 2) if hrs > 0 else 0.0
        month_rows.append([m, rev, mat, earnings, hrs, rate])
    style_table(ws_monthly, month_headers, month_rows, title="Asha Platform — Monthly Performance Summary")

    # 8. Sheet: Category Profitability
    ws_profitability = wb.create_sheet(title="Category Profitability")
    prof_headers = [
        "Garment Category", "Total Orders", "Total Revenue (₹)", "Material Costs (₹)",
        "Earnings After Costs (₹)", "Labour Hours", "Earnings / Hour (₹)", "Underpriced?"
    ]
    prof_data = calculate_category_profitability(db)
    prof_rows = []
    for p in prof_data:
        prof_rows.append([
            p.category, p.total_orders, p.total_revenue_rupees, p.total_material_expense_rupees,
            p.earnings_after_material_costs_rupees, p.total_labour_hours, p.earnings_per_hour_rupees,
            "YES (Increase Rate)" if p.is_underpriced else "Healthy"
        ])
    style_table(ws_profitability, prof_headers, prof_rows, title="Asha Platform — Category Profitability & Yield")

    # 9. Sheet: Business Growth Summary
    ws_growth = wb.create_sheet(title="Business Growth Summary")
    growth_headers = ["Metric", "Value", "Operational Guidance"]
    total_rev_all = sum(paise_to_rupees(o.total_amount_paise) for o in orders if o.status != "cancelled")
    total_cash_all = sum(paise_to_rupees(p.amount_paise) for p in payments)
    total_dues_all = sum(paise_to_rupees(o.remaining_dues_paise) for o in unpaid_orders)
    top_cat = prof_data[0].category if prof_data else "N/A"
    top_rate = prof_data[0].earnings_per_hour_rupees if prof_data else 0.0

    growth_rows = [
        ["Total Lifetime Revenue Booked", f"₹{int(total_rev_all)}", "All agreed order amounts across 6 months"],
        ["Total Actual Cash Received", f"₹{int(total_cash_all)}", "Realized liquidity in cash and UPI"],
        ["Outstanding Payments in Market", f"₹{int(total_dues_all)}", "Recoverable balances from active customers"],
        ["Highest Earning Category", f"{top_cat} (₹{int(top_rate)}/hr)", "Prioritize wedding and festival bookings in this category"],
        ["Recommended Pricing Strategy", "Cost-plus with ₹200/hr minimum", "Ensure blouses and daily kurtis are not underquoted"],
    ]
    style_table(ws_growth, growth_headers, growth_rows, title="Asha Platform — Strategic Intelligence Summary")

    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return output
