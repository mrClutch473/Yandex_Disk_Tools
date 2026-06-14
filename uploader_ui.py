import sys
import os
import threading
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QSlider, QFileDialog,
    QDialog, QTextEdit, QFrame, QSizePolicy, QGraphicsOpacityEffect,
    QMessageBox,
)
from PyQt5.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, QTimer, QEvent, QThread, pyqtSignal, QSize,
)
from PyQt5.QtGui import (
    QPainter, QBrush, QColor, QFont, QPainterPath,
    QLinearGradient, QFontMetrics, QPen, QIcon, QPixmap,
)

import uploader_service


C = {
    "bg":       "#0C0F16",
    "card":     "#141720",
    "input":    "#0E1118",
    "hover":    "#1A1E2A",
    "border":   "#1E2535",
    "border2":  "#2A3550",

    "blue":     "#4A9EFF",
    "blue_d":   "#0D2A5E",
    "green":    "#22D3A0",
    "green_d":  "#0A3028",
    "yellow":   "#FFB347",
    "yellow_d": "#2E1F00",
    "red":      "#FF4757",
    "purple":   "#A78BFA",

    "text":     "#E2E8F0",
    "text2":    "#64748B",
    "text3":    "#3A4560",
}
FONT = "Segoe UI"

LOG_COLORS = {
    "info":    C["text2"],
    "warn":    C["yellow"],
    "error":   C["red"],
    "success": C["green"],
    "debug":   C["text3"],
}
LOG_PREFIXES = {
    "info":    "INFO ",
    "warn":    "WARN ",
    "error":   "ERR  ",
    "success": "OK   ",
    "debug":   "DBG  ",
}


# ─────────────────────────────────────────────────────────────────────────────
#  STYLESHEET
# ─────────────────────────────────────────────────────────────────────────────
def _css_input(border_color: str = None):
    bc = border_color or C["border"]
    return f"""
        QLineEdit {{
            background: {C['input']}; color: {C['text']};
            border: 1px solid {bc}; border-radius: 8px;
            padding: 8px 12px; font-size: 13px;
            selection-background-color: {C['blue_d']};
        }}
        QLineEdit:focus  {{ border-color: {C['blue']}; }}
        QLineEdit:disabled {{ color: {C['text3']}; border-color: {C['input']}; }}
    """


def _css_btn(variant="default", small=False):
    h  = "36px" if small else "42px"
    fs = "12px" if small else "13px"
    r  = "8px"  if small else "10px"
    if variant == "primary":
        return f"""
            QPushButton {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #1A60EE, stop:1 {C['blue']});
                color:#fff; border:none; border-radius:{r};
                font-size:{fs}; font-weight:600;
                min-height:{h}; padding:0 20px;
            }}
            QPushButton:hover {{
                background: qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #2A70FE, stop:1 #5AAFFF);
            }}
            QPushButton:pressed  {{ background:#1450D0; }}
            QPushButton:disabled {{ background:{C['blue_d']}; color:{C['text3']}; }}
        """
    elif variant == "danger":
        return f"""
            QPushButton {{
                background:transparent; color:{C['red']};
                border:1px solid {C['red']}; border-radius:{r};
                font-size:{fs}; font-weight:600;
                min-height:{h}; padding:0 20px;
            }}
            QPushButton:hover    {{ background:rgba(255,71,87,0.12); }}
            QPushButton:disabled {{ color:{C['text3']}; border-color:{C['border']}; }}
        """
    else:
        return f"""
            QPushButton {{
                background:transparent; color:{C['text2']};
                border:1px solid {C['border']}; border-radius:{r};
                font-size:{fs}; font-weight:500;
                min-height:{h}; padding:0 16px;
            }}
            QPushButton:hover {{
                color:{C['text']}; border-color:{C['border2']};
                background:{C['hover']};
            }}
            QPushButton:disabled {{ color:{C['text3']}; border-color:{C['input']}; }}
        """


def _lbl_style(size=12, color=None, bold=False):
    c = color or C["text"]
    w = "600" if bold else "400"
    return f"color:{c}; font-size:{size}px; font-weight:{w}; background:transparent; border:none;"


_EYE_OPEN_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
     stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <path d="M1.5 12C3.5 7.5 7.5 5 12 5s8.5 2.5 10.5 7c-2 4.5-6 7-10.5 7s-8.5-2.5-10.5-7Z"/>
  <circle cx="12" cy="12" r="3"/>
</svg>
"""

_EYE_CLOSED_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none"
     stroke="{color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
  <path d="M2 12s4-3.5 10-3.5S22 12 22 12"/>
  <path d="M2 12s4 3.5 10 3.5S22 12 22 12" opacity="0"/>
  <path d="M3.5 16.5 6 14"/>
  <path d="M20.5 16.5 18 14"/>
  <path d="M9.5 17.5 10.3 14.8"/>
  <path d="M14.5 17.5 13.7 14.8"/>
  <path d="M12 14.5c1.4 0 2.4-.5 3-1"/>
  <path d="M12 14.5c-1.4 0-2.4-.5-3-1"/>
</svg>
"""


def _make_eye_icon(color: str, closed: bool = False, size: int = 18) -> QIcon:
    from PyQt5.QtSvg import QSvgRenderer
    from PyQt5.QtCore import QByteArray

    svg_src = (_EYE_CLOSED_SVG if closed else _EYE_OPEN_SVG).format(color=color)
    renderer = QSvgRenderer(QByteArray(svg_src.encode("utf-8")))
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


class _LogoIcon(QWidget):
    SIZE = 40

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        s = self.SIZE
        r = 10.0

        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#0D2A5E"))
        bg = QPainterPath()
        bg.addRoundedRect(0.0, 0.0, float(s), float(s), r, r)
        p.drawPath(bg)

        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#4A9EFF"), 1.5))
        border = QPainterPath()
        border.addRoundedRect(0.75, 0.75, float(s) - 1.5, float(s) - 1.5, r - 0.5, r - 0.5)
        p.drawPath(border)

        pen = QPen(QColor("#4A9EFF"), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)

        cx = s / 2.0

        p.drawLine(int(cx - 7), 9, int(cx), 19)
        p.drawLine(int(cx + 7), 9, int(cx), 19)
        p.drawLine(int(cx), 19, int(cx), 31)

        p.end()


