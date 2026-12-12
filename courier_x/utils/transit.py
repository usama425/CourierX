"""Zones, transit times and SLA status with no Frappe imports."""

from datetime import date, datetime, time, timedelta


def match_area(postcode: str | None, city: str | None, areas: list[dict]) -> dict | None:
	"""areas: [{"zone", "postcode_prefix", "city", "remote"}]. The longest matching postcode prefix wins;
	otherwise a city match."""
	pc = (postcode or "").replace(" ", "").upper()
	best, best_len = None, -1
	for a in areas:
		prefix = (a.get("postcode_prefix") or "").replace(" ", "").upper()
		if prefix and pc.startswith(prefix) and len(prefix) > best_len:
			best, best_len = a, len(prefix)
	if best:
		return best
	c = (city or "").strip().lower()
	for a in areas:
		if c and (a.get("city") or "").strip().lower() == c:
			return a
	return None


def resolve_zone(postcode: str | None, city: str | None, areas: list[dict]) -> str | None:
	area = match_area(postcode, city, areas)
	return area["zone"] if area else None


def add_business_days(day: date, days: int, holidays: set | None = None, weekend: tuple = (6,)) -> date:
	"""Move forward by working days (Sunday off by default)."""
	holidays = holidays or set()
	current = day
	left = days
	while left > 0:
		current += timedelta(days=1)
		if current.weekday() in weekend or current in holidays:
			continue
		left -= 1
	return current


def promised_date(
	booked: datetime, transit_days: int, cutoff: time | None = None, holidays: set | None = None
) -> date:
	"""Booked after the cut-off counts from the next working day."""
	start = booked.date()
	if cutoff and booked.time() > cutoff:
		start = add_business_days(start, 1, holidays)
	return add_business_days(start, transit_days, holidays)


def sla_status(promised: date | None, today: date, delivered_on: date | None = None) -> str:
	if not promised:
		return ""
	if delivered_on:
		return "On Time" if delivered_on <= promised else "Late"
	if today > promised:
		return "Late"
	if today == promised:
		return "At Risk"
	return "On Time"
