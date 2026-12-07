"""COM port auto-detection for the ESP32-S3 radio board.

The board has two USB-C sockets:
- native USB (ESP32-S3 USB Serial/JTAG): VID:PID 303A:1001 -> use this
- UART bridge (CH343): VID:PID 1A86:55D3 -> console only, never use
  for the COBS link (having it connected during experiments also
  disturbed the native USB link; keep that cable unplugged).

Pure logic, no GUI: `classify_ports` takes objects with
device/vid/pid/description attributes (pyserial ListPortInfo shape)
so tests can mock them.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from i18n import tr

ESP32S3_NATIVE_VID = 0x303A
ESP32S3_NATIVE_PID = 0x1001
CH343_VID = 0x1A86
CH343_PID = 0x55D3


@dataclass
class PortScanResult:
    candidates: list = field(default_factory=list)   # native USB ports
    uart_ports: list = field(default_factory=list)   # CH343 (excluded)
    other_ports: list = field(default_factory=list)

    @property
    def selected(self):
        """Auto-selected device, or None if zero / ambiguous."""
        if len(self.candidates) == 1:
            return self.candidates[0].device
        return None

    def guidance(self, lang: str = "ja") -> str:
        if len(self.candidates) == 1:
            return tr(lang, "port_detected",
                      device=self.candidates[0].device)
        if len(self.candidates) > 1:
            names = ", ".join(p.device for p in self.candidates)
            return tr(lang, "port_multiple", names=names)
        msg = tr(lang, "port_not_found")
        if self.uart_ports:
            names = ", ".join(p.device for p in self.uart_ports)
            msg += tr(lang, "port_uart_only", names=names)
        return msg

def classify_ports(ports) -> PortScanResult:
    result = PortScanResult()
    for p in ports:
        vid = getattr(p, "vid", None)
        pid = getattr(p, "pid", None)
        if vid == ESP32S3_NATIVE_VID and pid == ESP32S3_NATIVE_PID:
            result.candidates.append(p)
        elif vid == CH343_VID and pid == CH343_PID:
            result.uart_ports.append(p)
        else:
            result.other_ports.append(p)
    return result


def scan_ports() -> PortScanResult:
    from serial.tools import list_ports

    return classify_ports(list(list_ports.comports()))
