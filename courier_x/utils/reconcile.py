"""Manifest reconciliation, COD settlement and stop order with no Frappe imports."""

from math import asin, cos, radians, sin, sqrt


def reconcile(expected: list[str], scanned: list[str]) -> dict:
	"""What arrived against what was sent: matched, missing (sent, not scanned) and extra (scanned, not sent)."""
	exp, got = set(expected), set(scanned)
	return {"matched": sorted(exp & got), "missing": sorted(exp - got), "extra": sorted(got - exp)}


def remittance(lines: list[dict], deduct_charges: bool = True) -> dict:
	"""COD owed to a merchant: collected amounts, less the shipping charges of those parcels when the
	merchant settles that way."""
	collected = round(sum(float(x.get("cod_collected") or 0) for x in lines), 2)
	charges = round(sum(float(x.get("charges") or 0) for x in lines), 2) if deduct_charges else 0.0
	return {"collected": collected, "charges": charges, "payable": round(collected - charges, 2)}


def haversine(a, b) -> float:
	lat1, lng1, lat2, lng2 = map(radians, (a[0], a[1], b[0], b[1]))
	h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
	return 2 * 6371.0088 * asin(min(1.0, sqrt(h)))


def order_stops(start, stops: list[dict]) -> list[dict]:
	"""Nearest-neighbour order for stops [{"key", "lat", "lng"}]; stops without a location go last."""
	located = [s for s in stops if s.get("lat") and s.get("lng")]
	others = [s for s in stops if not (s.get("lat") and s.get("lng"))]
	out, here = [], start
	while located:
		if here:
			nxt = min(located, key=lambda s: haversine(here, (s["lat"], s["lng"])))
		else:
			nxt = located[0]
		located.remove(nxt)
		out.append(nxt)
		here = (nxt["lat"], nxt["lng"])
	return out + others
