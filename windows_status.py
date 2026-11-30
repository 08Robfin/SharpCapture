"""Small native Windows lifetime window; no browser or toolkit dependency."""
import os
import threading


class StatusWindow:
    def __init__(self, on_exit, on_open=None):
        self.ready = threading.Event()
        self.error = None
        self.on_exit = on_exit
        self.on_open = on_open
        self.thread = threading.Thread(target=self._run, name='desktop-window', daemon=True)
        self.thread.start()
        if not self.ready.wait(10):raise RuntimeError('Could not open the desktop window')
        if self.error:raise self.error

    def close(self):
        self.user.PostMessageW(self.hwnd, 0x8001, 0, 0)
        self.thread.join(timeout=3)

    def _run(self):
        try:self._window_loop()
        except Exception as error:
            self.error = error
            self.ready.set()

    def _window_loop(self):
        import ctypes
        from ctypes import wintypes as w
        user = self.user = ctypes.WinDLL('user32', use_last_error=True)
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        gdi = ctypes.WinDLL('gdi32', use_last_error=True)
        result_type = ctypes.c_ssize_t
        callback = ctypes.WINFUNCTYPE(result_type, w.HWND, w.UINT, w.WPARAM, w.LPARAM)

        class WindowClass(ctypes.Structure):
            _fields_ = [('style', w.UINT), ('proc', callback), ('class_extra', ctypes.c_int),
                        ('window_extra', ctypes.c_int), ('instance', w.HINSTANCE),
                        ('icon', w.HICON), ('cursor', w.HANDLE), ('background', w.HBRUSH),
                        ('menu', w.LPCWSTR), ('name', w.LPCWSTR)]

        user.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        user.DefWindowProcW.restype = result_type
        user.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            w.HWND, w.HMENU, w.HINSTANCE, ctypes.c_void_p]
        user.CreateWindowExW.restype = w.HWND
        user.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        user.SendMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
        user.SendMessageW.restype = result_type
        user.DestroyWindow.argtypes = [w.HWND]
        user.SetWindowTextW.argtypes = [w.HWND, w.LPCWSTR]
        user.EnableWindow.argtypes = [w.HWND, w.BOOL]
        user.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
        user.LoadCursorW.argtypes = [w.HINSTANCE, ctypes.c_void_p]
        user.LoadCursorW.restype = w.HANDLE
        kernel.GetModuleHandleW.argtypes = [w.LPCWSTR]
        kernel.GetModuleHandleW.restype = w.HINSTANCE
        gdi.GetStockObject.argtypes = [ctypes.c_int]
        gdi.GetStockObject.restype = w.HANDLE
        closing = False

        @callback
        def procedure(hwnd, message, wp, lp):
            nonlocal closing
            if message == 0x0010 or (message == 0x0111 and wp & 0xffff == 1):
                if not closing:
                    closing = True
                    user.SetWindowTextW(self.label, 'Stopping capture and ADB…')
                    user.EnableWindow(self.button, False)
                    user.EnableWindow(self.open_button, False)
                    threading.Thread(target=self.on_exit, daemon=True).start()
                return 0
            if message == 0x0111 and wp & 0xffff == 2:
                if not closing and self.on_open:
                    threading.Thread(target=self.on_open, daemon=True).start()
                return 0
            if message == 0x8001:
                user.DestroyWindow(hwnd)
                return 0
            if message == 0x0002:
                user.PostQuitMessage(0)
                return 0
            return user.DefWindowProcW(hwnd, message, wp, lp)

        instance = kernel.GetModuleHandleW(None)
        name = 'SharpCaptureStatusWindow-' + str(os.getpid())
        wc = WindowClass(0, procedure, 0, 0, instance, None,
                         user.LoadCursorW(None, ctypes.c_void_p(32512)), 6, None, name)
        user.RegisterClassW.argtypes = [ctypes.POINTER(WindowClass)]
        if not user.RegisterClassW(ctypes.byref(wc)):raise ctypes.WinError(ctypes.get_last_error())
        # Caption, system menu and minimize only: a small fixed-size utility.
        self.hwnd = user.CreateWindowExW(0, name, 'SharpCapture', 0x00CA0000,
            0x80000000, 0x80000000, 410, 190, None, None, instance, None)
        if not self.hwnd:raise ctypes.WinError(ctypes.get_last_error())
        self.label = user.CreateWindowExW(0, 'STATIC', 'SharpCapture is running.',
            0x50000000, 24, 22, 350, 24, self.hwnd, None, instance, None)
        hint = user.CreateWindowExW(0, 'STATIC', 'The controls open in your web browser.',
            0x50000000, 24, 50, 350, 24, self.hwnd, None, instance, None)
        self.open_button = user.CreateWindowExW(0, 'BUTTON', 'Open web interface',
            0x50010001, 24, 94, 230, 32, self.hwnd, 2, instance, None)
        self.button = user.CreateWindowExW(0, 'BUTTON', 'Exit',
            0x50010000, 270, 94, 90, 32, self.hwnd, 1, instance, None)
        gdi.CreateFontW.argtypes = [ctypes.c_int] * 5 + [w.DWORD] * 8 + [w.LPCWSTR]
        gdi.CreateFontW.restype = w.HANDLE
        font = gdi.CreateFontW(-16, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 5, 0, 'Segoe UI')
        for control in (self.label, hint, self.open_button, self.button):
            user.SendMessageW(control, 0x0030, font or gdi.GetStockObject(17), 1)
        theme = ctypes.WinDLL('uxtheme')
        theme.SetWindowTheme.argtypes = [w.HWND, w.LPCWSTR, w.LPCWSTR]
        for control in (self.open_button, self.button):theme.SetWindowTheme(control, 'Explorer', None)
        user.ShowWindow(self.hwnd, 5)
        self.ready.set()
        msg = w.MSG()
        while user.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user.TranslateMessage(ctypes.byref(msg))
            user.DispatchMessageW(ctypes.byref(msg))
        user.UnregisterClassW.argtypes = [w.LPCWSTR, w.HINSTANCE]
        user.UnregisterClassW(name, instance)
        gdi.DeleteObject.argtypes = [w.HANDLE]
        if font:gdi.DeleteObject(font)
