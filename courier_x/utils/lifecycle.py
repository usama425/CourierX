"""Shipment status rules with no Frappe imports."""

FLOW = {
	"Booked": {"Picked Up", "At Hub", "Cancelled"},
	"Picked Up": {"At Hub", "Cancelled"},
	"At Hub": {"In Transit", "Out for Delivery", "At Hub", "Return to Origin", "Returned", "Lost"},
	"In Transit": {"At Hub", "Lost"},
	"Out for Delivery": {"Delivered", "Failed Attempt"},
	"Failed Attempt": {"Out for Delivery", "At Hub", "Return to Origin"},
	"Return to Origin": {"In Transit", "At Hub", "Returned", "Out for Delivery"},
	"Delivered": set(),
	"Returned": set(),
	"Cancelled": set(),
	"Lost": {"At Hub"},
}
FINAL = {"Delivered", "Returned", "Cancelled"}


def can_move(current: str, new: str) -> bool:
	return new in FLOW.get(current, set())


def after_failure(attempts: int, max_attempts: int, reason_forces_return: bool = False) -> str:
	"""Where a parcel goes after a failed delivery: back to the hub for another try, or home to the sender."""
	if reason_forces_return or attempts >= max_attempts:
		return "Return to Origin"
	return "At Hub"


def first_attempt_rate(delivered_first_time: int, delivered: int) -> float | None:
	return round(100.0 * delivered_first_time / delivered, 1) if delivered else None
