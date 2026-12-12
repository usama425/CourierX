"""Shipping charges with no Frappe imports: volumetric and chargeable weight, rate card slabs and surcharges."""

from math import ceil


def volumetric_kg(length_cm: float, width_cm: float, height_cm: float, divisor: float = 5000.0) -> float:
	if not (length_cm and width_cm and height_cm) or not divisor:
		return 0.0
	return round(length_cm * width_cm * height_cm / divisor, 3)


def round_up(weight: float, step: float = 0.5) -> float:
	return round(ceil(round(weight / step, 6)) * step, 3) if weight > 0 else step


def chargeable_kg(pieces: list[dict], divisor: float = 5000.0, step: float = 0.5) -> dict:
	"""pieces: [{"qty", "weight", "length", "width", "height"}] → actual, volumetric and chargeable totals.
	Each piece is charged on the greater of its weight and its volume weight."""
	actual = volumetric = billed = 0.0
	for p in pieces:
		qty = int(p.get("qty") or 1)
		w = float(p.get("weight") or 0)
		v = volumetric_kg(
			float(p.get("length") or 0), float(p.get("width") or 0), float(p.get("height") or 0), divisor
		)
		actual += qty * w
		volumetric += qty * v
		billed += qty * max(w, v)
	return {
		"actual": round(actual, 3),
		"volumetric": round(volumetric, 3),
		"chargeable": round_up(billed, step),
	}


def slab_charge(
	weight: float, slabs: list[dict], additional_per_kg: float = 0.0, additional_step: float = 0.5
) -> float:
	"""The rate of the first slab the weight fits in ([{"upto_kg", "rate"}], any order); above the last
	slab, its rate plus `additional_per_kg` for each started `additional_step`."""
	ordered = sorted(slabs, key=lambda s: float(s["upto_kg"]))
	if not ordered:
		raise ValueError("The rate card has no slabs")
	for s in ordered:
		if weight <= float(s["upto_kg"]) + 1e-9:
			return float(s["rate"])
	last = ordered[-1]
	extra_steps = ceil(round((weight - float(last["upto_kg"])) / additional_step, 6))
	return round(float(last["rate"]) + extra_steps * additional_per_kg * additional_step, 2)


def quote(
	weight: float,
	card: dict,
	cod_amount: float = 0.0,
	declared_value: float = 0.0,
	remote: bool = False,
	tax_pct: float = 0.0,
) -> dict:
	"""All charges for a shipment. card: {slabs, additional_per_kg, fuel_pct, cod_pct, cod_min, insurance_pct,
	remote_fee}."""
	freight = slab_charge(
		weight,
		card["slabs"],
		float(card.get("additional_per_kg") or 0),
		float(card.get("additional_step") or 0.5),
	)
	fuel = round(freight * float(card.get("fuel_pct") or 0) / 100, 2)
	cod_fee = 0.0
	if cod_amount:
		cod_fee = round(
			max(cod_amount * float(card.get("cod_pct") or 0) / 100, float(card.get("cod_min") or 0)), 2
		)
	insurance = (
		round(declared_value * float(card.get("insurance_pct") or 0) / 100, 2) if declared_value else 0.0
	)
	remote_fee = float(card.get("remote_fee") or 0) if remote else 0.0
	net = round(freight + fuel + cod_fee + insurance + remote_fee, 2)
	tax = round(net * tax_pct / 100, 2)
	return {
		"freight": freight,
		"fuel": fuel,
		"cod_fee": cod_fee,
		"insurance": insurance,
		"remote_fee": remote_fee,
		"net": net,
		"tax": tax,
		"total": round(net + tax, 2),
	}
