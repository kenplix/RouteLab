import ctypes
import ctypes.util
import sys

APP_NAME = "RouteLab"
AUTHOR = "Oleksandr Tolstoi"


def _send(objc, receiver, selector: str, *args):
    """Calls `[receiver selector:args...]` through the Objective-C runtime (pointer arguments and result)."""
    prototype = ctypes.CFUNCTYPE(ctypes.c_void_p, *[ctypes.c_void_p] * (2 + len(args)))
    send = prototype(("objc_msgSend", objc))
    return send(receiver, objc.sel_registerName(selector.encode()), *args)


def set_macos_app_name(name: str = APP_NAME) -> None:
    """Replaces "Python" / "python3.x" in the menu bar and Dock; must run before `QApplication`.

    macOS takes the name from the bundle that holds the interpreter, so the bundle's in-memory
    Info dictionary is edited. Does nothing on other platforms.
    """
    if sys.platform != "darwin":
        return
    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
    ctypes.cdll.LoadLibrary(ctypes.util.find_library("Foundation"))
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]

    def string(text: str):
        chars = ctypes.c_char_p(text.encode())
        return _send(objc, objc.objc_getClass(b"NSString"), "stringWithUTF8String:", chars)

    bundle = _send(objc, objc.objc_getClass(b"NSBundle"), "mainBundle")
    info = _send(objc, bundle, "infoDictionary")
    if not info:
        return
    for key in ("CFBundleName", "CFBundleDisplayName"):
        _send(objc, info, "setObject:forKey:", string(name), string(key))
