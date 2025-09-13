import math
import os
from typing import Dict, Sequence, Mapping, Any

from requests import Session, Request, Response
from requests.auth import AuthBase
from urllib.parse import urljoin

from ...models import PrinterState, FileInfo, TemperatureReading, JobInfoResponse, PrinterTemperatures, Progress
from .base import PrinterClient


class MoonrakerClient(PrinterClient):

    def __init__(self, base_url: str, api_key: str):
        self._base_url = base_url
        self._session = Session()
        self._session.auth = self.MoonrakerAPIKeyAuthorizer(api_key)

    def _request(self, method: str, path: str, check_status: bool = False, *args, **kwargs) -> Response:
        resp = self._session.request(method, urljoin(self._base_url, path), *args, **kwargs)
        if check_status:
            resp.raise_for_status()
        return resp

    def _call_api(self, method, path, unwrap: bool = True, params=None, **kwargs):
        if kwargs:
            payload = dict(**kwargs)
        else:
            payload = None
        resp = self._request(method, path, json=payload, params=params)
        resp_data = resp.json()
        if not unwrap:
            return resp_data
        result = resp_data.get('result', None)
        if not 'result':
            raise ValueError("Moonraker response did not contain a result", resp_data)
        elif result == 'ok':
            return True
        else:
            return result

    def _query_printer_objects(self, query: Mapping[str, Sequence[str]]):
        resp = self._call_api('GET', 'printer/objects/query', params={k: ','.join(v) for k, v in query.items()})
        return resp['status']

    def _file_metadata(self, filename) -> Mapping[str, Any]:
        return self._call_api('GET', 'server/files/metadata', params={
            'filename': filename
        })

    class MoonrakerAPIKeyAuthorizer(AuthBase):
        def __init__(self, api_key):
            self.__api_key = api_key

        def __call__(self, request: Request):
            request.headers['X-Api-Key'] = self.__api_key
            return request

    def get_printer_status(self):
        return self._call_api('GET', 'api/printer', unwrap=False)

    @staticmethod
    def _status_temps(status: Dict) -> Dict[str, TemperatureReading]:
        return {k: TemperatureReading(**v) for k, v in status.get("temperature", {}).items()}

    def get_job_info(self) -> JobInfoResponse:
        klipper_data = self._query_printer_objects(
            {
                'virtual_sdcard': ('progress', 'file_position', 'file_path', 'file_position', 'file_size'),
                'print_stats': ('filename', 'print_duration')
            }
        )
        if file_path := klipper_data['print_stats'].get('filename'):
            state = "Printing"
            file_data = self._file_metadata(file_path)
            time_elapsed = klipper_data['print_stats']['print_duration']
            file_name = os.path.basename(file_path)
            current_progress = klipper_data['virtual_sdcard']['progress']
            if 'estimated_time' in file_data:
                time_left = file_data['estimated_time'] - time_elapsed
            else:
                time_left = time_elapsed * (1 - current_progress) / current_progress
            time_left = min(0, time_left)
            progress = Progress(
                completion=current_progress,  # 0-100%
                filepos=klipper_data['virtual_sdcard']['file_position'],  # Bytes
                printTime=time_elapsed,  # Seconds
                printTimeLeft=time_left  # Seconds
                # PrintTimeLeftOrigin not supported
            )
            job = {
                'file': FileInfo(
                    name=file_name,  # Without path
                    origin='local',  # The origin of the file being printed, always local for moonraker
                    size=klipper_data['virtual_sdcard']['file_size'],  # Bytes
                    date=int(file_data['modified'])  # Unix TS (Docs unclear if seconds or millis)
                )}
        else:
            state = "Idle"
            progress = None
            job = {}

        return JobInfoResponse(
            job=job,
            progress=progress,
            state=state,
            error=None
        )

    def cancel_job(self) -> None:
        self._call_api('POST', 'printer/print/cancel')

    def pause_job(self) -> None:
        self._call_api('POST', 'printer/print/pause')

    def get_printer_temperatures(self) -> Dict[str, TemperatureReading]:
        return self._status_temps(self.get_printer_status())

    def _get_printer_temperatures_obj(self, status=None) -> PrinterTemperatures:
        if not status:
            status = self.get_printer_status()
        temps = self._status_temps(status)
        hotend: TemperatureReading = temps.get('tool0')
        bed: TemperatureReading = temps.get('bed')
        return PrinterTemperatures(
            nozzle_actual=hotend.actual,
            nozzle_target=hotend.target,
            bed_actual=bed.actual,
            bed_target=bed.target
        )

    def percent_complete(self) -> float:
        return self.get_job_info().progress.completion

    def current_file(self) -> FileInfo:
        return self.get_job_info().job['file']

    _STANDIN_TEMPS = {
        "nozzle_actual": 0.0,
        "nozzle_target": 0.0,
        "bed_actual": 0.0,
        "bed_target": 0.0
    }

    def nozzle_and_bed_temps(self) -> Dict[str, float]:
        if temps := self._get_printer_temperatures_obj():
            return {
                "nozzle_actual": temps.nozzle_actual,
                "nozzle_target": temps.nozzle_target,
                "bed_actual": temps.bed_actual,
                "bed_target": temps.bed_target
            }
        else:
            return self._STANDIN_TEMPS.copy()

    def get_printer_state(self) -> PrinterState:
        return PrinterState(
            temperatureReading=self._get_printer_temperatures_obj(),
            jobInfoResponse=self.get_job_info()
        )
