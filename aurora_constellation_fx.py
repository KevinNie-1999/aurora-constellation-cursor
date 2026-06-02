from __future__ import annotations

import atexit
import ctypes
import json
import logging
import math
import os
import random
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parent
PID_FILE = ROOT / "aurora-fx.pid"
STATE_FILE = ROOT / "aurora-fx-state.json"
TRIGGER_FILE = ROOT / "aurora-fx.trigger"
LOG_FILE = ROOT / "aurora-fx.log"

FRAME_SECONDS = 1 / 30
MAX_PARTICLES = 260
FX_WIDTH = 960
FX_HEIGHT = 720

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOPMOST = 0x00000008
WS_POPUP = 0x80000000
LWA_COLORKEY = 0x00000001
ULW_ALPHA = 0x00000002
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
SW_SHOWNOACTIVATE = 4
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
HWND_TOPMOST = -1
PM_REMOVE = 0x0001
WM_DESTROY = 0x0002
WM_QUIT = 0x0012
SRCCOPY = 0x00CC0020
NULL_BRUSH = 5
NULL_PEN = 8
VK_LBUTTON = 0x01
VK_RBUTTON = 0x02
VK_MBUTTON = 0x04

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
HANDLE = ctypes.c_void_p


class Point(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class Rect(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class Size(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class BlendFunction(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_ubyte),
        ("BlendFlags", ctypes.c_ubyte),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", ctypes.c_ubyte),
    ]


class BitmapInfoHeader(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", ctypes.c_long),
        ("biHeight", ctypes.c_long),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BitmapInfo(ctypes.Structure):
    _fields_ = [("bmiHeader", BitmapInfoHeader), ("bmiColors", wintypes.DWORD * 3)]


class Msg(ctypes.Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", Point),
    ]


class WndClass(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HCURSOR),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


def configure_win32_signatures() -> None:
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HINSTANCE
    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.RegisterClassW.argtypes = [ctypes.POINTER(WndClass)]
    user32.RegisterClassW.restype = wintypes.ATOM
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD,
        wintypes.LPCWSTR,
        wintypes.LPCWSTR,
        wintypes.DWORD,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.HWND,
        wintypes.HMENU,
        wintypes.HINSTANCE,
        wintypes.LPVOID,
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.SetLayeredWindowAttributes.argtypes = [wintypes.HWND, wintypes.DWORD, wintypes.BYTE, wintypes.DWORD]
    user32.SetLayeredWindowAttributes.restype = wintypes.BOOL
    user32.UpdateLayeredWindow.argtypes = [
        wintypes.HWND,
        wintypes.HDC,
        ctypes.POINTER(Point),
        ctypes.POINTER(Size),
        wintypes.HDC,
        ctypes.POINTER(Point),
        wintypes.DWORD,
        ctypes.POINTER(BlendFunction),
        wintypes.DWORD,
    ]
    user32.UpdateLayeredWindow.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    user32.SetWindowPos.restype = wintypes.BOOL
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HDC
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
    user32.ReleaseDC.restype = ctypes.c_int
    user32.FillRect.argtypes = [wintypes.HDC, ctypes.POINTER(Rect), wintypes.HBRUSH]
    user32.FillRect.restype = ctypes.c_int
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(Rect)]
    user32.GetWindowRect.restype = wintypes.BOOL
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
    gdi32.CreateCompatibleDC.restype = wintypes.HDC
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
    gdi32.CreateDIBSection.argtypes = [
        wintypes.HDC,
        ctypes.POINTER(BitmapInfo),
        wintypes.UINT,
        ctypes.POINTER(ctypes.c_void_p),
        HANDLE,
        wintypes.DWORD,
    ]
    gdi32.CreateDIBSection.restype = wintypes.HBITMAP
    gdi32.SelectObject.argtypes = [wintypes.HDC, HANDLE]
    gdi32.SelectObject.restype = HANDLE
    gdi32.GetStockObject.argtypes = [ctypes.c_int]
    gdi32.GetStockObject.restype = HANDLE
    gdi32.CreateSolidBrush.argtypes = [wintypes.DWORD]
    gdi32.CreateSolidBrush.restype = wintypes.HBRUSH
    gdi32.CreatePen.argtypes = [ctypes.c_int, ctypes.c_int, wintypes.DWORD]
    gdi32.CreatePen.restype = HANDLE
    gdi32.Ellipse.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]
    gdi32.Ellipse.restype = wintypes.BOOL
    gdi32.MoveToEx.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    gdi32.MoveToEx.restype = wintypes.BOOL
    gdi32.LineTo.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
    gdi32.LineTo.restype = wintypes.BOOL
    gdi32.BitBlt.argtypes = [
        wintypes.HDC,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.HDC,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.DWORD,
    ]
    gdi32.BitBlt.restype = wintypes.BOOL
    gdi32.DeleteObject.argtypes = [HANDLE]
    gdi32.DeleteObject.restype = wintypes.BOOL
    gdi32.DeleteDC.argtypes = [wintypes.HDC]
    gdi32.DeleteDC.restype = wintypes.BOOL


@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    age: float
    life: float
    size: float
    color: tuple[int, int, int]
    kind: str


@dataclass
class Ring:
    x: float
    y: float
    age: float
    life: float
    radius: float
    speed: float
    color: tuple[int, int, int]


def colorref(color: tuple[int, int, int]) -> int:
    red, green, blue = color
    return red | (green << 8) | (blue << 16)


def shade(color: tuple[int, int, int], strength: float) -> tuple[int, int, int]:
    return tuple(max(1, min(255, round(channel * strength))) for channel in color)


def get_cursor_pos() -> tuple[int, int]:
    point = Point()
    if not user32.GetCursorPos(ctypes.byref(point)):
        return 0, 0
    return point.x, point.y


def configure_dpi_awareness() -> None:
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def write_pid() -> None:
    PID_FILE.write_text(str(os.getpid()), encoding="ascii")


def remove_runtime_files() -> None:
    try:
        if PID_FILE.exists() and PID_FILE.read_text(encoding="ascii").strip() == str(os.getpid()):
            PID_FILE.unlink()
    except OSError:
        pass
    try:
        STATE_FILE.unlink(missing_ok=True)
    except OSError:
        pass
    try:
        STATE_FILE.with_suffix(".tmp").unlink(missing_ok=True)
    except OSError:
        pass


class LayeredRenderer:
    def __init__(self, hwnd: int, x: int, y: int, width: int, height: int) -> None:
        self.hwnd = hwnd
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.image = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.image, "RGBA")

        screen_dc = user32.GetDC(None)
        self.memory_dc = gdi32.CreateCompatibleDC(screen_dc)
        bitmap_info = BitmapInfo()
        bitmap_info.bmiHeader.biSize = ctypes.sizeof(BitmapInfoHeader)
        bitmap_info.bmiHeader.biWidth = width
        bitmap_info.bmiHeader.biHeight = -height
        bitmap_info.bmiHeader.biPlanes = 1
        bitmap_info.bmiHeader.biBitCount = 32
        bitmap_info.bmiHeader.biCompression = 0
        self.bits = ctypes.c_void_p()
        self.bitmap = gdi32.CreateDIBSection(screen_dc, ctypes.byref(bitmap_info), 0, ctypes.byref(self.bits), None, 0)
        if not self.bitmap or not self.bits:
            raise ctypes.WinError()
        self.previous_bitmap = gdi32.SelectObject(self.memory_dc, self.bitmap)
        user32.ReleaseDC(None, screen_dc)
        self.destination = Point(x, y)
        self.source = Point(0, 0)
        self.size = Size(width, height)
        self.blend = BlendFunction(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)

    def set_destination(self, x: int, y: int) -> None:
        self.destination = Point(x, y)

    def clear(self) -> None:
        self.image.paste((0, 0, 0, 0), (0, 0, self.width, self.height))
        self.draw = ImageDraw.Draw(self.image, "RGBA")

    def circle(self, x: float, y: float, radius: float, color: tuple[int, int, int], alpha: int = 255) -> None:
        self.draw.ellipse(
            (round(x - radius), round(y - radius), round(x + radius + 1), round(y + radius + 1)),
            fill=(*color, alpha),
        )

    def line(
        self,
        start: tuple[float, float],
        end: tuple[float, float],
        color: tuple[int, int, int],
        width: int = 1,
        alpha: int = 255,
    ) -> None:
        self.draw.line((start[0], start[1], end[0], end[1]), fill=(*color, alpha), width=width)

    def ring(
        self,
        x: float,
        y: float,
        radius: float,
        color: tuple[int, int, int],
        width: int = 1,
        alpha: int = 255,
    ) -> None:
        self.draw.ellipse(
            (round(x - radius), round(y - radius), round(x + radius + 1), round(y + radius + 1)),
            outline=(*color, alpha),
            width=width,
        )

    def present(self) -> None:
        premultiplied = self.image.tobytes("raw", "BGRa")
        ctypes.memmove(self.bits, premultiplied, len(premultiplied))
        if not user32.UpdateLayeredWindow(
            self.hwnd,
            None,
            ctypes.byref(self.destination),
            ctypes.byref(self.size),
            self.memory_dc,
            ctypes.byref(self.source),
            0,
            ctypes.byref(self.blend),
            ULW_ALPHA,
        ):
            raise ctypes.WinError()

    def close(self) -> None:
        if self.memory_dc:
            gdi32.SelectObject(self.memory_dc, self.previous_bitmap)
            gdi32.DeleteObject(self.bitmap)
            gdi32.DeleteDC(self.memory_dc)


