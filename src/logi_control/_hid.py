"""Pick the HID backend: on Linux use hidapi's hidraw build (reports usage pages, matches udev hidraw rules);
the plain `hid` module there is the libusb build, which reports usage_page 0 and finds nothing useful."""
import sys

if sys.platform.startswith("linux"):
    try:
        import hidraw as hid
    except ImportError:
        import hid
else:
    import hid

__all__ = ["hid"]
