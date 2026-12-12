"""Barcodes and QR codes for shipping labels (exposed to print formats through the jinja hook)."""

import base64
import io


def barcode_data_uri(text: str) -> str:
	from courier_x.utils.barcode import svg

	return (
		"data:image/svg+xml;base64,"
		+ base64.b64encode(svg(text or "-", height=70, module=2).encode()).decode()
	)


def tracking_qr_data_uri(awb: str) -> str:
	import pyqrcode

	from courier_x.utils.notify import tracking_link

	stream = io.BytesIO()
	pyqrcode.create(tracking_link(awb), error="M").svg(
		stream, scale=3, xmldecl=False, svgclass=None, lineclass=None, omithw=False, quiet_zone=2
	)
	return "data:image/svg+xml;base64," + base64.b64encode(stream.getvalue()).decode()
