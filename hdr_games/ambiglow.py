"""Ambiglow on a Philips Evnia 34M2C6500: lit while a game runs, dark otherwise."""
import fcntl
import glob
import logging
import os
import struct

USB_ID = "0CF2:0000B208"  # the only model tested; keyboards also have LampArrays
HIDIOCSFEATURE, HIDIOCGFEATURE = 6, 7


def find_device() -> tuple[str, str] | None:
    """The lighting device and an identity that changes when it is plugged in again."""
    for entry in glob.glob("/sys/class/hidraw/hidraw*"):
        try:
            with open(f"{entry}/device/uevent") as f:
                if USB_ID not in f.read():
                    continue
            with open(f"{entry}/device/report_descriptor", "rb") as f:
                if f.read(2) != b"\x05\x59":  # HID Lighting and Illumination page
                    continue
        except OSError:
            continue  # unplugged while we looked
        return f"/dev/{os.path.basename(entry)}", os.path.realpath(f"{entry}/device")
    return None


def _feature(fd: int, data: bytes, request: int) -> bytearray:
    buffer = bytearray(data)
    fcntl.ioctl(fd, 0xC0004800 | len(buffer) << 16 | request, buffer)
    return buffer


def send(path: str, on: bool) -> None:
    """On: the monitor runs the effect chosen in its menu. Off: every lamp black."""
    fd = os.open(path, os.O_RDWR)
    try:
        if not on:
            attributes = _feature(fd, bytes([1]) + bytes(22), HIDIOCGFEATURE)
            count = struct.unpack_from("<H", attributes, 1)[0]
            if not count:
                raise OSError("Ambiglow reports no lamps")
        _feature(fd, bytes([6, on]), HIDIOCSFEATURE)  # who drives the lamps
        if not on:
            black = struct.pack("<BBHH4B", 5, 1, 0, count - 1, 0, 0, 0, 0)
            _feature(fd, black, HIDIOCSFEATURE)
    finally:
        os.close(fd)


class Ambiglow:
    def __init__(self, off_delay: float, find=find_device, send=send):
        self.off_delay, self.find, self.send = off_delay, find, send
        self.until = float("-inf")
        self.sent = None  # (device identity, on) last sent successfully
        self.last_error = None

    def tick(self, playing: bool, now: float) -> None:
        if playing:
            self.until = now + self.off_delay
        self._set(playing or now < self.until)

    def restore(self) -> None:
        """Give the lights back to the monitor, for when the service stops."""
        self._set(True)

    def _set(self, on: bool) -> None:
        device = self.find()
        if device is None:
            self.sent = None
            return
        path, identity = device
        if (identity, on) == self.sent:
            return
        try:
            self.send(path, on)
        except OSError as error:
            if str(error) != self.last_error:  # don't repeat it
                logging.error("Ambiglow: %s (will retry)", error)
            self.last_error = str(error)
            return
        self.sent, self.last_error = (identity, on), None
        logging.info("Ambiglow %s", "on" if on else "off")
