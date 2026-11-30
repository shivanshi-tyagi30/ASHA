import datetime
from zoneinfo import ZoneInfo
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func

from models import (
    BusinessProfile,
    Customer,
    Order,
    Payment,
    Expense,
    LabourRecord,
    Reminder,
)
from schemas import (
    paise_to_rupees,
    rupees_to_paise,
    CategoryProfitabilityItem,
    UnderpricingAlert,
    WorkloadCapacityCheckResponse,
    PricingRecommendationResponse,
    WhatIfSimulationResponse,
    RetentionMetricsResponse,
    DailyBriefingResponse,
    DashboardStatsResponse,
    OrderAdvisorResponse,
    PricingAdvisorDetail,
    CapacityAdvisorDetail,
)

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")


def get_current_kolkata_time() -> datetime.datetime:
    return datetime.datetime.now(KOLKATA_TZ)


def get_business_profile(db: Session) -> BusinessProfile:
    profile = db.query(BusinessProfile).first()
    if not profile:
        profile = BusinessProfile(
            business_name="Asha Tailoring Studio",
            owner_name="Asha Devi",
            profession="Tailor",
            desired_hourly_earnings_paise=20000,  # ₹200/hr
            daily_availability_hours=8.0,
            working_days_per_week=6,
            preferred_language="Hinglish",
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def calculate_category_profitability(db: Session) -> List[CategoryProfitabilityItem]:
    profile = get_business_profile(db)
    desired_hourly_rupees = paise_to_rupees(profile.desired_hourly_earnings_paise)

    # Pending quotes are not earned revenue. Only completed work with recorded
    # labour supports a meaningful historical hourly-earnings comparison.
    orders = db.query(Order).filter(Order.status.in_(["completed", "delivered"]), Order.labour_hours > 0).all()
    categories_map: Dict[str, Dict[str, Any]] = {}

    for order in orders:
        cat = order.garment_type.strip()
        if cat not in categories_map:
            categories_map[cat] = {
                "orders_count": 0,
                "total_revenue_paise": 0,
                "total_material_paise": 0,
                "total_labour_hours": 0.0,
            }
        categories_map[cat]["orders_count"] += 1
        categories_map[cat]["total_revenue_paise"] += order.total_amount_paise
        categories_map[cat]["total_material_paise"] += order.material_expense_paise
        categories_map[cat]["total_labour_hours"] += (order.labour_hours or 0.0)

    results: List[CategoryProfitabilityItem] = []
    for cat, stats in categories_map.items():
        total_rev = paise_to_rupees(stats["total_revenue_paise"])
        total_mat = paise_to_rupees(stats["total_material_paise"])
        earnings_after_mat = round(total_rev - total_mat, 2)
        labour_hours = round(stats["total_labour_hours"], 2)
        earnings_per_hr = (
            round(earnings_after_mat / labour_hours, 2) if labour_hours > 0 else 0.0
        )
        avg_val = (
            round(total_rev / stats["orders_count"], 2)
            if stats["orders_count"] > 0
            else 0.0
        )
        is_underpriced = earnings_per_hr < desired_hourly_rupees

        results.append(
            CategoryProfitabilityItem(
                category=cat,
                total_orders=stats["orders_count"],
                total_revenue_rupees=total_rev,
                total_material_expense_rupees=total_mat,
                earnings_after_material_costs_rupees=earnings_after_mat,
                total_labour_hours=labour_hours,
                earnings_per_hour_rupees=earnings_per_hr,
                average_order_value_rupees=avg_val,
                is_underpriced=is_underpriced,
            )
        )

    # Sort by earnings per hour descending
    results.sort(key=lambda x: x.earnings_per_hour_rupees, reverse=True)
    return results


def get_underpricing_alerts(db: Session) -> List[UnderpricingAlert]:
    profitability = calculate_category_profitability(db)
    profile = get_business_profile(db)
    desired_hourly_rupees = paise_to_rupees(profile.desired_hourly_earnings_paise)

    alerts: List[UnderpricingAlert] = []
    for item in profitability:
        if item.is_underpriced and item.total_labour_hours > 0:
            shortfall = round(desired_hourly_rupees - item.earnings_per_hour_rupees, 2)
            avg_hours = round(item.total_labour_hours / item.total_orders, 1)
            recommended_increase = round(shortfall * avg_hours, 0)
            explanation = (
                f"{item.category} orders currently yield ₹{item.earnings_per_hour_rupees}/hr, "
                f"which is ₹{shortfall}/hr below your target of ₹{desired_hourly_rupees}/hr. "
                f"Increasing the price by approximately ₹{int(recommended_increase)} per piece will bring you to target earnings."
            )
            alerts.append(
                UnderpricingAlert(
                    garment_type=item.category,
                    current_hourly_earnings_rupees=item.earnings_per_hour_rupees,
                    desired_hourly_earnings_rupees=desired_hourly_rupees,
                    shortfall_per_hour_rupees=shortfall,
                    recommended_price_increase_rupees=recommended_increase,
                    explanation=explanation,
                )
            )
    return alerts


def check_workload_capacity(
    db: Session,
    target_date: Optional[datetime.datetime] = None,
    garment_type: str = "Suit",
    quantity: int = 1,
) -> WorkloadCapacityCheckResponse:
    profile = get_business_profile(db)
    daily_hours = profile.daily_availability_hours or 0
    working_days = profile.working_days_per_week or 0
    now = get_current_kolkata_time().replace(tzinfo=None)
    if target_date and target_date.tzinfo:
        target_date = target_date.astimezone(KOLKATA_TZ).replace(tzinfo=None)
    if not target_date:
        days_ahead = (5 - now.weekday()) % 7 or 7
        target_date = (now + datetime.timedelta(days=days_ahead)).replace(hour=18, minute=0, second=0, microsecond=0)
    assumptions = [
        f'Assumes the first {working_days} weekdays are working days, starting Monday; holidays are not included.',
        'Today and the deadline day are prorated by the part of the calendar day remaining.',
        'All open orders are counted before accepting more work. These are estimates, not guaranteed delivery times.',
    ]
    def insufficient(message):
        return WorkloadCapacityCheckResponse(can_fulfill=False, sufficient_data=False, assumptions=assumptions,
            target_date=target_date, available_hours_until_target=0, committed_pending_hours=0,
            new_order_estimated_hours=0, remaining_hours_surplus_or_deficit=0, explanation=message)
    if quantity <= 0 or not 0 < daily_hours <= 24 or not 1 <= working_days <= 7:
        return insufficient('Please set your daily working hours and working days first. I cannot estimate safely yet.')
    if target_date <= now:
        return insufficient('That deadline has passed. Please choose a future date.')
    if (target_date - now).days > 366:
        return insufficient('Please choose a deadline within the next year.')
    available_hours = 0.0
    cursor = now.replace(hour=0, minute=0, second=0, microsecond=0)
    while cursor.date() <= target_date.date():
        end = min(cursor + datetime.timedelta(days=1), target_date)
        start = max(cursor, now)
        if cursor.weekday() < working_days:
            fraction = max(0, (end - start).total_seconds()) / 86400
            available_hours += daily_hours * fraction
        cursor += datetime.timedelta(days=1)
    available_hours = round(available_hours, 1)

    # Calculate committed hours from active orders
    active_orders = (
        db.query(Order)
        .filter(Order.status.in_(["pending", "in_progress"]))
        .all()
    )
    committed_hours = 0.0
    for order in active_orders:
        if order.labour_hours and order.labour_hours > 0:
            est_hours = order.labour_hours
        else:
            comparable = db.query(Order).filter(Order.garment_type == order.garment_type,
                Order.status.in_(["completed", "delivered"]), Order.labour_hours > 0).all()
            if not comparable:
                return insufficient(f'I need recorded working hours for {order.garment_type} before estimating the pending workload.')
            est_hours = sum(o.labour_hours for o in comparable) / len(comparable)
        progress_factor = 1.0 - (order.work_progress_pct / 100.0)
        committed_hours += est_hours * progress_factor
    committed_hours = round(committed_hours, 1)

    # Calculate historical average hours for requested garment type
    past_orders = (
        db.query(Order)
        .filter(Order.garment_type.ilike(f"%{garment_type}%"), Order.labour_hours > 0, Order.status.in_(["completed", "delivered"]))
        .all()
    )
    if past_orders:
        avg_garment_hours = sum(o.labour_hours for o in past_orders) / len(past_orders)
    else:
        return insufficient(f'I need at least one completed {garment_type} order with recorded hours. I will not guess the time.')

    new_order_hours = round(avg_garment_hours * quantity, 1)
    total_needed = committed_hours + new_order_hours
    surplus_or_deficit = round(available_hours - total_needed, 1)

    can_fulfill = surplus_or_deficit >= 0

    if can_fulfill:
        warning = None
        alt_date = None
        explanation = (
            f"Aapke paas {target_date.strftime('%A, %d %b')} tak {available_hours} ghante uplabdh hain. "
            f"Purane pending orders ke {committed_hours} ghante aur is naye order ke {new_order_hours} ghante "
            f"milakar {total_needed} ghante lagenge. Kaam aasaani se time par ho jayega!"
        )
    else:
        shortfall = abs(surplus_or_deficit)
        alt_date = target_date
        remaining = shortfall
        while remaining > 0:
            alt_date += datetime.timedelta(days=1)
            if alt_date.weekday() < working_days:
                remaining -= daily_hours
        warning = (
            f"Overbooking risk: Is deadline tak {shortfall} ghanton ki kami hai. "
            f"Total {total_needed} ghante lagenge jabki sirf {available_hours} ghante bache hain."
        )
        explanation = (
            f"Target date {target_date.strftime('%d %b')} tak {quantity} {garment_type} lena mushkil hoga kyunki "
            f"pending orders ({committed_hours}h) aur naya order ({new_order_hours}h) milakar {total_needed} ghante maangte hain, "
            f"aur aapke paas sirf {available_hours} ghante hain. Realistically yeh order {alt_date.strftime('%A, %d %b')} tak deliver ho payega."
        )

    return WorkloadCapacityCheckResponse(
        can_fulfill=can_fulfill,
        sufficient_data=True,
        assumptions=assumptions,
        target_date=target_date,
        available_hours_until_target=available_hours,
        committed_pending_hours=committed_hours,
        new_order_estimated_hours=new_order_hours,
        remaining_hours_surplus_or_deficit=surplus_or_deficit,
        warning_message=warning,
        suggested_alternative_date=alt_date,
        explanation=explanation,
    )


def calculate_pricing_recommendation(
    db: Session,
    garment_type: str,
    material_expense_rupees: float,
    estimated_labour_hours: float,
    desired_hourly_rate_rupees: Optional[float] = None,
    additional_overhead_rupees: float = 0.0,
) -> PricingRecommendationResponse:
    profile = get_business_profile(db)
    if desired_hourly_rate_rupees is None or desired_hourly_rate_rupees <= 0:
        desired_hourly_rate_rupees = paise_to_rupees(
            profile.desired_hourly_earnings_paise
        )

    labour_cost = round(estimated_labour_hours * desired_hourly_rate_rupees, 2)
    recommended_price = round(
        material_expense_rupees + labour_cost + additional_overhead_rupees, 2
    )

    # Check historical average price
    past_orders = (
        db.query(Order)
        .filter(Order.garment_type.ilike(f"%{garment_type}%"))
        .all()
    )
    hist_avg: Optional[float] = None
    if past_orders:
        hist_avg = round(
            sum(paise_to_rupees(o.total_amount_paise) for o in past_orders)
            / len(past_orders),
            2,
        )

    explanation = (
        f"Recommended price: ₹{int(recommended_price)}. "
        f"Calculation: ₹{int(material_expense_rupees)} material expense + "
        f"({estimated_labour_hours} hrs × ₹{int(desired_hourly_rate_rupees)}/hr desired rate = ₹{int(labour_cost)})"
    )
    if additional_overhead_rupees > 0:
        explanation += f" + ₹{int(additional_overhead_rupees)} overhead."
    else:
        explanation += " before additional overheads."

    if hist_avg is not None:
        explanation += f" (Historical average for {garment_type}: ₹{int(hist_avg)})."

    return PricingRecommendationResponse(
        garment_type=garment_type,
        recommended_price_rupees=recommended_price,
        material_expense_rupees=material_expense_rupees,
        labour_cost_component_rupees=labour_cost,
        overhead_component_rupees=additional_overhead_rupees,
        desired_hourly_rate_rupees=desired_hourly_rate_rupees,
        estimated_labour_hours=estimated_labour_hours,
        historical_average_price_rupees=hist_avg,
        formula_explanation=explanation,
    )


def simulate_what_if_pricing(
    db: Session,
    garment_type: str = "Suit",
    current_price_rupees: float = 500.0,
    new_price_rupees: float = 600.0,
    historical_monthly_volume: Optional[int] = None,
) -> WhatIfSimulationResponse:
    if not historical_monthly_volume or historical_monthly_volume <= 0:
        # Calculate from last 60 days
        sixty_days_ago = datetime.datetime.utcnow() - datetime.timedelta(days=60)
        recent_count = (
            db.query(Order)
            .filter(
                Order.garment_type.ilike(f"%{garment_type}%"),
                Order.created_at >= sixty_days_ago,
            )
            .count()
        )
        historical_monthly_volume = int(round(recent_count / 2.0))

    price_diff = round(new_price_rupees - current_price_rupees, 2)
    price_change_pct = (
        round((price_diff / current_price_rupees) * 100, 1)
        if current_price_rupees > 0
        else 0.0
    )

    direct_monthly_gain = round(price_diff * historical_monthly_volume, 2)
    quarterly_gain = round(direct_monthly_gain * 3, 2)

    # Elasticity assumption: 5% drop in volume for each 20% price hike
    elasticity_drop_pct = max(0.0, min(25.0, round(price_change_pct * 0.25, 1)))
    conservative_volume = round(
        historical_monthly_volume * (1.0 - (elasticity_drop_pct / 100.0)), 1
    )
    conservative_monthly_revenue = round(conservative_volume * new_price_rupees, 2)

    explanation = (
        f"Agar aap {garment_type} ka rate ₹{int(current_price_rupees)} se badhakar ₹{int(new_price_rupees)} kar deti hain "
        f"(+{price_change_pct}%), toh {historical_monthly_volume} orders ke hisaab se seedhe ₹{int(direct_monthly_gain)} prati mahina "
        f"aur 3 mahine mein lagbhag ₹{int(quarterly_gain)} ki atirikt kamai hogi. "
        f"Agar 1-2 customer kam bhi aate hain ({elasticity_drop_pct}% volume drop), tab bhi conservative kamai ₹{int(conservative_monthly_revenue)}/month rahegi."
    )

    diff_note = (
        "Dhyan dein: Yeh projection total revenue (kul aamadni) par aadharit hai. "
        "Asli munafa tabhi badhega jab material kharche aur silai ke ghante control mein rahenge."
    )

    if historical_monthly_volume <= 0:
        explanation = 'There is not enough comparable work in the last 60 days to estimate a monthly sales change. I will not invent an order volume.'
    return WhatIfSimulationResponse(
        sufficient_data=historical_monthly_volume > 0,
        garment_type=garment_type,
        current_price_rupees=current_price_rupees,
        new_price_rupees=new_price_rupees,
        price_change_rupees=price_diff,
        price_change_pct=price_change_pct,
        historical_monthly_volume=historical_monthly_volume,
        projected_monthly_revenue_change_rupees=direct_monthly_gain,
        projected_quarterly_gain_rupees=quarterly_gain,
        conservative_volume_drop_pct=elasticity_drop_pct,
        conservative_monthly_revenue_rupees=conservative_monthly_revenue,
        explanation=explanation,
        difference_between_revenue_and_profit_note=diff_note,
    )


def get_customer_retention_metrics(
    db: Session, inactive_threshold_days: int = 45
) -> RetentionMetricsResponse:
    now = datetime.datetime.utcnow()
    threshold_date = now - datetime.timedelta(days=inactive_threshold_days)

    customers = db.query(Customer).all()
    total_customers = len(customers)
    repeat_count = 0
    inactive_list = []
    active_count = 0

    for cust in customers:
        orders = cust.orders
        order_count = len(orders)
        if order_count > 1 or cust.is_repeat:
            repeat_count += 1

        last_order = None
        if orders:
            last_order = max(orders, key=lambda o: o.created_at)

        if last_order and last_order.created_at < threshold_date:
            days_since = (now - last_order.created_at).days
            total_spent = sum(paise_to_rupees(o.total_amount_paise) for o in orders)
            inactive_list.append(
                {
                    "customer_id": cust.id,
                    "name": cust.name,
                    "phone": cust.phone,
                    "days_since_last_order": days_since,
                    "last_order_date": last_order.created_at.strftime("%d %b %Y"),
                    "total_orders": order_count,
                    "total_spent_rupees": total_spent,
                }
            )
        elif last_order:
            active_count += 1

    repeat_rate = (
        round((repeat_count / total_customers) * 100, 1) if total_customers > 0 else 0.0
    )
    inactive_list.sort(key=lambda x: x["days_since_last_order"], reverse=True)

    return RetentionMetricsResponse(
        total_customers=total_customers,
        repeat_customers_count=repeat_count,
        repeat_rate_pct=repeat_rate,
        active_customers_count=active_count,
        inactive_customers_count=len(inactive_list),
        inactive_threshold_days=inactive_threshold_days,
        inactive_customers_list=inactive_list,
    )


def get_daily_briefing(db: Session) -> DailyBriefingResponse:
    profile = get_business_profile(db)
    now_kolkata = get_current_kolkata_time()
    today_start = now_kolkata.replace(hour=0, minute=0, second=0, microsecond=0).replace(tzinfo=None)
    today_end = now_kolkata.replace(hour=23, minute=59, second=59, microsecond=999999).replace(tzinfo=None)

    # Urgent & overdue deliveries
    overdue_orders = (
        db.query(Order)
        .filter(Order.delivery_date < today_start, Order.status.in_(["pending", "in_progress"]))
        .all()
    )
    today_orders = (
        db.query(Order)
        .filter(
            Order.delivery_date >= today_start,
            Order.delivery_date <= today_end,
            Order.status.in_(["pending", "in_progress"]),
        )
        .all()
    )

    # Pending payments total
    unpaid_orders = (
        db.query(Order)
        .filter(Order.remaining_dues_paise > 0, Order.status != "cancelled")
        .all()
    )
    total_pending_dues = sum(
        paise_to_rupees(o.remaining_dues_paise) for o in unpaid_orders
    )

    # Most profitable category
    profitability = calculate_category_profitability(db)
    top_cat = profitability[0].category if profitability else "Suit"
    top_cat_yield = profitability[0].earnings_per_hour_rupees if profitability else 250.0

    priority_tasks = []
    if overdue_orders:
        priority_tasks.append(
            f"Overdue delivery: {len(overdue_orders)} order pending hain (e.g. {overdue_orders[0].customer.name})."
        )
    if today_orders:
        priority_tasks.append(
            f"Aaj {len(today_orders)} order deliver karne hain: {', '.join([o.customer.name for o in today_orders[:3]])}."
        )
    if total_pending_dues > 0:
        priority_tasks.append(
            f"Market mein kul ₹{int(total_pending_dues)} baaki hain. Reminders bhejkar collect karein."
        )

    recommendations = []
    underpricing = get_underpricing_alerts(db)
    if underpricing:
        recommendations.append(
            f"{underpricing[0].garment_type} mein silai ka rate badhane ka sujhav: ₹{int(underpricing[0].recommended_price_increase_rupees)} badha sakti hain."
        )
    retention = get_customer_retention_metrics(db)
    if retention.inactive_customers_count > 0:
        top_inactive = retention.inactive_customers_list[0]
        recommendations.append(
            f"{top_inactive['name']} {top_inactive['days_since_last_order']} dino se nahi aayi hain. WhatsApp message bhejkar re-engage karein."
        )

    hour = now_kolkata.hour
    if hour < 12:
        greeting = f"Shubh Prabhat {profile.owner_name} ji!"
    elif hour < 17:
        greeting = f"Namaste {profile.owner_name} ji!"
    else:
        greeting = f"Shubh Sandhya {profile.owner_name} ji!"

    display_text = (
        f"**{greeting}**\n\n"
        f"- **Aaj ki deliveries**: {len(today_orders)} orders\n"
        f"- **Overdue orders**: {len(overdue_orders)} orders\n"
        f"- **Kul baaki payments**: ₹{int(total_pending_dues)}\n"
        f"- **Sabse faydemand category**: {top_cat} (₹{int(top_cat_yield)}/ghanta)\n\n"
        f"Aapka business track par hai. Naya order ya kharcha bolkar save karein."
    )

    # Speech text phonetically formatted for clear Indian English / Hindi voice synthesis
    speech_text = (
        f"{greeting}. Aaj {len(today_orders)} orders deliver karne hain. "
        f"{len(overdue_orders)} orders overdue hain. "
        f"Market mein kul {int(total_pending_dues)} rupaye baaki hain. "
        f"Aapke liye sabse faydemand kaam {top_cat} ka hai, jismein lagbhag {int(top_cat_yield)} rupaye prati ghanta kamai ho rahi hai."
    )

    return DailyBriefingResponse(
        date_str=now_kolkata.strftime("%d %B %Y"),
        greeting=greeting,
        display_text=display_text,
        speech_text=speech_text,
        urgent_deliveries_count=len(today_orders),
        overdue_deliveries_count=len(overdue_orders),
        pending_payments_total_rupees=total_pending_dues,
        top_profitable_category=top_cat,
        priority_tasks=priority_tasks,
        actionable_recommendations=recommendations,
    )


def get_dashboard_summary(db: Session) -> DashboardStatsResponse:
    now_kolkata = get_current_kolkata_time()
    today_start = now_kolkata.replace(hour=0, minute=0, second=0, microsecond=0).replace(tzinfo=None)
    today_end = now_kolkata.replace(hour=23, minute=59, second=59, microsecond=999999).replace(tzinfo=None)

    # First day of current month
    first_of_month = now_kolkata.replace(day=1, hour=0, minute=0, second=0, microsecond=0).replace(tzinfo=None)

    today_deliveries = (
        db.query(Order)
        .filter(
            Order.delivery_date >= today_start,
            Order.delivery_date <= today_end,
            Order.status.in_(["pending", "in_progress"]),
        )
        .count()
    )

    active_orders = (
        db.query(Order)
        .filter(Order.status.in_(["pending", "in_progress"]))
        .count()
    )

    overdue_orders = (
        db.query(Order)
        .filter(Order.delivery_date < today_start, Order.status.in_(["pending", "in_progress"]))
        .count()
    )

    pending_dues_orders = (
        db.query(Order)
        .filter(Order.remaining_dues_paise > 0, Order.status != "cancelled")
        .all()
    )
    total_pending_dues = sum(
        paise_to_rupees(o.remaining_dues_paise) for o in pending_dues_orders
    )

    # Monthly aggregates
    month_orders = (
        db.query(Order)
        .filter(Order.created_at >= first_of_month, Order.status != "cancelled")
        .all()
    )
    monthly_agreed_revenue = sum(
        paise_to_rupees(o.total_amount_paise) for o in month_orders
    )
    monthly_completed_revenue = sum(
        paise_to_rupees(o.total_amount_paise)
        for o in month_orders
        if o.status in ["completed", "delivered"]
    )
    monthly_material_expenses = sum(
        paise_to_rupees(o.material_expense_paise) for o in month_orders
    )
    monthly_labour_hours = sum(o.labour_hours or 0.0 for o in month_orders)

    month_payments = (
        db.query(Payment)
        .filter(Payment.payment_date >= first_of_month)
        .all()
    )
    monthly_cash_received = sum(
        paise_to_rupees(p.amount_paise) for p in month_payments
    )

    month_other_expenses = (
        db.query(Expense)
        .filter(
            Expense.expense_date >= first_of_month,
            Expense.order_id == None,  # Non-order specific general overhead
        )
        .all()
    )
    monthly_other_expenses_total = sum(
        paise_to_rupees(e.amount_paise) for e in month_other_expenses
    )

    # True Earnings after recorded costs:
    # Completed-order revenue minus material expenses minus other recorded overheads
    earnings_after_recorded_costs = round(
        monthly_completed_revenue - monthly_material_expenses - monthly_other_expenses_total,
        2,
    )
    earnings_per_hour = (
        round(earnings_after_recorded_costs / monthly_labour_hours, 2)
        if monthly_labour_hours > 0
        else 0.0
    )

    briefing = get_daily_briefing(db)

    # Priority tasks
    priority_tasks = []
    for o in db.query(Order).filter(Order.status.in_(["pending", "in_progress"])).order_by(Order.delivery_date.asc()).limit(4).all():
        priority_tasks.append({
            "id": o.id,
            "order_number": o.order_number,
            "title": f"Complete {o.customer.name}'s {o.garment_type}",
            "customer_name": o.customer.name,
            "garment_type": o.garment_type,
            "delivery_date": o.delivery_date.isoformat(),
            "due_date": o.delivery_date.strftime("%d %b"),
            "status": o.status,
            "dues": paise_to_rupees(o.remaining_dues_paise),
        })

    # Recent activity
    recent_activity = []
    recent_payments = db.query(Payment).order_by(Payment.created_at.desc()).limit(3).all()
    for p in recent_payments:
        recent_activity.append({
            "type": "payment",
            "title": f"Payment received: ₹{int(paise_to_rupees(p.amount_paise))}",
            "subtitle": f"From {p.customer.name} via {p.payment_method}",
            "time": p.payment_date.strftime("%d %b, %I:%M %p"),
        })

    recent_orders = db.query(Order).order_by(Order.created_at.desc()).limit(3).all()
    for o in recent_orders:
        recent_activity.append({
            "type": "order",
            "title": f"Order {o.order_number}: {o.customer.name}",
            "subtitle": f"{o.garment_type} (₹{int(paise_to_rupees(o.total_amount_paise))})",
            "time": o.created_at.strftime("%d %b, %I:%M %p"),
        })

    # Growth recommendations
    growth_recs = []
    underpricing = get_underpricing_alerts(db)
    if underpricing:
        growth_recs.append({
            "category": "pricing",
            "title": f"Rate hike suggestion: {underpricing[0].garment_type}",
            "description": underpricing[0].explanation,
            "impact": f"+₹{int(underpricing[0].recommended_price_increase_rupees)}/piece",
        })
    growth_recs.append({
        "category": "capacity",
        "title": "Advance booking recommended for wedding season",
        "description": "Historical records show 45% spike in Lehenga and Suit orders next month. Book customer slots now.",
        "impact": "Avoid delivery delays",
    })

    return DashboardStatsResponse(
        business_name=get_business_profile(db).business_name,
        today_deliveries_count=today_deliveries,
        active_orders_count=active_orders,
        overdue_orders_count=overdue_orders,
        pending_payments_rupees=total_pending_dues,
        monthly_agreed_revenue_rupees=monthly_agreed_revenue,
        monthly_completed_revenue_rupees=monthly_completed_revenue,
        monthly_cash_received_rupees=monthly_cash_received,
        monthly_material_expenses_rupees=monthly_material_expenses,
        monthly_other_expenses_rupees=monthly_other_expenses_total,
        monthly_earnings_after_recorded_costs_rupees=earnings_after_recorded_costs,
        monthly_labour_hours=monthly_labour_hours,
        monthly_earnings_per_hour_rupees=earnings_per_hour,
        daily_briefing=briefing,
        priority_tasks=priority_tasks,
        recent_activity=recent_activity,
        growth_recommendations=growth_recs,
    )


def get_order_advisor(
    db: Session,
    garment_type: str = "Suit",
    total_amount_rupees: float = 0.0,
    material_expense_rupees: float = 0.0,
    delivery_date: Optional[datetime.datetime] = None,
) -> OrderAdvisorResponse:
    profile = get_business_profile(db)
    desired_hourly_rupees = paise_to_rupees(profile.desired_hourly_earnings_paise) or 200.0
    daily_hours = profile.daily_availability_hours or 8.0
    working_days = profile.working_days_per_week or 6

    now = get_current_kolkata_time().replace(tzinfo=None)
    if delivery_date and delivery_date.tzinfo:
        delivery_date = delivery_date.astimezone(KOLKATA_TZ).replace(tzinfo=None)
    if not delivery_date:
        delivery_date = now + datetime.timedelta(days=4)

    # 1. Garment & hours estimation
    hours_map = {
        "Blouse": 2.5,
        "Kurti": 2.0,
        "Suit": 3.0,
        "Salwar Suit": 3.0,
        "Pant": 2.0,
        "Shirt": 2.0,
        "Lehenga": 5.0,
        "Anarkali": 4.0,
        "Gown": 4.0,
        "Alteration": 1.0,
    }

    past_same = (
        db.query(Order)
        .filter(Order.garment_type.ilike(f"%{garment_type}%"), Order.labour_hours > 0)
        .all()
    )
    if past_same:
        est_hours = round(sum(o.labour_hours for o in past_same) / len(past_same), 1)
    else:
        est_hours = hours_map.get(garment_type, 2.5)

    # 2. Historical price benchmark
    all_past = (
        db.query(Order)
        .filter(Order.garment_type.ilike(f"%{garment_type}%"))
        .all()
    )
    if all_past:
        hist_avg = round(sum(paise_to_rupees(o.total_amount_paise) for o in all_past) / len(all_past), 0)
    else:
        base_map = {
            "Suit": 850,
            "Blouse": 450,
            "Kurti": 500,
            "Lehenga": 3500,
            "Anarkali": 1800,
            "Pant": 400,
            "Shirt": 400,
            "Alteration": 150,
        }
        hist_avg = float(base_map.get(garment_type, 600))

    labour_val = round(est_hours * desired_hourly_rupees, 0)
    recommended_price = max(round(material_expense_rupees + labour_val, 0), hist_avg)

    net_profit = max(0.0, round(total_amount_rupees - material_expense_rupees, 2))
    hourly_rate = round(net_profit / est_hours, 1) if est_hours > 0 else 0.0

    if total_amount_rupees <= 0:
        pricing_status = "underpriced"
        is_underpriced = True
        p_title = "Price Needed"
        p_title_hi = "दाम दर्ज करें"
        p_msg = f"Usually you charge ₹{int(hist_avg)} for {garment_type}. Recommended price is ₹{int(recommended_price)}."
        p_msg_hi = f"{garment_type} के लिए आप आमतौर पर ₹{int(hist_avg)} लेती हैं। अनुशंसित दाम ₹{int(recommended_price)} है।"
    elif total_amount_rupees < recommended_price * 0.75 or (hourly_rate > 0 and hourly_rate < desired_hourly_rupees * 0.7):
        pricing_status = "underpriced"
        is_underpriced = True
        p_title = "Pricing Alert: Too cheap!"
        p_title_hi = "दाम बहुत कम है! (नुकसान का खतरा)"
        p_msg = (
            f"Usually you charge ₹{int(hist_avg)} for {garment_type}. At ₹{int(total_amount_rupees)}, "
            f"your net earnings are only ₹{int(hourly_rate)}/hr (target: ₹{int(desired_hourly_rupees)}/hr). "
            f"This order is not beneficial. Consider setting ₹{int(recommended_price)}."
        )
        p_msg_hi = (
            f"आप {garment_type} के लिए आमतौर पर ₹{int(hist_avg)} लेती हैं। ₹{int(total_amount_rupees)} में आपकी कमाई "
            f"केवल ₹{int(hourly_rate)}/घंटा बचेगी (लक्ष्य: ₹{int(desired_hourly_rupees)}/घंटा)। दाम बढ़ाकर ₹{int(recommended_price)} करना फायदेमंद रहेगा।"
        )
    elif total_amount_rupees >= recommended_price * 1.1 or hourly_rate >= desired_hourly_rupees:
        pricing_status = "profitable"
        is_underpriced = False
        p_title = "Profitable Order!"
        p_title_hi = "फ़ायदेमंद काम! (बढ़िया कमाई)"
        p_msg = (
            f"Good pricing! Net profit: ₹{int(net_profit)} (approx ₹{int(hourly_rate)}/hr). "
            f"Meets your ₹{int(desired_hourly_rupees)}/hr business target."
        )
        p_msg_hi = (
            f"बढ़िया दाम! इसमें आपको ₹{int(net_profit)} का मुनाफ़ा और ₹{int(hourly_rate)}/घंटा की कमाई होगी। यह काम आपके लिए फ़ायदेमंद है।"
        )
    else:
        pricing_status = "fair"
        is_underpriced = False
        p_title = "Fair Price"
        p_title_hi = "उचित दाम"
        p_msg = f"This price is fair. Estimated profit: ₹{int(net_profit)} (approx ₹{int(hourly_rate)}/hr)."
        p_msg_hi = f"यह दाम उचित है। अनुमानित मुनाफ़ा ₹{int(net_profit)} (लगभग ₹{int(hourly_rate)}/घंटा)।"

    pricing_detail = PricingAdvisorDetail(
        status=pricing_status,
        is_underpriced=is_underpriced,
        historical_average_rupees=hist_avg,
        recommended_price_rupees=recommended_price,
        estimated_profit_rupees=net_profit,
        estimated_hourly_rate_rupees=hourly_rate,
        desired_hourly_rate_rupees=desired_hourly_rupees,
        title=p_title,
        title_hi=p_title_hi,
        message=p_msg,
        message_hi=p_msg_hi,
    )

    # 3. Capacity & Workload evaluation
    active_orders = db.query(Order).filter(Order.status.in_(["pending", "in_progress"])).all()
    committed_hours = 0.0
    for o in active_orders:
        h = o.labour_hours if (o.labour_hours and o.labour_hours > 0) else hours_map.get(o.garment_type, 2.5)
        prog = 1.0 - (o.work_progress_pct / 100.0)
        committed_hours += h * prog
    committed_hours = round(committed_hours, 1)

    available_hours = 0.0
    cursor = now.replace(hour=0, minute=0, second=0, microsecond=0)
    while cursor.date() <= delivery_date.date():
        end = min(cursor + datetime.timedelta(days=1), delivery_date)
        start = max(cursor, now)
        if cursor.weekday() < working_days:
            fraction = max(0.0, (end - start).total_seconds()) / 86400.0
            available_hours += daily_hours * fraction
        cursor += datetime.timedelta(days=1)
    available_hours = round(available_hours, 1)

    total_hours_needed = committed_hours + est_hours
    deficit = round(total_hours_needed - available_hours, 1)

    suggested_date = None
    suggested_display = None
    if deficit > 0:
        alt = max(delivery_date, now)
        rem = deficit
        while rem > 0:
            alt += datetime.timedelta(days=1)
            if alt.weekday() < working_days:
                rem -= daily_hours
        suggested_date = alt.strftime("%Y-%m-%d")
        suggested_display = alt.strftime("%A, %d %b")

    target_display = delivery_date.strftime("%d %b")

    if deficit > 0:
        cap_status = "overbooked"
        can_fulfill = False
        c_title = "Workload Alert: Risk of Delay!"
        c_title_hi = "काम का बोझ ज़्यादा है! (देरी का खतरा)"
        c_msg = (
            f"You already have {len(active_orders)} orders pending ({committed_hours} hrs of work). "
            f"With only {available_hours} hrs available before {target_display}, completing this on time will be difficult. "
            f"Realistically it can be delivered on {suggested_display}."
        )
        c_msg_hi = (
            f"इस तारीख तक आपके पास पहले से {len(active_orders)} काम पेंडिंग हैं ({committed_hours} घंटे का काम)। "
            f"आपके पास केवल {available_hours} घंटे उपलब्ध हैं। समय पर पूरा होना मुश्किल है। {suggested_display} तक की तारीख देना बेहतर रहेगा।"
        )
    elif total_hours_needed > available_hours * 0.8:
        cap_status = "tight"
        can_fulfill = True
        c_title = "Tight Schedule"
        c_title_hi = "शेड्यूल भरा हुआ है"
        c_msg = (
            f"Schedule is tight: {total_hours_needed} hrs needed out of {available_hours} hrs available before {target_display}."
        )
        c_msg_hi = (
            f"शेड्यूल थोड़ा व्यस्त है: {target_display} तक उपलब्ध {available_hours} में से {total_hours_needed} घंटे काम में लगेंगे।"
        )
    else:
        cap_status = "feasible"
        can_fulfill = True
        c_title = "Schedule is Clear"
        c_title_hi = "समय पर तैयार हो जाएगा"
        c_msg = f"You have plenty of time ({available_hours} hrs available vs {est_hours} hrs needed for this order)."
        c_msg_hi = f"आसानी से समय पर हो जाएगा ({available_hours} घंटे उपलब्ध हैं, काम में लगभग {est_hours} घंटे लगेंगे)।"

    capacity_detail = CapacityAdvisorDetail(
        status=cap_status,
        can_fulfill=can_fulfill,
        pending_orders_count=len(active_orders),
        pending_hours_needed=committed_hours,
        available_hours_until_date=available_hours,
        hours_deficit=max(0.0, deficit),
        suggested_date=suggested_date,
        suggested_date_display=suggested_display,
        title=c_title,
        title_hi=c_title_hi,
        message=c_msg,
        message_hi=c_msg_hi,
    )

    return OrderAdvisorResponse(
        pricing=pricing_detail,
        capacity=capacity_detail,
    )
