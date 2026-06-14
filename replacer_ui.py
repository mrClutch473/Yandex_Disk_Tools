import sys
import os
import threading
from datetime import datetime

import replacer_service

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QSlider, QFileDialog,
    QDialog, QTextEdit, QFrame, QSizePolicy, QGraphicsOpacityEffect,
    QMessageBox, QScrollArea,
)
from PyQt5.QtCore import (
    Qt, QPropertyAnimation, QEasingCurve, QTimer, QEvent, QThread, pyqtSignal,
)
from PyQt5.QtGui import (
    QPainter, QBrush, QColor, QFont, QPainterPath,
    QLinearGradient, QFontMetrics, QPen,
)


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
    "teal":     "#2DD4BF",
    "teal_d":   "#0A2E2B",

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
        p.setBrush(QColor("#0A2E2B"))
        bg = QPainterPath()
        bg.addRoundedRect(0.0, 0.0, float(s), float(s), r, r)
        p.drawPath(bg)

        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(C["teal"]), 1.5))
        border = QPainterPath()
        border.addRoundedRect(0.75, 0.75, float(s) - 1.5, float(s) - 1.5, r - 0.5, r - 0.5)
        p.drawPath(border)

        pen = QPen(QColor(C["teal"]), 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.drawLine(13, 9, 13, 31)
        p.drawLine(13, 9, 22, 9)
        p.drawLine(22, 9, 24, 12)
        p.drawLine(24, 12, 22, 19)
        p.drawLine(22, 19, 13, 19)
        p.drawLine(17, 19, 25, 31)
        p.end()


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


class TwoPhaseProgressBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._phase      = "idle"
        self._p1_done    = 0;  self._p1_total   = 0;  self._p1_errors  = 0
        self._p2_done    = 0;  self._p2_total   = 0;  self._p2_skipped = 0
        self._shimmer    = 0.0
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def reset(self):
        self._phase = "idle"
        self._p1_done = self._p1_total = self._p1_errors = 0
        self._p2_done = self._p2_total = self._p2_skipped = 0
        self._shimmer = 0.0
        self._timer.stop()
        self.update()

    def start_phase1(self, total: int):
        self._phase    = "phase1"
        self._p1_total = total
        self._p1_done  = self._p1_errors = 0
        self._timer.start(20)
        self.update()

    def set_phase1_progress(self, done: int, total: int, errors: int):
        self._p1_done = done; self._p1_total = total; self._p1_errors = errors
        self.update()

    def finish_phase1(self, done: int, total: int, errors: int):
        self._phase = "phase1_done"
        self._p1_done = done; self._p1_total = total; self._p1_errors = errors
        self._timer.stop()
        self.update()

    def start_phase2(self, total: int):
        self._phase    = "phase2"
        self._p2_total = total
        self._p2_done  = self._p2_skipped = 0
        self._timer.start(20)
        self.update()

    def set_phase2_progress(self, done: int, total: int, skipped: int):
        self._p2_done = done; self._p2_total = total; self._p2_skipped = skipped
        self.update()

    def finish(self, p2_done: int, p2_total: int, p2_skipped: int):
        self._phase      = "done"
        self._p2_done    = p2_done
        self._p2_total   = p2_total
        self._p2_skipped = p2_skipped
        self._timer.stop()
        self.update()

    def _tick(self):
        self._shimmer = (self._shimmer + 0.010) % 1.25
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        if   self._phase == "idle":                       self._draw_idle(p, w)
        elif self._phase in ("phase1", "phase1_done"):    self._draw_phase1(p, w)
        elif self._phase == "phase2":                     self._draw_phase2(p, w)
        elif self._phase == "done":                       self._draw_done(p, w)
        p.end()

    def _draw_idle(self, p, w):
        h = self.height()
        p.setFont(QFont(FONT, 28, QFont.Bold))
        p.setPen(QColor(C["text3"]))
        p.drawText(0, 0, w, 44, Qt.AlignCenter, "—  /  —")

        p.setFont(QFont(FONT, 11))
        p.setPen(QColor(C["text3"]))
        p.drawText(0, 44, w, 18, Qt.AlignCenter, "ссылок · ячеек")

        bar_y = h // 2 + 10
        bar_h = 20
        rad   = 10.0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["input"]))
        trk = QPainterPath()
        trk.addRoundedRect(0.0, float(bar_y), float(w), float(bar_h), rad, rad)
        p.drawPath(trk)

        dash = QPen(QColor(C["border2"])); dash.setWidth(2)
        dash.setStyle(Qt.DashLine); dash.setDashPattern([3, 3])
        p.setPen(dash); p.setBrush(Qt.NoBrush)
        ol = QPainterPath()
        ol.addRoundedRect(1.0, float(bar_y)+1, float(w)-2, float(bar_h)-2, rad, rad)
        p.drawPath(ol)

        p.setFont(QFont(FONT, 11)); p.setPen(QColor(C["text3"]))
        p.drawText(0, bar_y, w, bar_h, Qt.AlignCenter, "Ожидание запуска")

        self._draw_badges(p, w, bar_y + bar_h + 12, ph1=False, ph2=False)

    def _draw_phase1(self, p, w):
        h       = self.height()
        done    = self._p1_done;   total  = self._p1_total; errors = self._p1_errors
        pct     = (done / total)   if total > 0 else 0.0
        is_done = self._phase == "phase1_done"

        big_f  = QFont(FONT, 28, QFont.Bold)
        dim_f  = QFont(FONT, 18)
        unit_f = QFont(FONT, 11)

        done_str  = str(done)   if total > 0 else "—"
        total_str = f" / {total}" if total > 0 else ""
        unit_str  = "ссылок получено"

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

        bar_h = 20; bar_y = h // 2 - 10; rad = 10.0

        p.setPen(Qt.NoPen); p.setBrush(QColor(C["input"]))
        trk = QPainterPath()
        trk.addRoundedRect(0.0, float(bar_y), float(w), float(bar_h), rad, rad)
        p.drawPath(trk)

        if pct > 0:
            fw = max(bar_h, int(w * pct))
            if is_done:
                clr1, clr2 = QColor(C["green"]), QColor(C["teal"])
            else:
                clr1, clr2 = QColor("#1050EE"), QColor(C["blue"])
            grad = QLinearGradient(0, 0, fw, 0)
            grad.setColorAt(0.0, clr1); grad.setColorAt(1.0, clr2)
            p.setBrush(QBrush(grad))
            fill = QPainterPath()
            fill.addRoundedRect(0.0, float(bar_y), float(fw), float(bar_h), rad, rad)
            p.drawPath(fill)
            if not is_done:
                sx2 = self._shimmer * (fw + 100) - 100
                sg  = QLinearGradient(sx2, 0, sx2 + 90, 0)
                sg.setColorAt(0.0, QColor(255, 255, 255, 0))
                sg.setColorAt(0.5, QColor(255, 255, 255, 55))
                sg.setColorAt(1.0, QColor(255, 255, 255, 0))
                p.setBrush(QBrush(sg)); p.drawPath(fill)

        if total > 0:
            p.setFont(QFont(FONT, 11, QFont.Bold)); p.setPen(QColor(C["text"]))
            p.drawText(0, bar_y, w, bar_h, Qt.AlignCenter, f"{int(pct * 100)}%")
        else:
            p.setFont(QFont(FONT, 11)); p.setPen(QColor(C["text2"]))
            p.drawText(0, bar_y, w, bar_h, Qt.AlignCenter, "Подготовка…")

        st_y = bar_y + bar_h + 8
        p.setFont(QFont(FONT, 11))
        if total > 0:
            p.setPen(QColor(C["text2"]))
            p.drawText(0, st_y, w // 2, 18, Qt.AlignLeft, f"Осталось: {max(0, total - done)}")
            if errors > 0:
                p.setPen(QColor(C["yellow"]))
                p.drawText(w // 2, st_y, w // 2, 18, Qt.AlignRight, f"⚠  Ошибок: {errors}")
            elif is_done:
                p.setPen(QColor(C["green"]))
                p.drawText(w // 2, st_y, w // 2, 18, Qt.AlignRight, "✓ Этап 1 завершён")
            else:
                p.setPen(QColor(C["green"]))
                p.drawText(w // 2, st_y, w // 2, 18, Qt.AlignRight, "✓  Без ошибок")

        self._draw_badges(p, w, st_y + 26,
                          ph1=True, ph2=False,
                          ph1_done=is_done)

    def _draw_phase2(self, p, w):
        cursor = 6

        p1_pct = (self._p1_done / self._p1_total) if self._p1_total > 0 else 1.0
        mini_h = 6; mini_r = 3.0
        p.setPen(Qt.NoPen); p.setBrush(QColor(C["input"]))
        trk1 = QPainterPath()
        trk1.addRoundedRect(0.0, float(cursor), float(w), float(mini_h), mini_r, mini_r)
        p.drawPath(trk1)
        fw1 = max(mini_h, int(w * p1_pct))
        g1  = QLinearGradient(0, 0, fw1, 0)
        g1.setColorAt(0.0, QColor(C["green"])); g1.setColorAt(1.0, QColor(C["teal"]))
        p.setBrush(QBrush(g1))
        fl1 = QPainterPath()
        fl1.addRoundedRect(0.0, float(cursor), float(fw1), float(mini_h), mini_r, mini_r)
        p.drawPath(fl1)
        cursor += mini_h + 4

        lbl_h = 18
        p.setFont(QFont(FONT, 10)); p.setPen(QColor(C["green"]))
        p1_lbl = (
            f"Этап 1 завершён — {self._p1_done}/{self._p1_total} ссылок"
            + (f", ошибок: {self._p1_errors}" if self._p1_errors else "  ✓ без ошибок")
        )
        p.drawText(0, cursor, w, lbl_h, Qt.AlignLeft | Qt.AlignVCenter, p1_lbl)
        cursor += lbl_h + 10

        done = self._p2_done; total = self._p2_total
        pct  = (done / total) if total > 0 else 0.0

        big_f  = QFont(FONT, 26, QFont.Bold)
        dim_f  = QFont(FONT, 16)
        unit_f = QFont(FONT, 11)

        done_str  = str(done)       if total > 0 else "—"
        total_str = f" / {total}"   if total > 0 else ""
        unit_str  = "ячеек заменено"

        fm_big  = QFontMetrics(big_f); fm_dim = QFontMetrics(dim_f); fm_unit = QFontMetrics(unit_f)
        done_pw = fm_big.horizontalAdvance(done_str)
        tot_pw  = fm_dim.horizontalAdvance(total_str)
        cnt_x   = (w - done_pw - tot_pw) // 2

        big_h   = fm_big.ascent()
        counter_base = cursor + big_h + 2

        p.setFont(big_f); p.setPen(QColor(C["text"]))
        p.drawText(cnt_x, counter_base, done_str)
        p.setFont(dim_f); p.setPen(QColor(C["text2"]))
        dim_off = fm_big.ascent() - fm_dim.ascent()
        p.drawText(cnt_x + done_pw, counter_base - dim_off // 2, total_str)

        cursor = counter_base + 4
        p.setFont(unit_f); p.setPen(QColor(C["text3"]))
        p.drawText((w - fm_unit.horizontalAdvance(unit_str)) // 2, cursor + fm_unit.ascent(), unit_str)
        cursor += fm_unit.height() + 10

        bar_h = 20; rad = 10.0
        p.setPen(Qt.NoPen); p.setBrush(QColor(C["input"]))
        trk = QPainterPath()
        trk.addRoundedRect(0.0, float(cursor), float(w), float(bar_h), rad, rad)
        p.drawPath(trk)

        if pct > 0:
            fw = max(bar_h, int(w * pct))
            grad = QLinearGradient(0, 0, fw, 0)
            grad.setColorAt(0.0,  QColor("#1050EE"))
            grad.setColorAt(0.45, QColor(C["blue"]))
            grad.setColorAt(1.0,  QColor(C["purple"]))
            p.setBrush(QBrush(grad))
            fill = QPainterPath()
            fill.addRoundedRect(0.0, float(cursor), float(fw), float(bar_h), rad, rad)
            p.drawPath(fill)
            sx2 = self._shimmer * (fw + 100) - 100
            sg  = QLinearGradient(sx2, 0, sx2 + 90, 0)
            sg.setColorAt(0.0, QColor(255, 255, 255, 0))
            sg.setColorAt(0.5, QColor(255, 255, 255, 55))
            sg.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setBrush(QBrush(sg)); p.drawPath(fill)

        p.setFont(QFont(FONT, 11, QFont.Bold)); p.setPen(QColor(C["text"]))
        label = f"{int(pct * 100)}%" if total > 0 else "Подготовка…"
        p.drawText(0, cursor, w, bar_h, Qt.AlignCenter, label)
        cursor += bar_h + 8

        st_h = 18
        p.setFont(QFont(FONT, 11))
        if total > 0:
            p.setPen(QColor(C["text2"]))
            p.drawText(0, cursor, w // 2, st_h, Qt.AlignLeft, f"Осталось: {max(0, total - done)}")
            if self._p2_skipped > 0:
                p.setPen(QColor(C["yellow"]))
                p.drawText(w // 2, cursor, w // 2, st_h, Qt.AlignRight, f"⚠  Пропущено: {self._p2_skipped}")
            else:
                p.setPen(QColor(C["green"]))
                p.drawText(w // 2, cursor, w // 2, st_h, Qt.AlignRight, "✓  Без пропусков")
        cursor += st_h + 8

        self._draw_badges(p, w, cursor, ph1=True, ph2=True, ph1_done=True, ph2_done=False)

    def _draw_done(self, p, w):
        p.setFont(QFont(FONT, 28)); p.setPen(QColor(C["green"]))
        p.drawText(0, 0, w, 44, Qt.AlignCenter, "✅  Готово!")

        p.setFont(QFont(FONT, 12)); p.setPen(QColor(C["text2"]))
        p1_str = f"Этап 1: {self._p1_done}/{self._p1_total} ссылок"
        if self._p1_errors: p1_str += f", ошибок: {self._p1_errors}"
        p.drawText(0, 50, w, 20, Qt.AlignCenter, p1_str)

        p2_str = f"Этап 2: заменено {self._p2_done}/{self._p2_total} ячеек"
        if self._p2_skipped: p2_str += f", пропущено: {self._p2_skipped}"
        p.drawText(0, 72, w, 20, Qt.AlignCenter, p2_str)

        for i, (done, total) in enumerate(
            [(self._p1_done, self._p1_total), (self._p2_done, self._p2_total)]
        ):
            by = 100 + i * 36; bh = 16; rr = 8.0
            pct = (done / total) if total > 0 else 1.0
            p.setPen(Qt.NoPen); p.setBrush(QColor(C["input"]))
            trk = QPainterPath()
            trk.addRoundedRect(0.0, float(by), float(w), float(bh), rr, rr)
            p.drawPath(trk)
            fw = max(bh, int(w * pct))
            grad = QLinearGradient(0, 0, fw, 0)
            grad.setColorAt(0.0, QColor(C["green"])); grad.setColorAt(1.0, QColor(C["teal"]))
            p.setBrush(QBrush(grad))
            fl = QPainterPath()
            fl.addRoundedRect(0.0, float(by), float(fw), float(bh), rr, rr)
            p.drawPath(fl)
            p.setFont(QFont(FONT, 9, QFont.Bold)); p.setPen(QColor(C["text"]))
            lbl = f"Этап {i+1}: 100%" if pct >= 1.0 else f"Этап {i+1}: {int(pct*100)}%"
            p.drawText(0, by, w, bh, Qt.AlignCenter, lbl)

        self._draw_badges(p, w, 175, ph1=True, ph2=True, ph1_done=True, ph2_done=True)

    def _draw_badges(self, p, w, y,
                     ph1=False, ph2=False, ph1_done=False, ph2_done=False):
        badge_w = (w - 12) // 2; badge_h = 24; rad = 6.0
        items = [
            ("Этап 1  •  Ссылки", ph1, ph1_done),
            ("Этап 2  •  Excel",  ph2, ph2_done),
        ]
        for i, (label, active, done) in enumerate(items):
            bx = i * (badge_w + 12)
            if done:
                bg_c = QColor(C["green_d"]); brd_c = QColor(C["green"])
                txt_c = QColor(C["green"]);  prefix = "✓  "
            elif active:
                bg_c = QColor(C["blue_d"]); brd_c = QColor(C["blue"])
                txt_c = QColor(C["blue"]);  prefix = "⏳  "
            else:
                bg_c = QColor(C["input"]); brd_c = QColor(C["border"])
                txt_c = QColor(C["text3"]); prefix = "○  "
            p.setPen(Qt.NoPen); p.setBrush(bg_c)
            rr = QPainterPath()
            rr.addRoundedRect(float(bx), float(y), float(badge_w), float(badge_h), rad, rad)
            p.drawPath(rr)
            p.setPen(QPen(brd_c, 1)); p.setBrush(Qt.NoBrush)
            bp = QPainterPath()
            bp.addRoundedRect(float(bx)+0.5, float(y)+0.5,
                              float(badge_w)-1, float(badge_h)-1, rad, rad)
            p.drawPath(bp)
            p.setFont(QFont(FONT, 10, QFont.Bold if (active or done) else QFont.Normal))
            p.setPen(txt_c)
            p.drawText(bx, y, badge_w, badge_h, Qt.AlignCenter, prefix + label)


class TempMappingBanner(QFrame):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._mode = "partial"
        self.hide()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(6)

        top = QHBoxLayout(); top.setSpacing(8)
        self._ico   = QLabel(); self._ico.setFixedWidth(20)
        self._ico.setStyleSheet("background:transparent; border:none; font-size:15px;")
        top.addWidget(self._ico)

        self._title = QLabel()
        top.addWidget(self._title, 1)

        self._btn_reset = QPushButton("Сбросить кэш")
        self._btn_reset.setFixedHeight(28)
        top.addWidget(self._btn_reset)
        outer.addLayout(top)

        self._detail = QLabel()
        self._detail.setWordWrap(True)
        outer.addWidget(self._detail)

    def _apply(self, mode: str):
        self._mode = mode
        if mode == "complete":
            bg, border = C["green_d"], C["green"]
            tc = C["green"]; btn_c = C["red"]; btn_hover = "rgba(255,71,87,0.15)"
        else:
            bg, border = C["yellow_d"], C["yellow"]
            tc = C["yellow"]; btn_c = C["yellow"]; btn_hover = "rgba(255,179,71,0.15)"

        self.setStyleSheet(f"QFrame {{ background:{bg}; border:1px solid {border}; border-radius:10px; }}")
        self._ico.setStyleSheet(f"color:{tc}; background:transparent; border:none; font-size:15px;")
        self._title.setStyleSheet(_lbl_style(13, tc, bold=True))
        self._detail.setStyleSheet(_lbl_style(12, C["text"]))
        self._btn_reset.setStyleSheet(f"""
            QPushButton {{
                background:transparent; color:{btn_c};
                border:1px solid {btn_c}; border-radius:6px;
                font-size:11px; font-weight:600; padding:0 10px;
            }}
            QPushButton:hover {{ background:{btn_hover}; }}
        """)

    def show_info(self, count: int, total: int, created_at: str):
        if total > 0 and count >= total:
            self._apply("complete")
            self._ico.setText("✅")
            self._title.setText(f"Кэш прямых ссылок найден — Этап 1 будет пропущен")
            self._detail.setText(
                f"Уже получено {count}/{total} прямых ссылок · {created_at}\n"
                f"Запуск сразу перейдёт к Этапу 2. Сбросьте кэш, чтобы получить ссылки заново."
            )
        else:
            self._apply("partial")
            self._ico.setText("⏳")
            self._title.setText(f"Частичный кэш — Этап 1 продолжится с {count + 1}-й ссылки")
            remaining = max(0, total - count) if total > 0 else "?"
            self._detail.setText(
                f"Кэш: {count}/{total} ссылок · осталось: {remaining} · {created_at}\n"
                f"Прогресс будет продолжен с места остановки."
            )
        self.show()

    def hide_info(self):
        self.hide()

    @property
    def reset_button(self) -> QPushButton:
        return self._btn_reset


class LogDialog(QDialog):
    _append_signal = pyqtSignal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Журнал замены ссылок")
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
        ly = QVBoxLayout(self); ly.setContentsMargins(16, 16, 16, 16); ly.setSpacing(10)

        hdr = QHBoxLayout()
        lbl = QLabel("📋  Журнал операций")
        lbl.setStyleSheet(_lbl_style(14, bold=True))
        hdr.addWidget(lbl); hdr.addStretch()
        for level, color in [("INFO", C["text2"]), ("OK", C["green"]),
                              ("WARN", C["yellow"]), ("ERR", C["red"]), ("DBG", C["text3"])]:
            tag = QLabel(f"● {level}")
            tag.setStyleSheet(f"color:{color}; font-size:11px; background:transparent; border:none;")
            hdr.addWidget(tag); hdr.addSpacing(6)
        clr = QPushButton("Очистить"); clr.setStyleSheet(_css_btn(small=True))
        clr.clicked.connect(lambda: self.log.clear()); hdr.addWidget(clr)
        ly.addLayout(hdr)

        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"border:none; border-top:1px solid {C['border']}; background:transparent;")
        ly.addWidget(sep)

        self.log = QTextEdit(); self.log.setReadOnly(True)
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

    def append(self, level: str, message: str):
        self._append_signal.emit(level, message)

    def _do_append(self, level: str, message: str):
        color  = LOG_COLORS.get(level, C["text2"])
        prefix = LOG_PREFIXES.get(level, "     ")
        ts     = datetime.now().strftime("%H:%M:%S")
        line   = (
            f'<span style="color:{C["text3"]};font-family:Consolas,monospace">{ts}</span>'
            f'<span style="color:{color};font-family:Consolas,monospace">'
            f' {prefix} {message}</span>'
        )
        self.log.append(line)
        sb = self.log.verticalScrollBar(); sb.setValue(sb.maximum())


class CompletionDialog(QDialog):
    def __init__(self, links_done, links_total, links_errors,
                 excel_replaced, excel_total, excel_skipped, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Готово!")
        self.setFixedSize(400, 330)
        self.setWindowFlags(self.windowFlags() | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)

        outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0)
        inner = QFrame()
        inner.setStyleSheet(f"QFrame {{ background:{C['card']}; border:1px solid {C['border2']}; border-radius:16px; }}")
        outer.addWidget(inner)

        ly = QVBoxLayout(inner); ly.setContentsMargins(32, 28, 32, 28); ly.setSpacing(6)

        ico = QLabel("✅"); ico.setAlignment(Qt.AlignCenter)
        ico.setStyleSheet("font-size:40px; background:transparent; border:none;")
        ly.addWidget(ico)

        t1 = QLabel("Замена ссылок завершена!")
        t1.setAlignment(Qt.AlignCenter); t1.setStyleSheet(_lbl_style(16, bold=True))
        ly.addWidget(t1); ly.addSpacing(4)

        sep1 = QFrame(); sep1.setFrameShape(QFrame.HLine)
        sep1.setStyleSheet(f"border:none; border-top:1px solid {C['border']}; background:transparent;")
        ly.addWidget(sep1)
        h1 = QLabel("Этап 1 — прямые ссылки"); h1.setStyleSheet(_lbl_style(11, C["text3"]))
        ly.addWidget(h1)
        e1_color = C["yellow"] if links_errors else C["green"]
        t2 = QLabel(
            f"✓  Получено: {links_done}  /  Всего: {links_total}"
            + (f"   ⚠  Ошибок: {links_errors}" if links_errors else "   ✓  Без ошибок")
        )
        t2.setStyleSheet(_lbl_style(12, e1_color)); ly.addWidget(t2)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.HLine)
        sep2.setStyleSheet(f"border:none; border-top:1px solid {C['border']}; background:transparent;")
        ly.addWidget(sep2)
        h2 = QLabel("Этап 2 — замена в Excel"); h2.setStyleSheet(_lbl_style(11, C["text3"]))
        ly.addWidget(h2)
        e2_color = C["yellow"] if excel_skipped else C["green"]
        t3 = QLabel(
            f"✓  Заменено: {excel_replaced}  /  Всего: {excel_total}"
            + (f"   ⚠  Пропущено: {excel_skipped}" if excel_skipped else "   ✓  Без пропусков")
        )
        t3.setStyleSheet(_lbl_style(12, e2_color)); ly.addWidget(t3)

        ly.addStretch()
        ok = QPushButton("Отлично! 🎉"); ok.setFixedHeight(42)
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
        ok.clicked.connect(self.accept); ly.addWidget(ok)

        eff = QGraphicsOpacityEffect(self); self.setGraphicsEffect(eff)
        self._anim = QPropertyAnimation(eff, b"opacity")
        self._anim.setDuration(350); self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0); self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.start()


class ReplaceWorker(QThread):
    phase1_started  = pyqtSignal(int)
    phase1_progress = pyqtSignal(int, int, int)
    phase1_done     = pyqtSignal(int, int, int)
    phase2_started  = pyqtSignal(int)
    phase2_progress = pyqtSignal(int, int, int)
    phase2_done     = pyqtSignal(int, int, int)
    failed          = pyqtSignal(str)
    log_entry       = pyqtSignal(str, str)

    def __init__(self, xlsx_file: str, mapping_file: str,
                 temp_mapping_file: str, max_workers: int, parent=None):
        super().__init__(parent)
        self.xlsx_file         = xlsx_file
        self.mapping_file      = mapping_file
        self.temp_mapping_file = temp_mapping_file
        self.max_workers       = max_workers
        self.cancel_event      = threading.Event()

        self._ph1_started = False
        self._ph1_emitted = False
        self._p1_done     = 0
        self._p1_total    = 0
        self._p1_errors   = 0

    def request_cancel(self):
        self.cancel_event.set()

    def run(self):
        def _progress_cb(phase: str, done: int, total: int, errors: int):
            if phase == "links":
                if not self._ph1_started:
                    self._ph1_started = True
                    self.phase1_started.emit(total)
                self._p1_done   = done
                self._p1_total  = total
                self._p1_errors = errors
                self.phase1_progress.emit(done, total, errors)

            elif phase == "excel":
                if not self._ph1_emitted:
                    self._ph1_emitted = True
                    if not self._ph1_started:
                        self._ph1_started = True
                        self.phase1_started.emit(self._p1_total)
                    self.phase1_done.emit(self._p1_done, self._p1_total, self._p1_errors)
                    self.phase2_started.emit(total)
                self.phase2_progress.emit(done, total, errors)

        def _log_cb(level: str, msg: str):
            self.log_entry.emit(level, msg)

        try:
            result = replacer_service.replace_all(
                mapping_file      = self.mapping_file,
                temp_mapping_file = self.temp_mapping_file,
                xlsx_file         = self.xlsx_file,
                max_workers       = self.max_workers,
                progress_callback = _progress_cb,
                log_callback      = _log_cb,
                cancel_event      = self.cancel_event,
            )
        except Exception as exc:
            self.failed.emit(str(exc))
            return

        if result is None:
            self.failed.emit("replacer_service.replace_all вернул None")
            return

        links = result.get("links", {})
        excel = result.get("excel", {})

        if not self._ph1_started:
            t = links.get("total", 0)
            self.phase1_started.emit(t)
        if not self._ph1_emitted:
            self._ph1_emitted = True
            self.phase1_done.emit(
                links.get("done",   self._p1_done),
                links.get("total",  self._p1_total),
                links.get("errors", self._p1_errors),
            )

        if result.get("cancelled"):
            self.phase2_done.emit(0, 0, 0)
            return

        self.phase2_done.emit(
            excel.get("replaced", 0),
            excel.get("total",    0),
            excel.get("skipped",  0),
        )


# ─────────────────────────────────────────────────────────────────────────────
#  MAIN WINDOW
# ─────────────────────────────────────────────────────────────────────────────
class ReplacerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._log_dialog     = LogDialog(self)
        self._lockable_files = []
        self._lockable_spd   = []
        self.worker          = None
        self._p1_done        = 0
        self._p1_total       = 0
        self._p1_errors      = 0

        self._setup()
        self._build()
        self._init_defaults()
        QApplication.instance().installEventFilter(self)

    # ── window setup ──────────────────────────────────────────────
    def _setup(self):
        self.setWindowTitle("Excel URL Replacer")
        self.setMinimumWidth(540)
        self.setMaximumWidth(700)
        self.resize(620, 840)
        self.setStyleSheet(f"""
            QMainWindow {{ background:{C['bg']}; }}
            QWidget#root {{ background:{C['bg']}; }}
        """)
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "main_logo.ico")
        self.setWindowIcon(QIcon(icon_path))

    # ── layout ─────────────────────────────────────────────────────
    def _build(self):
        root = QWidget(); root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)

        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(f"""
            QScrollArea {{ background:{C['bg']}; border:none; }}
            QScrollBar:vertical {{ background:{C['input']}; width:6px; border-radius:3px; margin:0; }}
            QScrollBar::handle:vertical {{ background:{C['border2']}; border-radius:3px; min-height:28px; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height:0; }}
        """)
        content = QWidget(); content.setStyleSheet(f"background:{C['bg']};")
        lay = QVBoxLayout(content); lay.setContentsMargins(24, 24, 24, 12); lay.setSpacing(14)
        lay.addWidget(self._make_header())
        lay.addSpacing(2)
        lay.addWidget(self._make_files_card())
        lay.addWidget(self._make_speed())
        lay.addWidget(self._make_progress())
        lay.addStretch()
        scroll.setWidget(content); outer.addWidget(scroll, stretch=1)

        bottom = QWidget()
        bottom.setStyleSheet(f"QWidget {{ background:{C['bg']}; border-top:1px solid {C['border']}; }}")
        b_lay = QVBoxLayout(bottom); b_lay.setContentsMargins(24, 12, 24, 16); b_lay.setSpacing(10)
        b_lay.addWidget(self._make_actions())
        b_lay.addWidget(self._make_statusbar())
        outer.addWidget(bottom, stretch=0)

    def _card(self, title, dot_color):
        frame = QFrame()
        frame.setStyleSheet(f"QFrame {{ background:{C['card']}; border:1px solid {C['border']}; border-radius:12px; }}")
        lay = QVBoxLayout(frame); lay.setContentsMargins(20, 16, 20, 20); lay.setSpacing(12)
        hdr = QHBoxLayout()
        dot = QLabel("●"); dot.setFixedWidth(12)
        dot.setStyleSheet(f"color:{dot_color};font-size:7px;background:transparent;border:none;")
        hdr.addWidget(dot)
        lbl = QLabel(title); lbl.setStyleSheet(_lbl_style(13, bold=True))
        hdr.addWidget(lbl); hdr.addStretch()
        lay.addLayout(hdr)
        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet(f"border:none;border-top:1px solid {C['border']};background:transparent;")
        lay.addWidget(sep)
        return frame, lay, hdr

    def _field_lbl(self, text):
        l = QLabel(text); l.setStyleSheet(_lbl_style(12, C["text2"]))
        return l

    def _make_header(self):
        w = QWidget(); w.setStyleSheet("background:transparent;")
        row = QHBoxLayout(w); row.setContentsMargins(4, 0, 4, 0); row.setSpacing(12)
        row.addWidget(_LogoIcon())
        col = QVBoxLayout(); col.setSpacing(2)
        t = QLabel("Excel URL Replacer"); t.setStyleSheet(_lbl_style(17, bold=True))
        s = QLabel("Замена ссылок на изображения · двухэтапная обработка")
        s.setStyleSheet(_lbl_style(12, C["text2"]))
        col.addWidget(t); col.addWidget(s)
        row.addLayout(col); row.addStretch()
        return w

    def _make_files_card(self):
        card, ly, _ = self._card("Файлы", C["teal"])

        ly.addWidget(self._field_lbl("📊  Excel файл  *"))
        row_xl = QHBoxLayout(); row_xl.setSpacing(8)
        self.inp_xlsx = QLineEdit()
        self.inp_xlsx.setPlaceholderText("Выберите .xlsx файл с таблицей…")
        self.inp_xlsx.setReadOnly(True)
        self.inp_xlsx.setMinimumHeight(40)
        self.inp_xlsx.setStyleSheet(_css_input())
        self.inp_xlsx.textChanged.connect(self._on_xlsx_changed)
        row_xl.addWidget(self.inp_xlsx)
        self._btn_browse_xlsx = QPushButton("Обзор")
        self._btn_browse_xlsx.setFixedWidth(82)
        self._btn_browse_xlsx.setStyleSheet(_css_btn(small=True))
        self._btn_browse_xlsx.clicked.connect(self._browse_xlsx)
        row_xl.addWidget(self._btn_browse_xlsx)
        ly.addLayout(row_xl)

        req = QLabel("⚡  Обязательное поле — без него все остальные элементы заблокированы")
        req.setStyleSheet(_lbl_style(12, C["yellow"]))
        ly.addWidget(req)

        ly.addWidget(self._field_lbl("🗂  Файл маппинга (mapping.json)"))
        row_mp = QHBoxLayout(); row_mp.setSpacing(8)
        self.inp_mapping = QLineEdit()
        self.inp_mapping.setPlaceholderText("Путь к mapping.json…")
        self.inp_mapping.setReadOnly(True)
        self.inp_mapping.setMinimumHeight(40)
        self.inp_mapping.setStyleSheet(_css_input())
        self.inp_mapping.textChanged.connect(self._on_mapping_changed)
        row_mp.addWidget(self.inp_mapping)
        self._btn_browse_map = QPushButton("Обзор")
        self._btn_browse_map.setFixedWidth(82)
        self._btn_browse_map.setStyleSheet(_css_btn(small=True))
        self._btn_browse_map.clicked.connect(self._browse_mapping)
        row_mp.addWidget(self._btn_browse_map)
        ly.addLayout(row_mp)

        self._mapping_info_lbl = QLabel("")
        self._mapping_info_lbl.setWordWrap(True)
        self._mapping_info_lbl.setStyleSheet(_lbl_style(11, C["text3"]))
        self._mapping_info_lbl.hide()
        ly.addWidget(self._mapping_info_lbl)

        self._temp_banner = TempMappingBanner()
        self._temp_banner.reset_button.clicked.connect(self._reset_temp_mapping)
        ly.addWidget(self._temp_banner)

        self._lockable_files = [self.inp_mapping, self._btn_browse_map]
        return card

    def _make_speed(self):
        card, ly, hdr = self._card("Скорость (Этап 1)", C["green"])
        self.lbl_speed = QLabel("15 потоков  ✓")
        self.lbl_speed.setStyleSheet(_lbl_style(12, C["green"], bold=True))
        hdr.addWidget(self.lbl_speed)

        self.slider = ColorSlider()
        self.slider.valueChanged.connect(self._on_speed)
        ly.addWidget(self.slider)

        ticks = QHBoxLayout(); ticks.setContentsMargins(12, 0, 12, 0)
        l_lo = QLabel("1"); l_lo.setStyleSheet(_lbl_style(11, C["text3"]))
        l_rec = QLabel("← рекомендуется: 5–15 →")
        l_rec.setAlignment(Qt.AlignCenter); l_rec.setStyleSheet(_lbl_style(11, C["text2"]))
        l_hi = QLabel("50"); l_hi.setAlignment(Qt.AlignRight); l_hi.setStyleSheet(_lbl_style(11, C["text3"]))
        ticks.addWidget(l_lo); ticks.addStretch(); ticks.addWidget(l_rec)
        ticks.addStretch(); ticks.addWidget(l_hi)
        ly.addLayout(ticks)

        self.lbl_warn = QLabel(
            "⚠  Высокое значение может вызвать ошибки при запросах к API. Рекомендуется 5–15."
        )
        self.lbl_warn.setWordWrap(True)
        self.lbl_warn.setStyleSheet(_lbl_style(12, C["yellow"]))
        self.lbl_warn.hide()
        ly.addWidget(self.lbl_warn)

        self._lockable_spd = [self.slider]
        return card

    def _make_progress(self):
        card, ly, _ = self._card("Прогресс обработки", C["purple"])
        self.progress = TwoPhaseProgressBar()
        ly.addWidget(self.progress)
        return card

    def _make_actions(self):
        w = QWidget(); w.setStyleSheet("background:transparent;")
        row = QHBoxLayout(w); row.setContentsMargins(0, 0, 0, 0); row.setSpacing(10)

        self.btn_start = QPushButton("▶  Начать замену")
        self.btn_start.setStyleSheet(_css_btn("primary"))
        self.btn_start.clicked.connect(self._start)
        row.addWidget(self.btn_start, stretch=1)

        self.btn_cancel = QPushButton("✕  Отменить")
        self.btn_cancel.setEnabled(False)
        self.btn_cancel.setStyleSheet(_css_btn("danger"))
        self.btn_cancel.clicked.connect(self._cancel)
        row.addWidget(self.btn_cancel, stretch=1)

        row.addStretch()
        btn_logs = QPushButton("📋  Логи"); btn_logs.setStyleSheet(_css_btn(small=True))
        btn_logs.clicked.connect(lambda: (self._log_dialog.show(), self._log_dialog.raise_()))
        row.addWidget(btn_logs)
        return w

    def _make_statusbar(self):
        f = QFrame()
        f.setStyleSheet(f"QFrame {{ background:{C['card']}; border:1px solid {C['border']}; border-radius:8px; }}")
        row = QHBoxLayout(f); row.setContentsMargins(14, 9, 14, 9); row.setSpacing(8)
        self.st_dot = QLabel("●"); self.st_dot.setFixedWidth(12)
        self.st_dot.setStyleSheet(f"color:{C['text3']};font-size:7px;background:transparent;border:none;")
        row.addWidget(self.st_dot)
        self.st_lbl = QLabel("Выберите Excel файл для начала работы")
        self.st_lbl.setStyleSheet(_lbl_style(12, C["text2"]))
        row.addWidget(self.st_lbl); row.addStretch()
        self.st_phase = QLabel(""); self.st_phase.setStyleSheet(_lbl_style(11, C["text3"]))
        row.addWidget(self.st_phase)
        return f

    def _init_defaults(self):
        try:
            os.makedirs(replacer_service.TEMP_DIR, exist_ok=True)
            self._log("debug", f"Temp директория: {replacer_service.TEMP_DIR}")
        except OSError as e:
            self._log("error", f"Не удалось создать temp директорию: {e}")

        if os.path.exists(replacer_service.EXCEL_FILE):
            self.inp_xlsx.setText(replacer_service.EXCEL_FILE)
            self._log("info", f"Авто-определён Excel файл: {replacer_service.EXCEL_FILE}")

        if os.path.exists(replacer_service.MAPPING_FILE):
            self.inp_mapping.setText(replacer_service.MAPPING_FILE)
            self._log("info", f"Авто-определён маппинг: {replacer_service.MAPPING_FILE}")


    def _status(self, text, color=None, phase=""):
        self.st_lbl.setText(text)
        c = color or C["text3"]
        self.st_dot.setStyleSheet(f"color:{c};font-size:7px;background:transparent;border:none;")
        self.st_phase.setText(phase)
        phase_color = C["teal"] if "2" in phase else (C["blue"] if phase else C["text3"])
        self.st_phase.setStyleSheet(_lbl_style(11, phase_color))

    def _log(self, level: str, message: str):
        self._log_dialog.append(level, message)

    def _flash(self, widget: QLineEdit, color: str):
        widget.setStyleSheet(_css_input(color))
        QTimer.singleShot(700, lambda: widget.setStyleSheet(_css_input()))

    def _all_lockable(self):
        return self._lockable_files + self._lockable_spd

    def _set_running_mode(self, running: bool):
        xlsx_ok = bool(self.inp_xlsx.text().strip())
        for w in self._all_lockable():
            w.setEnabled(not running and xlsx_ok)
        self.inp_xlsx.setEnabled(not running)
        self._btn_browse_xlsx.setEnabled(not running)
        self.btn_start.setEnabled(not running)
        self.btn_cancel.setEnabled(running)

    def _refresh_lock(self):
        if self.worker is not None:
            return
        ok = bool(self.inp_xlsx.text().strip())
        for w in self._all_lockable():
            w.setEnabled(ok)
        self.btn_start.setEnabled(ok)
        self.btn_cancel.setEnabled(False)
        if not ok:
            self._status("Выберите Excel файл для начала работы", C["text3"])
        else:
            self._status("Готов к работе", C["green"])

    def eventFilter(self, obj, event):
        locked = self._all_lockable() + [self.btn_start]
        if (event.type() == QEvent.MouseButtonPress
                and not self.inp_xlsx.text().strip()
                and obj in locked):
            self._status("⚠  Выберите Excel файл, чтобы разблокировать настройки", C["yellow"])
            self._flash(self.inp_xlsx, C["yellow"])
            return True
        return super().eventFilter(obj, event)

    def _browse_xlsx(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите Excel файл", "",
            "Excel файлы (*.xlsx *.xls);;Все файлы (*)"
        )
        if path:
            self.inp_xlsx.setText(path)

    def _browse_mapping(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выберите файл маппинга", "",
            "JSON файлы (*.json);;Все файлы (*)"
        )
        if path:
            self.inp_mapping.setText(path)

    def _on_xlsx_changed(self, path: str):
        self._refresh_lock()
        if not path.strip():
            self._mapping_info_lbl.hide()
            self._temp_banner.hide_info()
            return

        name = os.path.basename(path)
        self._status(f"Excel: {name}", C["teal"])
        self._log("info", f"Выбран Excel файл: {path}")

        if not self.inp_mapping.text().strip():
            candidate = os.path.join(os.path.dirname(path), "mapping.json")
            if os.path.exists(candidate):
                self.inp_mapping.setText(candidate)
                self._log("info", f"Автообнаружен маппинг: {candidate}")

    def _on_mapping_changed(self, path: str):
        if not path.strip():
            self._mapping_info_lbl.hide()
            self._temp_banner.hide_info()
            return

        info = replacer_service.read_mapping_info(path)
        if info and info.get("uploaded_count", 0) > 0:
            folder  = info.get("yandex_folder", "")
            cnt     = info["uploaded_count"]
            total   = info.get("total_files", 0)
            date    = info.get("uploaded_at", "")
            details = f"✓  {cnt}"
            if total > 0: details += f"/{total}"
            details += " публичных ссылок"
            if folder: details += f" · папка: «{folder}»"
            if date:   details += f" · {date}"
            self._mapping_info_lbl.setText(details)
            self._mapping_info_lbl.setStyleSheet(_lbl_style(11, C["green"]))
            self._mapping_info_lbl.show()
            self._log("info", f"Маппинг загружен: {cnt} ссылок · папка «{folder}» · {date}")
        else:
            self._mapping_info_lbl.setText("⚠  Файл не содержит данных маппинга или повреждён")
            self._mapping_info_lbl.setStyleSheet(_lbl_style(11, C["yellow"]))
            self._mapping_info_lbl.show()
            self._log("warn", f"Маппинг пуст или не читается: {path}")

        self._refresh_temp_banner()

    def _refresh_temp_banner(self):
        info = replacer_service.read_temp_mapping_info()
        if not info or info.get("count", 0) == 0:
            self._temp_banner.hide_info()
            return

        count      = info["count"]
        created_at = info.get("created_at", "")

        mapping_path = self.inp_mapping.text().strip()
        total = 0
        if mapping_path:
            m_info = replacer_service.read_mapping_info(mapping_path)
            if m_info:
                total = m_info.get("uploaded_count", 0)

        self._temp_banner.show_info(count, total, created_at)
        self._log("debug", f"Temp кэш: {count}{'/'+str(total) if total else ''} ссылок, дата: {created_at}")

    def _reset_temp_mapping(self):
        reply = QMessageBox.question(
            self,
            "Сбросить кэш прямых ссылок?",
            f"Файл будет удалён:\n{replacer_service.TEMP_MAPPING_FILE}\n\n"
            "Этап 1 выполнится заново — все прямые ссылки будут получены снова.\n\n"
            "Продолжить?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        replacer_service.reset_temp_mapping(log=None)
        self._temp_banner.hide_info()
        self.progress.reset()
        self._log("warn", "Кэш прямых ссылок сброшен — Этап 1 выполнится заново")
        self._status("Кэш сброшен — замена начнётся с нуля", C["yellow"])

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


    def _start(self):
        xlsx    = self.inp_xlsx.text().strip()
        mapping = self.inp_mapping.text().strip()
        workers = self.slider.value()

        if not xlsx:
            self._status("⚠  Выберите Excel файл", C["yellow"])
            self._flash(self.inp_xlsx, C["yellow"])
            return

        if not os.path.exists(xlsx):
            self._status("⚠  Excel файл не найден на диске", C["red"])
            self._flash(self.inp_xlsx, C["red"])
            self._log("error", f"Файл не найден: {xlsx}")
            return

        if not mapping:
            self._status("⚠  Укажите файл маппинга (mapping.json)", C["yellow"])
            self._flash(self.inp_mapping, C["yellow"])
            self._log("error", "Файл маппинга не выбран")
            return

        if not os.path.exists(mapping):
            self._status("⚠  Файл маппинга не найден на диске", C["red"])
            self._flash(self.inp_mapping, C["red"])
            self._log("error", f"Маппинг не найден: {mapping}")
            return

        m_info = replacer_service.read_mapping_info(mapping)
        if not m_info or m_info.get("uploaded_count", 0) == 0:
            QMessageBox.warning(
                self, "Пустой маппинг",
                "Выбранный файл маппинга не содержит ссылок на изображения.\n\n"
                "Сначала загрузите изображения с помощью программы-загрузчика."
            )
            self._log("error", "Маппинг не содержит ссылок — запуск невозможен")
            return

        try:
            os.makedirs(replacer_service.TEMP_DIR, exist_ok=True)
        except OSError as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось создать temp директорию:\n{e}")
            self._log("error", f"Не удалось создать temp/ : {e}")
            return

        self._log("info",
                  f"Запуск | Excel: {os.path.basename(xlsx)} | "
                  f"маппинг: {os.path.basename(mapping)} | потоков: {workers}")

        self.progress.reset()
        self._set_running_mode(True)
        self._status("🔄  Запуск…", C["blue"])

        self._p1_done = self._p1_total = self._p1_errors = 0

        self.worker = ReplaceWorker(
            xlsx_file         = xlsx,
            mapping_file      = mapping,
            temp_mapping_file = replacer_service.TEMP_MAPPING_FILE,
            max_workers       = workers,
            parent            = self,
        )
        self.worker.phase1_started.connect(self._on_phase1_started)
        self.worker.phase1_progress.connect(self._on_phase1_progress)
        self.worker.phase1_done.connect(self._on_phase1_done)
        self.worker.phase2_started.connect(self._on_phase2_started)
        self.worker.phase2_progress.connect(self._on_phase2_progress)
        self.worker.phase2_done.connect(self._on_phase2_done)
        self.worker.log_entry.connect(self._log)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    # ─────────────────────────────────────────────────────────────
    #  CANCEL
    # ─────────────────────────────────────────────────────────────
    def _cancel(self):
        if not self.worker:
            return
        self.worker.request_cancel()
        self._status("⏹  Отмена…", C["red"])
        self._log("warn", "Запрос на отмену — ждём завершения текущих потоков…")
        self.btn_cancel.setEnabled(False)

    def _on_phase1_started(self, total: int):
        self.progress.start_phase1(total)
        self._status("🔄  Этап 1: получение прямых ссылок…", C["blue"], "Этап 1 / 2")
        self._log("info", f"Этап 1 запущен: {total} файлов")

    def _on_phase1_progress(self, done: int, total: int, errors: int):
        self.progress.set_phase1_progress(done, total, errors)

    def _on_phase1_done(self, done: int, total: int, errors: int):
        self._p1_done   = done
        self._p1_total  = total
        self._p1_errors = errors
        self.progress.finish_phase1(done, total, errors)
        self._status("✅  Этап 1 завершён · подготовка к замене…", C["green"], "Этап 1 ✓")
        self._log("success", f"Этап 1 завершён: {done}/{total} ссылок, ошибок: {errors}")
        self._refresh_temp_banner()

    def _on_phase2_started(self, total: int):
        self.progress.start_phase2(total)
        self._status("🔄  Этап 2: замена URL в Excel…", C["purple"], "Этап 2 / 2")
        self._log("info", f"Этап 2 запущен: {total} ячеек")

    def _on_phase2_progress(self, done: int, total: int, skipped: int):
        self.progress.set_phase2_progress(done, total, skipped)

    def _on_phase2_done(self, done: int, total: int, skipped: int):
        was_cancelled = bool(self.worker and self.worker.cancel_event.is_set())

        if not was_cancelled:
            self.progress.finish(done, total, skipped)

        self._set_running_mode(False)
        self.worker = None

        self._refresh_temp_banner()

        if was_cancelled:
            self._status(
                f"⏹  Отменено — Этап 2: {done}/{total} ячеек заменено",
                C["yellow"],
            )
            self._log("warn", f"Операция отменена. Этап 2: {done}/{total} ячеек")
            return

        self._status("✅  Замена завершена!", C["green"], "Готово ✓")
        self._log("success",
                  f"Готово! Ссылок: {self._p1_done}/{self._p1_total} · "
                  f"Заменено: {done}/{total} · Пропущено: {skipped}")
        CompletionDialog(
            self._p1_done, self._p1_total, self._p1_errors,
            done, total, skipped,
            self,
        ).exec_()

    def _on_failed(self, message: str):
        self._set_running_mode(False)
        self.worker = None
        self._refresh_temp_banner()
        self._status("⚠  Критическая ошибка", C["red"])
        self._log("error", f"Критическая ошибка: {message}")
        QMessageBox.critical(
            self, "Ошибка",
            f"Произошла непредвиденная ошибка:\n\n{message}\n\n"
            "Частичный прогресс (кэш прямых ссылок) был сохранён.\n"
            "Повторный запуск продолжит с места остановки."
        )


    def closeEvent(self, event):
        if self.worker is not None:
            self._log("warn", "Окно закрывается — отменяем операцию…")
            self.worker.request_cancel()
            self.worker.wait(5000)
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setFont(QFont(FONT, 10))
    win = ReplacerWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
