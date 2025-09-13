from abc import ABC, abstractmethod
from typing import Dict

from printguard.models import PrinterType, JobInfoResponse, TemperatureReading, FileInfo, PrinterState


class PrinterClient(ABC):
    """
    Abstraction of a printer client. Connects to (over the network, or otherwise) a printer (or controller) to get
    data, and manage jobs
    This structure is based on the OctoPrintClient as presented in the initial public release
    """
    @abstractmethod
    def __init__(self, base_url: str, api_key: str):
        pass

    @abstractmethod
    def get_job_info(self) -> JobInfoResponse:
        pass

    @abstractmethod
    def cancel_job(self) -> None:
        pass

    @abstractmethod
    def pause_job(self) -> None:
        pass

    @abstractmethod
    def get_printer_temperatures(self) -> Dict[str, TemperatureReading]:
        pass

    @abstractmethod
    def percent_complete(self) -> float:
        pass

    @abstractmethod
    def current_file(self) -> FileInfo:
        pass

    @abstractmethod
    def nozzle_and_bed_temps(self) -> Dict[str, float]:
        pass

    @abstractmethod
    def get_printer_state(self) -> PrinterState:
        pass