# ─────────────────────────────────────────────────────────────────────────────
#  ANIMATED PROGRESS BAR
# ─────────────────────────────────────────────────────────────────────────────
class AnimatedProgressBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._done    = 0
        self._total   = 0
        self._errors  = 0
        self._shimmer = 0.0
        self.setMinimumHeight(140)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def set_progress(self, done: int, total: int, errors: int = 0):
        self._done, self._total, self._errors = done, total, errors
        self.update()

    def reset(self):
        self._done = self._total = self._errors = 0
        self._shimmer = 0.0
        self._timer.stop()
        self.update()

    def set_active(self, on: bool):
        self._timer.start(20) if on else self._timer.stop()
        self.update()

    def _tick(self):
        self._shimmer = (self._shimmer + 0.010) % 1.25
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        pct  = (self._done / self._total) if self._total > 0 else 0.0

        big_f  = QFont(FONT, 32, QFont.Bold)
        dim_f  = QFont(FONT, 20)
        unit_f = QFont(FONT, 11)

        done_str  = str(self._done)     if self._total > 0 else "—"
        total_str = f" / {self._total}" if self._total > 0 else ""
        unit_str  = "файлов"            if self._total > 0 else ""

        fm_big  = QFontMetrics(big_f)
        fm_dim  = QFontMetrics(dim_f)
        done_pw = fm_big.horizontalAdvance(done_str)
        tot_pw  = fm_dim.horizontalAdvance(total_str)
        sx = (w - done_pw - tot_pw) // 2

        base_y = 38
        p.setFont(big_f); p.setPen(QColor(C["text"]))
        p.drawText(sx, base_y, done_str)
        p.setFont(dim_f); p.setPen(QColor(C["text2"]))
        p.drawText(sx + done_pw, base_y, total_str)

        fm_unit = QFontMetrics(unit_f)
        p.setFont(unit_f); p.setPen(QColor(C["text3"]))
        p.drawText((w - fm_unit.horizontalAdvance(unit_str)) // 2, base_y + 15, unit_str)

        bar_h = 24
        bar_y = h // 2 + 16
        rad   = 12.0

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["input"]))
        trk = QPainterPath()
        trk.addRoundedRect(0.0, float(bar_y), float(w), float(bar_h), rad, rad)
        p.drawPath(trk)

        if self._total == 0:
            dash = QPen(QColor(C["border2"]))
            dash.setWidth(2); dash.setStyle(Qt.DashLine); dash.setDashPattern([3, 3])
            p.setPen(dash); p.setBrush(Qt.NoBrush)
            ol = QPainterPath()
            ol.addRoundedRect(1.0, float(bar_y) + 1, float(w) - 2,
                              float(bar_h) - 2, rad, rad)
            p.drawPath(ol)
            p.setPen(Qt.NoPen)

        if pct > 0:
            fw = max(bar_h, int(w * pct))
            grad = QLinearGradient(0, 0, fw, 0)
            grad.setColorAt(0.0,  QColor("#1050EE"))
            grad.setColorAt(0.45, QColor(C["blue"]))
            grad.setColorAt(1.0,  QColor(C["green"]))
            p.setBrush(QBrush(grad))
            fill = QPainterPath()
            fill.addRoundedRect(0.0, float(bar_y), float(fw), float(bar_h), rad, rad)
            p.drawPath(fill)
            sx2 = self._shimmer * (fw + 100) - 100
            sg  = QLinearGradient(sx2, 0, sx2 + 90, 0)
            sg.setColorAt(0.0, QColor(255, 255, 255, 0))
            sg.setColorAt(0.5, QColor(255, 255, 255, 55))
            sg.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setBrush(QBrush(sg))
            p.drawPath(fill)

        if self._total > 0:
            pct_f = QFont(FONT, 11, QFont.Bold)
            p.setFont(pct_f); p.setPen(QColor(C["text"]))
            p.drawText(0, bar_y, w, bar_h, Qt.AlignCenter, f"{int(pct * 100)}%")
        else:
            idle_f = QFont(FONT, 11)
            p.setFont(idle_f); p.setPen(QColor(C["text2"]))
            p.drawText(0, bar_y, w, bar_h, Qt.AlignCenter, "Ожидание загрузки")

        st_y = bar_y + bar_h + 11
        st_f = QFont(FONT, 11)
        p.setFont(st_f)
        if self._total > 0:
            p.setPen(QColor(C["text2"]))
            p.drawText(0, st_y, w // 2, 18, Qt.AlignLeft,
                       f"Осталось: {max(0, self._total - self._done)}")
            if self._errors > 0:
                p.setPen(QColor(C["yellow"]))
                err_str = f"⚠  Ошибок: {self._errors}"
            else:
                p.setPen(QColor(C["green"]))
                err_str = "✓  Без ошибок"
            p.drawText(w // 2, st_y, w // 2, 18, Qt.AlignRight, err_str)
        else:
            p.setPen(QColor(C["text3"]))
            p.drawText(0, st_y, w, 18, Qt.AlignCenter,
                       "Данные появятся после запуска загрузки")
        p.end()


# ─────────────────────────────────────────────────────────────────────────────
#  SLIDER
# ─────────────────────────────────────────────────────────────────────────────
class ColorSlider(QSlider):
    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self.setRange(1, 50)
        self.setValue(15)
        self.setMinimumHeight(44)
        self.setCursor(Qt.PointingHandCursor)

    def _zone_color(self, v):
        if v <= 4:  return QColor(C["text3"])
        if v <= 15: return QColor(C["green"])
        if v <= 25: return QColor(C["yellow"])
        return QColor(C["red"])

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h  = self.width(), self.height()
        val   = self.value()
        ratio = (val - 1) / 49
        hr    = 12
        cx    = int(hr + ratio * (w - 2 * hr))
        th, ty = 8, h // 2 - 4
        tx, tw = hr, w - 2 * hr

        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["input"]))
        bg = QPainterPath()
        bg.addRoundedRect(float(tx), float(ty), float(tw), float(th), 4.0, 4.0)
        p.drawPath(bg)

        fw = cx - hr
        if fw > 2:
            g = QLinearGradient(float(hr), 0.0, float(hr + fw), 0.0)
            if val <= 4:
                g.setColorAt(0.0, QColor(C["text3"])); g.setColorAt(1.0, QColor(C["text3"]))
            elif val <= 15:
                g.setColorAt(0.0, QColor(C["green"])); g.setColorAt(1.0, QColor(C["green"]))
            elif val <= 25:
                t = min(15.0 / val, 0.97)
                g.setColorAt(0.0, QColor(C["green"]))
                g.setColorAt(t, QColor(C["green"]))
                g.setColorAt(min(t + 0.02, 1.0), QColor(C["yellow"]))
                g.setColorAt(1.0, QColor(C["yellow"]))
            else:
                t1 = min(15.0 / val, 0.96)
                t2 = min(25.0 / val, 0.97)
                g.setColorAt(0.0, QColor(C["green"]))
                g.setColorAt(t1, QColor(C["green"]))
                g.setColorAt(min(t1 + 0.02, t2 - 0.01), QColor(C["yellow"]))
                g.setColorAt(t2, QColor(C["yellow"]))
                g.setColorAt(min(t2 + 0.02, 1.0), QColor(C["red"]))
                g.setColorAt(1.0, QColor(C["red"]))
            p.setBrush(QBrush(g))
            fp = QPainterPath()
            fp.addRoundedRect(float(hr), float(ty), float(fw), float(th), 4.0, 4.0)
            p.drawPath(fp)

        for tv in (5, 15, 25):
            tx2 = int(hr + ((tv - 1) / 49) * tw)
            p.setPen(QPen(QColor(C["border2"]), 1))
            p.drawLine(tx2, ty - 3, tx2, ty)
        p.setPen(Qt.NoPen)

        hc   = self._zone_color(val)
        glow = QColor(hc.red(), hc.green(), hc.blue(), 40)
        p.setBrush(glow)
        p.drawEllipse(cx - hr - 5, h // 2 - hr - 5, (hr + 5) * 2, (hr + 5) * 2)
        p.setBrush(hc)
        p.drawEllipse(cx - hr, h // 2 - hr, hr * 2, hr * 2)
        p.setBrush(QColor(255, 255, 255, 210))
        dr = 4
        p.drawEllipse(cx - dr, h // 2 - dr, dr * 2, dr * 2)
        p.end()


# ─────────────────────────────────────────────────────────────────────────────
#  LOG DIALOG
# ─────────────────────────────────────────────────────────────────────────────
class LogDialog(QDialog):
    _append_signal = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Журнал загрузки")
        self.resize(720, 500)
        self.setStyleSheet(f"""
            QDialog {{ background:{C['bg']}; }}
            QScrollBar:vertical {{
                background:{C['input']}; width:6px; border-radius:3px; margin:0;
            }}
            QScrollBar::handle:vertical {{
                background:{C['border2']}; border-radius:3px; min-height:24px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
        """)

        ly = QVBoxLayout(self)
        ly.setContentsMargins(16, 16, 16, 16)
        ly.setSpacing(10)

        hdr = QHBoxLayout()
        lbl = QLabel("📋  Журнал загрузки")
        lbl.setStyleSheet(_lbl_style(14, bold=True))
        hdr.addWidget(lbl)
        hdr.addStretch()

        for level, color in [("INFO", C["text2"]), ("OK", C["green"]),
                              ("WARN", C["yellow"]), ("ERR", C["red"]),
                              ("DBG", C["text3"])]:
            tag = QLabel(f"● {level}")
            tag.setStyleSheet(
                f"color:{color}; font-size:11px; background:transparent; border:none;"
            )
            hdr.addWidget(tag)
            hdr.addSpacing(6)

        clr = QPushButton("Очистить")
        clr.setStyleSheet(_css_btn(small=True))
        clr.clicked.connect(self._clear)
        hdr.addWidget(clr)
        ly.addLayout(hdr)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(
            f"border:none; border-top:1px solid {C['border']}; background:transparent;"
        )
        ly.addWidget(sep)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setStyleSheet(f"""
            QTextEdit {{
                background:{C['input']}; color:{C['text2']};
                border:1px solid {C['border']}; border-radius:8px;
                font-family:'Cascadia Code','Consolas',monospace;
                font-size:12px; padding:10px;
            }}
        """)
        ly.addWidget(self.log)
        self._append_signal.connect(self._do_append)

    def _clear(self):
        self.log.clear()

    def append(self, level: str, message: str):
        self._append_signal.emit(level, message)

    def _do_append(self, level: str, message: str):
        color  = LOG_COLORS.get(level, C["text2"])
        prefix = LOG_PREFIXES.get(level, "     ")
        ts     = datetime.now().strftime("%H:%M:%S")
        line = (
            f'<span style="color:{C["text3"]};font-family:Consolas,monospace">{ts}</span>'
            f'<span style="color:{color};font-family:Consolas,monospace">'
            f' {prefix} {message}</span>'
        )
        self.log.append(line)
        sb = self.log.verticalScrollBar()
        sb.setValue(sb.maximum())


# ─────────────────────────────────────────────────────────────────────────────
#  MAPPING INFO BANNER
# ─────────────────────────────────────────────────────────────────────────────
class MappingBanner(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._mode = "complete"
        self.hide()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(8)

        self._ico = QLabel()
        self._ico.setFixedWidth(20)
        self._ico.setStyleSheet("background:transparent; border:none; font-size:15px;")
        top.addWidget(self._ico)

        self._title = QLabel()
        self._title.setStyleSheet(_lbl_style(13, bold=True))
        top.addWidget(self._title, 1)

        self._btn_reset = QPushButton("Сбросить маппинг")
        self._btn_reset.setFixedHeight(30)
        top.addWidget(self._btn_reset)

        outer.addLayout(top)

        self._detail = QLabel()
        self._detail.setWordWrap(True)
        self._detail.setStyleSheet(_lbl_style(12))
        outer.addWidget(self._detail)

        self._path_lbl = QLabel()
        self._path_lbl.setWordWrap(True)
        self._path_lbl.setStyleSheet(_lbl_style(11, C["text3"]))
        outer.addWidget(self._path_lbl)

        self._apply_mode("complete")

    def _apply_mode(self, mode: str):
        self._mode = mode
        if mode == "complete":
            bg          = C["green_d"]
            border      = C["green"]
            title_color = C["green"]
            text_color  = C["green"]
            btn_color   = C["red"]
            btn_hover   = "rgba(255,71,87,0.15)"
        else:
            bg          = C["yellow_d"]
            border      = C["yellow"]
            title_color = C["yellow"]
            text_color  = C["text"]
            btn_color   = C["yellow"]
            btn_hover   = "rgba(255,179,71,0.15)"

        self.setStyleSheet(f"""
            QFrame {{
                background: {bg};
                border: 1px solid {border};
                border-radius: 10px;
            }}
        """)
        self._ico.setStyleSheet(
            f"color:{title_color}; background:transparent; border:none; font-size:15px;"
        )
        self._title.setStyleSheet(_lbl_style(13, title_color, bold=True))
        self._detail.setStyleSheet(_lbl_style(12, text_color))
        self._path_lbl.setStyleSheet(_lbl_style(11, C["text3"]))
        self._btn_reset.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                color: {btn_color};
                border: 1px solid {btn_color};
                border-radius: 6px;
                font-size: 11px;
                font-weight: 600;
                padding: 0 10px;
            }}
            QPushButton:hover {{ background: {btn_hover}; }}
        """)

    def show_info(self, uploaded: int, total: int, folder: str,
                  uploaded_at: str, mapping_path: str = ""):
        if total == 0:
            self.hide()
            return

        remaining = max(0, total - uploaded)

        if remaining == 0:
            self._apply_mode("complete")
            self._ico.setText("✅")
            self._title.setText("Маппинг найден — все файлы уже загружены")
            self._detail.setText(
                f"Загружено {uploaded} из {total} файлов · {uploaded_at} · "
                f"папка на диске: «{folder}»\n"
                f"Повторный запуск ничего не загрузит. Сбросьте маппинг чтобы начать заново."
            )
        else:
            self._apply_mode("partial")
            self._ico.setText("⏳")
            self._title.setText(f"Маппинг найден — загрузка продолжится с {uploaded + 1}-го файла")
            self._detail.setText(
                f"Уже загружено: {uploaded} из {total}  ·  осталось: {remaining}  ·  {uploaded_at}\n"
                f"Папка на Яндекс Диске: «{folder}»"
            )

        if mapping_path:
            self._path_lbl.setText(f"📄  {mapping_path}")
            self._path_lbl.show()
        else:
            self._path_lbl.hide()

        self.show()

    def hide_info(self):
        self.hide()

    @property
    def reset_button(self) -> QPushButton:
        return self._btn_reset

class DiskFolderBadge(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(150)
        self.setStyleSheet("background:transparent; border:none;")
        self.hide()

    def set_state(self, state: str):
        cfg = {
            "checking": ("⏳ проверка…",       C["text2"]),
            "exists":   ("✓ уже существует",   C["green"]),
            "new":      ("✦ будет создана",     C["blue"]),
            "error":    ("✗ ошибка проверки",   C["red"]),
        }
        text, color = cfg.get(state, ("", C["text2"]))
        self.setText(text)
        self.setStyleSheet(
            f"color:{color}; font-size:11px; background:transparent; border:none;"
        )
        self.show() if text else self.hide()

    def clear(self):
        self.setText("")
        self.hide()


class TokenCheckWorker(QThread):
    result = pyqtSignal(bool)

    def __init__(self, token: str, parent=None):
        super().__init__(parent)
        self.token = token

    def run(self):
        self.result.emit(uploader_service.check_token(self.token))


class FolderCheckWorker(QThread):
    result = pyqtSignal(str)

    def __init__(self, folder_path: str, token: str, parent=None):
        super().__init__(parent)
        self.folder_path = folder_path
        self.token       = token
        self._cancelled  = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        res = uploader_service.folder_exists(self.folder_path, self.token)
        if not self._cancelled:
            self.result.emit(res)


class UploadWorker(QThread):
    progress    = pyqtSignal(int, int, int)
    finished_ok = pyqtSignal(int, int, int)
    failed      = pyqtSignal(str)
    log_entry   = pyqtSignal(str, str)

    def __init__(self, input_dir, token, yandex_dir, mapping_file,
                 max_workers, parent=None):
        super().__init__(parent)
        self.input_dir    = input_dir
        self.token        = token
        self.yandex_dir   = yandex_dir
        self.mapping_file = mapping_file
        self.max_workers  = max_workers
        self.cancel_event = threading.Event()

    def run(self):
        def _log_cb(level, msg):
            self.log_entry.emit(level, msg)

        try:
            result = uploader_service.upload_all(
                input_dir=self.input_dir,
                token=self.token,
                yandex_dir=self.yandex_dir,
                mapping_file=self.mapping_file,
                max_workers=self.max_workers,
                progress_callback=lambda d, t, e: self.progress.emit(d, t, e),
                log_callback=_log_cb,
                cancel_event=self.cancel_event,
            )
            if result is None:
                result = {"done": 0, "total": 0, "errors": 0}
            self.finished_ok.emit(result["done"], result["total"], result["errors"])
        except Exception as e:
            self.failed.emit(str(e))

    def request_cancel(self):
        self.cancel_event.set()


# ─────────────────────────────────────────────────────────────────────────────
#  POP UP
# ─────────────────────────────────────────────────────────────────────────────
class CompletionDialog(QDialog):
    def __init__(self, done, total, errors, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Готово!")
        self.setFixedSize(360, 270)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        inner = QFrame()
        inner.setStyleSheet(f"""
            QFrame {{
                background:{C['card']};
                border:1px solid {C['border2']};
                border-radius:16px;
            }}
        """)
        outer.addWidget(inner)

        ly = QVBoxLayout(inner)
        ly.setContentsMargins(32, 28, 32, 28)
        ly.setSpacing(8)

        ico = QLabel("✅")
        ico.setAlignment(Qt.AlignCenter)
        ico.setStyleSheet("font-size:46px; background:transparent; border:none;")
        ly.addWidget(ico)

        t1 = QLabel("Загрузка завершена!")
        t1.setAlignment(Qt.AlignCenter)
        t1.setStyleSheet(_lbl_style(17, bold=True))
        ly.addWidget(t1)

        t2 = QLabel(f"✓  Загружено: {done}  /  Всего: {total}")
        t2.setAlignment(Qt.AlignCenter)
        t2.setStyleSheet(_lbl_style(12, C["green"]))
        ly.addWidget(t2)

        if errors > 0:
            t3 = QLabel(f"⚠  Файлов с ошибками: {errors}")
            t3.setAlignment(Qt.AlignCenter)
            t3.setStyleSheet(_lbl_style(12, C["yellow"]))
            ly.addWidget(t3)

        ly.addStretch()
        ok = QPushButton("Отлично! 🎉")
        ok.setFixedHeight(42)
        ok.setStyleSheet(f"""
            QPushButton {{
                background:qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #1050EE, stop:1 {C['green']});
                color:#fff; border:none; border-radius:10px;
                font-size:14px; font-weight:600;
            }}
            QPushButton:hover {{
                background:qlineargradient(x1:0,y1:0,x2:1,y2:0,
                    stop:0 #2060FF, stop:1 #32DDB0);
            }}
        """)
        ok.clicked.connect(self.accept)
        ly.addWidget(ok)

        eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(eff)
        self._anim = QPropertyAnimation(eff, b"opacity")
        self._anim.setDuration(350)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.start()


# ─────────────────────────────────────────────────────────────────────────────
#  MAIN WINDOW
# ─────────────────────────────────────────────────────────────────────────────
class UploaderWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._log_dialog     = LogDialog(self)
        self._lockable       = []
        self._lockable_spd   = []
        self.worker          = None
        self._token_checker  = None
        self._folder_checker = None
        self._live_checker   = None
        self._filling_disk_from_mapping = False

        self._live_timer = QTimer(self)
        self._live_timer.setSingleShot(True)
        self._live_timer.timeout.connect(self._trigger_live_folder_check)

        self._setup()
        self._build()
        self._refresh_lock()
        QApplication.instance().installEventFilter(self)

    def _setup(self):
        self.setWindowTitle("Yandex Disk Uploader")
        self.setMinimumWidth(540)
        self.setMaximumWidth(700)
        self.resize(620, 880)
        self.setStyleSheet(f"""
            QMainWindow {{ background:{C['bg']}; }}
            QWidget#root {{ background:{C['bg']}; }}
            QScrollBar:vertical {{
                background:{C['input']}; width:6px; border-radius:3px; margin:0;
            }}
            QScrollBar::handle:vertical {{
                background:{C['border2']}; border-radius:3px; min-height:28px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
        """)
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main_logo.ico")
        self.setWindowIcon(QIcon(icon_path))

    def _build(self):
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(24, 24, 24, 24)
        lay.setSpacing(14)

        lay.addWidget(self._make_header())
        lay.addSpacing(2)
        lay.addWidget(self._make_settings())
        lay.addWidget(self._make_speed())
        lay.addWidget(self._make_progress())
        lay.addWidget(self._make_actions())
        lay.addWidget(self._make_statusbar())
        lay.addStretch()

    def _card(self, title, dot_color):
        frame = QFrame()
        frame.setStyleSheet(f"""
            QFrame {{
                background:{C['card']};
                border:1px solid {C['border']};
                border-radius:12px;
            }}
        """)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(20, 16, 20, 20)
        lay.setSpacing(12)

        hdr = QHBoxLayout()
        dot = QLabel("●")
        dot.setFixedWidth(12)
        dot.setStyleSheet(
            f"color:{dot_color};font-size:7px;background:transparent;border:none;"
        )
        hdr.addWidget(dot)
        lbl = QLabel(title)
        lbl.setStyleSheet(_lbl_style(13, bold=True))
        hdr.addWidget(lbl)
        hdr.addStretch()
        lay.addLayout(hdr)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(
            f"border:none;border-top:1px solid {C['border']};background:transparent;"
        )
        lay.addWidget(sep)
        return frame, lay, hdr

    def _field_lbl(self, text):
        l = QLabel(text)
        l.setStyleSheet(_lbl_style(12, C["text2"]))
        return l

    def _make_header(self):
        w = QWidget()
        w.setStyleSheet("background:transparent;")
        row = QHBoxLayout(w)
        row.setContentsMargins(4, 0, 4, 0)
        row.setSpacing(12)

        row.addWidget(_LogoIcon())

        col = QVBoxLayout()
        col.setSpacing(2)
        t = QLabel("Yandex Disk Uploader")
        t.setStyleSheet(_lbl_style(17, bold=True))
        s = QLabel("Массовая загрузка фото · автоматический маппинг ссылок")
        s.setStyleSheet(_lbl_style(12, C["text2"]))
        col.addWidget(t)
        col.addWidget(s)
        row.addLayout(col)
        row.addStretch()
        return w

    def _make_settings(self):
        card, ly, _ = self._card("Настройки подключения", C["blue"])

        ly.addWidget(self._field_lbl("📁  Папка с фотографиями  *"))
        row = QHBoxLayout()
        row.setSpacing(8)
        self.inp_folder = QLineEdit()
        self.inp_folder.setPlaceholderText("Выберите папку с изображениями…")
        self.inp_folder.setReadOnly(True)
        self.inp_folder.setMinimumHeight(40)
        self.inp_folder.setStyleSheet(_css_input())
        self.inp_folder.textChanged.connect(self._on_folder_changed)
        row.addWidget(self.inp_folder)
        btn_browse = QPushButton("Обзор")
        btn_browse.setFixedWidth(82)
        btn_browse.setStyleSheet(_css_btn(small=True))
        btn_browse.clicked.connect(self._browse)
        row.addWidget(btn_browse)
        ly.addLayout(row)

        req = QLabel("⚡  Обязательное поле — без него все остальные элементы заблокированы")
        req.setStyleSheet(_lbl_style(12, C["yellow"]))
        ly.addWidget(req)

        self._mapping_banner = MappingBanner()
        self._mapping_banner.reset_button.clicked.connect(self._reset_mapping)
        ly.addWidget(self._mapping_banner)

        ly.addWidget(self._field_lbl("🔑  OAuth-токен Яндекса"))
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.inp_token = QLineEdit()
        self.inp_token.setPlaceholderText("y0_AgAAAAA…")
        self.inp_token.setEchoMode(QLineEdit.Password)
        self.inp_token.setStyleSheet(_css_input())
        self.inp_token.textChanged.connect(self._on_token_input_changed)
        row2.addWidget(self.inp_token)
        self.btn_eye = QPushButton()
        self.btn_eye.setFixedSize(42, 40)
        self.btn_eye.setIconSize(QSize(18, 18))
        self.btn_eye.setIcon(_make_eye_icon(C["text2"], closed=False))
        self.btn_eye.setCheckable(True)
        self.btn_eye.setCursor(Qt.PointingHandCursor)
        self.btn_eye.setStyleSheet(_css_btn(small=True))
        self.btn_eye.toggled.connect(self._on_eye_toggled)
        row2.addWidget(self.btn_eye)
        ly.addLayout(row2)

        disk_hdr = QHBoxLayout()
        disk_hdr.addWidget(self._field_lbl("📂  Папка на Яндекс Диске"))
        disk_hdr.addStretch()
        self._disk_badge = DiskFolderBadge()
        disk_hdr.addWidget(self._disk_badge)
        ly.addLayout(disk_hdr)

        self.inp_disk = QLineEdit("clock_images")
        self.inp_disk.setStyleSheet(_css_input())
        self.inp_disk.textChanged.connect(self._on_disk_folder_changed)
        ly.addWidget(self.inp_disk)

        self._lockable = [self.inp_token, self.btn_eye, self.inp_disk]
        return card

    def _make_speed(self):
        card, ly, hdr = self._card("Скорость загрузки", C["green"])
        self.lbl_speed = QLabel("15 потоков  ✓")
        self.lbl_speed.setStyleSheet(_lbl_style(12, C["green"], bold=True))
        hdr.addWidget(self.lbl_speed)

        self.slider = ColorSlider()
        self.slider.valueChanged.connect(self._on_speed)
        ly.addWidget(self.slider)

        ticks = QHBoxLayout()
        ticks.setContentsMargins(12, 0, 12, 0)
        l_lo = QLabel("1")
        l_lo.setStyleSheet(_lbl_style(11, C["text3"]))
        l_rec = QLabel("← рекомендуется: 5–15 →")
        l_rec.setAlignment(Qt.AlignCenter)
        l_rec.setStyleSheet(_lbl_style(11, C["text2"]))
        l_hi = QLabel("50")
        l_hi.setAlignment(Qt.AlignRight)
        l_hi.setStyleSheet(_lbl_style(11, C["text3"]))
        ticks.addWidget(l_lo); ticks.addStretch()
        ticks.addWidget(l_rec); ticks.addStretch()
        ticks.addWidget(l_hi)
        ly.addLayout(ticks)

        self.lbl_warn = QLabel(
            "⚠  Высокое значение может вызвать ошибки. "
            "Рекомендуется 5–15 потоков."
        )
        self.lbl_warn.setWordWrap(True)
        self.lbl_warn.setStyleSheet(_lbl_style(12, C["yellow"]))
        self.lbl_warn.hide()
        ly.addWidget(self.lbl_warn)

        self._lockable_spd = [self.slider]
        return card

    def _make_progress(self):
        card, ly, _ = self._card("Прогресс загрузки", C["blue"])
        self.progress = AnimatedProgressBar()
        ly.addWidget(self.progress)
        return card

    def _make_actions(self):
        w = QWidget()
        w.setStyleSheet("background:transparent;")
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(10)

        self.btn_start = QPushButton("▶  Начать загрузку")
        self.btn_start.setStyleSheet(_css_btn("primary"))
        self.btn_start.clicked.connect(self._start)
        row.addWidget(self.btn_start, stretch=1)

        self.btn_cancel = QPushButton("✕  Отменить")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.setStyleSheet(_css_btn("danger"))
        self.btn_cancel.clicked.connect(self._cancel)
        row.addWidget(self.btn_cancel, stretch=1)

        row.addStretch()

        btn_logs = QPushButton("📋  Логи")
        btn_logs.setStyleSheet(_css_btn(small=True))
        btn_logs.clicked.connect(
            lambda: (self._log_dialog.show(), self._log_dialog.raise_())
        )
        row.addWidget(btn_logs)
        return w

    def _make_statusbar(self):
        f = QFrame()
        f.setStyleSheet(f"""
            QFrame {{
                background:{C['card']};
                border:1px solid {C['border']};
                border-radius:8px;
            }}
        """)
        row = QHBoxLayout(f)
        row.setContentsMargins(14, 9, 14, 9)
        row.setSpacing(8)
        self.st_dot = QLabel("●")
        self.st_dot.setFixedWidth(12)
        self.st_dot.setStyleSheet(
            f"color:{C['text3']};font-size:7px;background:transparent;border:none;"
        )
        row.addWidget(self.st_dot)
        self.st_lbl = QLabel("Выберите папку с фотографиями для начала работы")
        self.st_lbl.setStyleSheet(_lbl_style(12, C["text2"]))
        row.addWidget(self.st_lbl)
        row.addStretch()
        return f

    def _on_eye_toggled(self, on: bool):
        self.inp_token.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password)
        color = C["blue"] if on else C["text2"]
        self.btn_eye.setIcon(_make_eye_icon(color, closed=not on))

    def _status(self, text, color=None):
        self.st_lbl.setText(text)
        c = color or C["text3"]
        self.st_dot.setStyleSheet(
            f"color:{c};font-size:7px;background:transparent;border:none;"
        )

    def _log(self, level: str, message: str):
        self._log_dialog.append(level, message)

    def _mapping_file_for(self, folder: str = "") -> str:
        app_dir = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(app_dir, "mapping.json")

    def _set_uploading_mode(self, uploading: bool):
        folder_ok = bool(self.inp_folder.text().strip())
        for w in self._lockable + self._lockable_spd:
            w.setEnabled(not uploading and folder_ok)
        self.inp_folder.setEnabled(not uploading)
        self.btn_start.setEnabled(not uploading)
        self.btn_cancel.setEnabled(uploading)

    def _refresh_lock(self):
        if self.worker is not None:
            return
        ok = bool(self.inp_folder.text().strip())
        for w in self._lockable + self._lockable_spd:
            w.setEnabled(ok)
        self.btn_start.setEnabled(ok)
        self.btn_cancel.setEnabled(False)
        if not ok:
            self._status("Выберите папку с фотографиями для начала работы", C["text3"])
        else:
            self._status("Готов к загрузке", C["green"])

    def eventFilter(self, obj, event):
        if (event.type() == QEvent.MouseButtonPress
                and not self.inp_folder.text().strip()
                and obj in (self._lockable + self._lockable_spd + [self.btn_start])):
            self._status(
                "⚠  Выберите папку с фотографиями, чтобы разблокировать настройки",
                C["yellow"],
            )
            self._flash(self.inp_folder, C["yellow"])
            return True
        return super().eventFilter(obj, event)

    def _flash(self, widget: QLineEdit, color: str):
        widget.setStyleSheet(_css_input(color))
        QTimer.singleShot(700, lambda: widget.setStyleSheet(_css_input()))

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, "Выберите папку с фотографиями")
        if d:
            self.inp_folder.setText(d)

    def _on_folder_changed(self, path: str):
        self._refresh_lock()
        if not path.strip():
            self._mapping_banner.hide_info()
            self._disk_badge.clear()
            return

        name = path.replace("\\", "/").split("/")[-1] or path
        self._status(f"Папка выбрана: {name}", C["blue"])
        self._log("info", f"Выбрана папка: {path}")

        mapping_file = self._mapping_file_for(path)
        info = uploader_service.read_mapping_info(mapping_file)

        if info and info["total_files"] > 0:
            self._mapping_banner.show_info(
                uploaded=info["uploaded_count"],
                total=info["total_files"],
                folder=info["yandex_folder"],
                uploaded_at=info["uploaded_at"],
                mapping_path=mapping_file,
            )
            self.progress.set_progress(
                info["uploaded_count"], info["total_files"], 0
            )

            remaining = max(0, info["total_files"] - info["uploaded_count"])
            self._log(
                "info",
                f"Найден маппинг: загружено {info['uploaded_count']}/{info['total_files']}"
                + (f", осталось {remaining}" if remaining else " — всё готово")
                + f" | диск: '{info['yandex_folder']}'"
                + f" | дата: {info['uploaded_at']}"
            )
            self._log("debug", f"Маппинг: {mapping_file}")

            if info["yandex_folder"] and self.inp_disk.text().strip() in ("", "clock_images"):
                self._filling_disk_from_mapping = True
                self.inp_disk.setText(info["yandex_folder"])
                self._filling_disk_from_mapping = False
        else:
            self._mapping_banner.hide_info()
            self.progress.reset()
            self._log("info", f"Маппинг не найден: {mapping_file}")

        self._schedule_live_folder_check()

    def _refresh_mapping_banner(self):
        folder = self.inp_folder.text().strip()
        if not folder:
            return
        mapping_file = self._mapping_file_for(folder)
        info = uploader_service.read_mapping_info(mapping_file)
        if info and info["total_files"] > 0:
            self._mapping_banner.show_info(
                uploaded=info["uploaded_count"],
                total=info["total_files"],
                folder=info["yandex_folder"],
                uploaded_at=info["uploaded_at"],
                mapping_path=mapping_file,
            )
        else:
            self._mapping_banner.hide_info()

    def _reset_mapping(self):
        folder = self.inp_folder.text().strip()
        if not folder:
            return
        mapping_file = self._mapping_file_for(folder)
        if not os.path.exists(mapping_file):
            self._mapping_banner.hide_info()
            return

        reply = QMessageBox.question(
            self,
            "Сбросить маппинг?",
            f"Файл будет удалён:\n{mapping_file}\n\n"
            "Все файлы будут загружены заново, даже если они уже есть на Яндекс Диске.\n\n"
            "Продолжить?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply == QMessageBox.Yes:
            try:
                os.remove(mapping_file)
                self._mapping_banner.hide_info()
                self.progress.reset()
                self._log("warn", f"Маппинг удалён: {mapping_file}")
                self._status("Маппинг сброшен — загрузка начнётся с нуля", C["yellow"])
            except OSError as e:
                self._log("error", f"Не удалось удалить маппинг: {e}")

    def _on_disk_folder_changed(self, _text: str):
        if self._filling_disk_from_mapping:
            return
        self._disk_badge.clear()
        self._schedule_live_folder_check()

    def _on_token_input_changed(self, _text: str):
        self._disk_badge.clear()
        self._schedule_live_folder_check()

    def _schedule_live_folder_check(self):
        token  = self.inp_token.text().strip()
        folder = self.inp_disk.text().strip()
        if token and folder:
            self._live_timer.start(800)
        else:
            self._disk_badge.clear()

    def _trigger_live_folder_check(self):
        token  = self.inp_token.text().strip()
        folder = self.inp_disk.text().strip()
        if not token or not folder:
            self._disk_badge.clear()
            return

        if self._live_checker is not None:
            self._live_checker.cancel()
            self._live_checker = None

        self._disk_badge.set_state("checking")
        checker = FolderCheckWorker(folder, token, self)
        checker.result.connect(self._on_live_folder_result)
        self._live_checker = checker
        checker.start()

    def _on_live_folder_result(self, state: str):
        folder_name = self.inp_disk.text().strip()
        if state == "exists":
            self._disk_badge.set_state("exists")
            self._log("debug", f"Папка '{folder_name}' существует на Яндекс Диске")
        elif state == "not_exists":
            self._disk_badge.set_state("new")
            self._log("debug", f"Папка '{folder_name}' будет создана при загрузке")
        else:
            self._disk_badge.set_state("error")
            self._log("debug", f"Не удалось проверить папку '{folder_name}'")

    def _on_speed(self, v):
        if v <= 4:
            lbl, col = f"{v} потоков", C["text2"];     self.lbl_warn.hide()
        elif v <= 15:
            lbl, col = f"{v} потоков  ✓", C["green"];  self.lbl_warn.hide()
        elif v <= 25:
            lbl, col = f"{v} потоков  ⚠", C["yellow"]; self.lbl_warn.show()
        else:
            lbl, col = f"{v} потоков  ⛔", C["red"];    self.lbl_warn.show()
        self.lbl_speed.setText(lbl)
        self.lbl_speed.setStyleSheet(_lbl_style(12, col, bold=True))

    # ─────────────────────────────────────────────────────────────
    #  START
    # ─────────────────────────────────────────────────────────────

    def _start(self):
        folder   = self.inp_folder.text().strip()
        token    = self.inp_token.text().strip()
        disk_dir = self.inp_disk.text().strip() or "clock_images"

        if not folder:
            self._status("⚠  Выберите папку с фотографиями", C["yellow"])
            self._flash(self.inp_folder, C["yellow"])
            return

        if not os.path.isdir(folder):
            self._status("⚠  Указанная папка не существует", C["red"])
            self._flash(self.inp_folder, C["red"])
            self._log("error", f"Папка не найдена: {folder}")
            return

        images = [f for f in os.listdir(folder)
                  if f.lower().endswith((".jpg", ".jpeg", ".png"))]
        if not images:
            self._status("⚠  В папке нет изображений (jpg/jpeg/png)", C["yellow"])
            self._log("warn", f"В папке нет изображений: {folder}")
            return

        if not token:
            self._status("⚠  Укажите OAuth-токен Яндекса", C["red"])
            self._flash(self.inp_token, C["red"])
            self._log("error", "Не указан OAuth-токен")
            return

        self._live_timer.stop()
        if self._live_checker is not None:
            self._live_checker.cancel()
            self._live_checker = None

        self._status("🔄  Проверка токена…", C["blue"])
        self.btn_start.setEnabled(False)
        self._log("info", "Проверка OAuth-токена…")

        self._token_checker = TokenCheckWorker(token, self)
        self._token_checker.result.connect(
            lambda ok: self._on_token_checked(ok, folder, token, disk_dir)
        )
        self._token_checker.start()

    def _on_token_checked(self, ok: bool, folder: str, token: str, disk_dir: str):
        if not ok:
            self._status("⚠  Токен неверен или недействителен", C["red"])
            self._flash(self.inp_token, C["red"])
            self._log("error", "OAuth-токен неверен или истёк")
            self.btn_start.setEnabled(True)
            return

        self._log("success", "Токен валиден ✓")
        self._status("🔄  Проверка папки на Яндекс Диске…", C["blue"])

        self._disk_badge.set_state("checking")
        self._folder_checker = FolderCheckWorker(disk_dir, token, self)
        self._folder_checker.result.connect(
            lambda state: self._on_folder_checked(state, folder, token, disk_dir)
        )
        self._folder_checker.start()

    def _on_folder_checked(self, state: str, folder: str, token: str, disk_dir: str):
        if state == "exists":
            self._disk_badge.set_state("exists")
            self._log("info", f"Папка '{disk_dir}' уже существует на Яндекс Диске")
        elif state == "not_exists":
            self._disk_badge.set_state("new")
            self._log("info", f"Папка '{disk_dir}' не найдена — будет создана")
        else:
            self._disk_badge.set_state("error")
            self._log("warn", f"Не удалось проверить '{disk_dir}' — попробуем создать")

        self._launch_upload(folder, token, disk_dir)

    def _launch_upload(self, folder: str, token: str, disk_dir: str):
        mapping_file = self._mapping_file_for(folder)
        max_workers  = self.slider.value()

        self._log("info",
                  f"Запуск загрузки | потоков: {max_workers} | "
                  f"папка на диске: {disk_dir} | маппинг: {mapping_file}")

        info = uploader_service.read_mapping_info(mapping_file)
        if info and info["total_files"] > 0:
            self.progress.set_progress(info["uploaded_count"], info["total_files"], 0)
        else:
            self.progress.reset()

        self.progress.set_active(True)
        self._set_uploading_mode(True)
        self._status("🔄  Загрузка в процессе…", C["blue"])

        self.worker = UploadWorker(
            input_dir=folder, token=token, yandex_dir=disk_dir,
            mapping_file=mapping_file, max_workers=max_workers, parent=self,
        )
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_ok.connect(self._on_finished)
        self.worker.failed.connect(self._on_failed)
        self.worker.log_entry.connect(self._log)
        self.worker.start()

    def _cancel(self):
        if not self.worker:
            return
        self.worker.request_cancel()
        self._status("⏹  Отмена загрузки…", C["red"])
        self._log("warn", "Запрос на отмену — ждём завершения текущих потоков…")
        self.btn_cancel.setEnabled(False)

    def _on_progress(self, done, total, errors):
        self.progress.set_progress(done, total, errors)

    def _on_finished(self, done, total, errors):
        self.progress.set_active(False)
        self.progress.set_progress(done, total, errors)
        self._set_uploading_mode(False)

        was_cancelled = self.worker.cancel_event.is_set()
        self.worker = None

        self._refresh_mapping_banner()

        if was_cancelled:
            self._status(f"⏹  Загрузка отменена — сохранено {done}/{total}", C["yellow"])
            self._log("warn", f"Загрузка отменена. Загружено: {done}/{total}")
        else:
            self._status("✅  Загрузка завершена!", C["green"])
            self._log("success", f"Всё готово: {done}/{total}, ошибок: {errors}")
            CompletionDialog(done, total, errors, self).exec_()

    def _on_failed(self, message):
        self.progress.set_active(False)
        self._set_uploading_mode(False)
        self.worker = None
        self._status("⚠  Критическая ошибка загрузки", C["red"])
        self._log("error", f"Критическая ошибка: {message}")
        self._refresh_mapping_banner()
        QMessageBox.critical(
            self, "Ошибка загрузки",
            f"Произошла непредвиденная ошибка:\n\n{message}\n\n"
            "Частично загруженные файлы сохранены в маппинг.\n"
            "Повторный запуск продолжит с места остановки.",
        )

    def closeEvent(self, event):
        self._live_timer.stop()
        if self._live_checker is not None:
            self._live_checker.cancel()
            self._live_checker = None
        if self.worker is not None:
            self._log("warn", "Окно закрывается — отменяем загрузку…")
            self.worker.request_cancel()
            self.worker.wait(5000)
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont(FONT, 10))
    win = UploaderWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
