"""Air waybill numbers with no Frappe imports: a prefix, a running number and a mod-7 check digit (the
scheme IATA uses for air waybills)."""


def check_digit(number: int) -> int:
	return int(number) % 7


def make(prefix: str, serial: int, width: int = 8) -> str:
	return f"{prefix}{serial:0{width}d}{check_digit(serial)}"


def valid(awb: str, prefix: str) -> bool:
	awb = (awb or "").strip().upper()
	if not awb.startswith(prefix.upper()):
		return False
	digits = awb[len(prefix) :]
	if not digits.isdigit() or len(digits) < 2:
		return False
	return check_digit(int(digits[:-1])) == int(digits[-1])


def clean(scanned: str) -> str:
	"""What a scanner gives can carry spaces or a lower-case prefix."""
	return "".join((scanned or "").split()).upper()