class AuroraEffects:
    trail_colors = (
        (112, 237, 255),
        (165, 153, 255),
        (255, 154, 222),
        (255, 218, 128),
        (241, 253, 255),
    )
    burst_colors = (
        (116, 246, 255),
        (181, 167, 255),
        (255, 167, 225),
        (255, 224, 139),
        (255, 255, 250),
    )

    def __init__(self) -> None:
        self.virtual_x = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
        self.virtual_y = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
        self.width = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
        self.height = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
        self.random = random.Random()
        self.particles: list[Particle] = []
        self.rings: list[Ring] = []
        self.last_time = time.monotonic()
        self.last_mouse = get_cursor_pos()
        self.button_states = {VK_LBUTTON: False, VK_RBUTTON: False, VK_MBUTTON: False}
        self.frame_count = 0
        self.frame_error_count = 0
        self.burst_count = 0
        self.running = True
        self.effects_visible = False
        self.window_proc = WNDPROC(self.handle_message)
        self.hwnd = self.create_window("Aurora Constellation FX", self.virtual_x, self.virtual_y, FX_WIDTH, FX_HEIGHT)
        self.renderer = LayeredRenderer(self.hwnd, self.virtual_x, self.virtual_y, FX_WIDTH, FX_HEIGHT)
        self.write_state()

    def create_window(self, title: str, x: int, y: int, width: int, height: int) -> int:
        class_name = "AuroraConstellationOverlay"
        instance = kernel32.GetModuleHandleW(None)
        window_class = WndClass()
        window_class.lpfnWndProc = self.window_proc
        window_class.hInstance = instance
        window_class.lpszClassName = class_name
        user32.RegisterClassW(ctypes.byref(window_class))

        ex_style = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST
        hwnd = user32.CreateWindowExW(
            ex_style,
            class_name,
            title,
            WS_POPUP,
            x,
            y,
            width,
            height,
            None,
            None,
            instance,
            None,
        )
        if not hwnd:
            raise ctypes.WinError()

        user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
        user32.SetWindowPos(
            hwnd,
            ctypes.c_void_p(HWND_TOPMOST),
            self.virtual_x,
            self.virtual_y,
            self.width,
            self.height,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
        )
        return hwnd

    def handle_message(self, hwnd: int, message: int, wparam: int, lparam: int) -> int:
        if message == WM_DESTROY:
            self.running = False
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, message, wparam, lparam)

    def local_mouse(self, point: tuple[int, int]) -> tuple[float, float]:
        return point[0] - self.virtual_x, point[1] - self.virtual_y

    def add_trail(self, previous: tuple[int, int], current: tuple[int, int]) -> None:
        dx = current[0] - previous[0]
        dy = current[1] - previous[1]
        distance = math.hypot(dx, dy)
        if distance < 1.25:
            return

        count = min(15, max(2, round(distance / 5.5)))
        for index in range(count):
            portion = (index + 1) / count
            x = previous[0] + dx * portion - self.virtual_x
            y = previous[1] + dy * portion - self.virtual_y
            backward = self.random.uniform(8.0, 22.0) / max(distance, 1.0)
            self.particles.append(
                Particle(
                    x=x + self.random.uniform(-3.6, 3.6),
                    y=y + self.random.uniform(-3.6, 3.6),
                    vx=-dx * backward + self.random.uniform(-17, 17),
                    vy=-dy * backward + self.random.uniform(-17, 17),
                    age=0.0,
                    life=self.random.uniform(0.46, 0.82),
                    size=self.random.uniform(1.4, 3.6),
                    color=self.random.choice(self.trail_colors),
                    kind=self.random.choice(("sparkle", "sparkle", "streak", "streak", "dot")),
                )
            )
        self.particles = self.particles[-MAX_PARTICLES:]

    def add_click_burst(self, point: tuple[int, int]) -> None:
        x, y = self.local_mouse(point)
        self.burst_count += 1
        for index in range(46):
            angle = math.tau * index / 46 + self.random.uniform(-0.12, 0.12)
            speed = self.random.uniform(112, 318)
            self.particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    age=0.0,
                    life=self.random.uniform(0.52, 0.96),
                    size=self.random.uniform(1.6, 4.0),
                    color=self.random.choice(self.burst_colors),
                    kind="sparkle" if index % 4 == 0 else "streak",
                )
            )
        self.rings.extend(
            (
                Ring(x, y, 0.0, 0.60, 6.0, 110.0, (107, 240, 255)),
                Ring(x, y, 0.0, 0.76, 2.0, 144.0, (255, 164, 226)),
                Ring(x, y, 0.0, 0.92, 1.0, 174.0, (185, 166, 255)),
            )
        )
        self.particles = self.particles[-MAX_PARTICLES:]

    def poll_mouse(self) -> None:
        current = get_cursor_pos()
        self.add_trail(self.last_mouse, current)
        self.last_mouse = current
        burst_added = False

        for button in self.button_states:
            is_down = bool(user32.GetAsyncKeyState(button) & 0x8000)
            if is_down and not self.button_states[button]:
                self.add_click_burst(current)
                burst_added = True
            self.button_states[button] = is_down

        if TRIGGER_FILE.exists():
            try:
                TRIGGER_FILE.unlink()
            except OSError:
                pass
            self.add_click_burst(current)
            burst_added = True

        if burst_added:
            self.write_state()

    def update(self, elapsed: float) -> None:
        active_particles = []
        for particle in self.particles:
            particle.age += elapsed
            if particle.age >= particle.life:
                continue
            drag = max(0.0, 1.0 - elapsed * 2.2)
            particle.vx *= drag
            particle.vy *= drag
            particle.vy += 18.0 * elapsed
            particle.x += particle.vx * elapsed
            particle.y += particle.vy * elapsed
            active_particles.append(particle)
        self.particles = active_particles[-MAX_PARTICLES:]

        active_rings = []
        for ring in self.rings:
            ring.age += elapsed
            if ring.age >= ring.life:
                continue
            ring.radius += ring.speed * elapsed
            active_rings.append(ring)
        self.rings = active_rings

    def draw_star(
        self,
        renderer: LayeredRenderer,
        x: float,
        y: float,
        radius: float,
        color: tuple[int, int, int],
        alpha: int = 255,
    ) -> None:
        renderer.circle(x, y, max(1.0, radius * 0.42), color, alpha)
        renderer.line((x - radius * 2.1, y), (x + radius * 2.1, y), color, 1, alpha)
        renderer.line((x, y - radius * 2.1), (x, y + radius * 2.1), color, 1, alpha)

    def render_particle(self, particle: Particle, origin_x: int, origin_y: int) -> None:
        x = particle.x - origin_x
        y = particle.y - origin_y
        remaining = 1.0 - particle.age / particle.life
        radius = particle.size * (0.62 + remaining * 0.92)
        color = shade(particle.color, 0.54 + remaining * 0.46)
        halo = shade(particle.color, 0.62 + remaining * 0.20)
        self.renderer.circle(x, y, radius * 2.15, halo, round(12 + remaining * 18))
        if particle.kind == "sparkle":
            self.draw_star(self.renderer, x, y, radius, color, round(170 + remaining * 85))
        elif particle.kind == "streak":
            trail_scale = 0.08 + remaining * 0.06
            end = x - particle.vx * trail_scale, y - particle.vy * trail_scale
            self.renderer.line((x, y), end, color, 1, round(130 + remaining * 125))
            self.renderer.circle(x, y, max(1.0, radius * 0.55), color, round(175 + remaining * 80))
        else:
            self.renderer.circle(x, y, max(1.0, radius * 0.62), color, round(175 + remaining * 80))
            self.renderer.circle(x, y, max(1.0, radius * 0.26), shade(color, 1.12), 255)

    def render_ring(self, ring: Ring, origin_x: int, origin_y: int) -> None:
        x = ring.x - origin_x
        y = ring.y - origin_y
        remaining = 1.0 - ring.age / ring.life
        color = shade(ring.color, 0.44 + remaining * 0.56)
        self.renderer.ring(x, y, ring.radius + 3, color, 3, round(16 + remaining * 24))
        self.renderer.ring(x, y, ring.radius, color, 2 if remaining > 0.42 else 1, round(130 + remaining * 110))
        if ring.age < 0.24:
            self.draw_star(self.renderer, x, y, 8.0 + remaining * 5.0, (255, 252, 231), round(180 + remaining * 75))

    def effects_origin(self) -> tuple[int, int]:
        mouse_x, mouse_y = self.local_mouse(self.last_mouse)
        xs = [mouse_x]
        ys = [mouse_y]
        for particle in self.particles:
            xs.append(particle.x)
            ys.append(particle.y)
        for ring in self.rings:
            margin = ring.radius + 16
            xs.extend((ring.x - margin, ring.x + margin))
            ys.extend((ring.y - margin, ring.y + margin))
        center_x = (min(xs) + max(xs)) / 2
        center_y = (min(ys) + max(ys)) / 2
        return round(center_x - FX_WIDTH / 2), round(center_y - FX_HEIGHT / 2)

    def render_effects(self) -> None:
        has_effects = bool(self.rings or self.particles)
        if not has_effects and not self.effects_visible:
            return

        origin_x, origin_y = self.effects_origin()
        self.renderer.set_destination(self.virtual_x + origin_x, self.virtual_y + origin_y)
        self.renderer.clear()
        for ring in self.rings:
            self.render_ring(ring, origin_x, origin_y)
        for particle in self.particles:
            self.render_particle(particle, origin_x, origin_y)
        self.renderer.present()
        self.effects_visible = has_effects

    def render(self, now: float) -> None:
        self.render_effects()

    def write_state(self) -> None:
        temp_file = STATE_FILE.with_suffix(".tmp")
        try:
            rect = Rect()
            user32.GetWindowRect(self.hwnd, ctypes.byref(rect))
            state = {
                "pid": os.getpid(),
                "hwnd": self.hwnd,
                "engine": "win32-update-layered-window-alpha",
                "virtual_screen": {
                    "x": self.virtual_x,
                    "y": self.virtual_y,
                    "width": self.width,
                    "height": self.height,
                },
                "window_rect": {
                    "left": rect.left,
                    "top": rect.top,
                    "right": rect.right,
                    "bottom": rect.bottom,
                },
                "theme": "Aurora Constellation Glass",
                "features": ["visible_particle_trail", "three_ring_click_burst", "click_through"],
                "runtime": {
                    "frames": self.frame_count,
                    "particles": len(self.particles),
                    "rings": len(self.rings),
                    "bursts": self.burst_count,
                    "frame_errors": self.frame_error_count,
                },
            }
            temp_file.write_text(json.dumps(state, indent=2), encoding="ascii")
            temp_file.replace(STATE_FILE)
        except OSError:
            logging.warning("Could not update Aurora FX runtime state", exc_info=True)
            try:
                temp_file.unlink(missing_ok=True)
            except OSError:
                pass

    def pump_messages(self) -> None:
        message = Msg()
        while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, PM_REMOVE):
            if message.message == WM_QUIT:
                self.running = False
                return
            user32.TranslateMessage(ctypes.byref(message))
            user32.DispatchMessageW(ctypes.byref(message))

    def run(self) -> None:
        try:
            while self.running:
                frame_started = time.monotonic()
                try:
                    self.pump_messages()
                    now = time.monotonic()
                    elapsed = min(0.07, max(0.001, now - self.last_time))
                    self.last_time = now
                    self.poll_mouse()
                    self.update(elapsed)
                    self.render(now)
                    self.frame_count += 1
                    if self.frame_count % 15 == 0:
                        self.write_state()
                except Exception:
                    self.frame_error_count += 1
                    logging.exception("Aurora FX frame failed")
                    time.sleep(min(1.0, 0.1 * self.frame_error_count))
                time.sleep(max(0.001, FRAME_SECONDS - (time.monotonic() - frame_started)))
        finally:
            self.renderer.close()
            user32.DestroyWindow(self.hwnd)


def main() -> None:
    logging.basicConfig(filename=LOG_FILE, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    configure_win32_signatures()
    configure_dpi_awareness()
    write_pid()
    atexit.register(remove_runtime_files)
    try:
        AuroraEffects().run()
    except Exception:
        logging.exception("Aurora FX exited unexpectedly")
        raise


if __name__ == "__main__":
    main()
