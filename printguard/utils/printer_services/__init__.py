from .moonraker import MoonrakerClient
from .octoprint import OctoPrintClient
from ...models import PrinterType

from typing import TYPE_CHECKING, Tuple, Optional

if TYPE_CHECKING:
    from .base import PrinterClient

_IMPLEMENTATIONS = {
    PrinterType.OCTOPRINT: OctoPrintClient,
    PrinterType.MOONRAKER: MoonrakerClient
}


def get_printer_client(printer_type: PrinterType, *args, **kwargs) -> 'PrinterClient':
    if printer_type not in _IMPLEMENTATIONS:
        raise ValueError(f"Printer type {printer_type!s} is not supported.")
    return _IMPLEMENTATIONS[printer_type](*args, **kwargs)

