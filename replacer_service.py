import json
import logging
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from dotenv import load_dotenv
import requests
import openpyxl

load_dotenv()

_BASE_DIR = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)
MAPPING_FILE      = os.path.join(_BASE_DIR, "mapping.json")
TEMP_DIR          = os.path.join(_BASE_DIR, "temp")
TEMP_MAPPING_FILE = os.path.join(TEMP_DIR, "temp_mapping.json")
EXCEL_FILE        = os.path.join(_BASE_DIR, "output.xlsx")
MAX_WORKERS       = 15

_mapping_lock  = threading.Lock()
_progress_lock = threading.Lock()

# ─────────────────────────────────────────────────────────────────────────────
#  Логер
# ─────────────────────────────────────────────────────────────────────────────

logger = logging.getLogger("replacer")
if not logger.handlers:
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )


class _Logger:

    _LEVEL_MAP = {
        "info":    logging.INFO,
        "warn":    logging.WARNING,
        "error":   logging.ERROR,
        "success": logging.INFO,
        "debug":   logging.DEBUG,
    }

    def __init__(self, callback=None):
        self._cb = callback

    def _emit(self, level: str, msg: str):
        if self._cb:
            try:
                self._cb(level, msg)
            except Exception:
                pass
        else:
            logger.log(self._LEVEL_MAP.get(level, logging.INFO), msg)

    def info(self, msg):    self._emit("info",    msg)
    def warn(self, msg):    self._emit("warn",    msg)
    def error(self, msg):   self._emit("error",   msg)
    def success(self, msg): self._emit("success", msg)
    def debug(self, msg):   self._emit("debug",   msg)


# ─────────────────────────────────────────────────────────────────────────────
#  Маппинг
# ─────────────────────────────────────────────────────────────────────────────

def load_mapping(mapping_file: str) -> dict | None:
    if not os.path.exists(mapping_file):
        return None

    with open(mapping_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    return data.get("files")


def read_mapping_info(mapping_file: str = None) -> dict | None:
    mapping_file = mapping_file or MAPPING_FILE
    if not os.path.exists(mapping_file):
        return None
    try:
        with open(mapping_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        meta  = data.get("meta", {})
        files = data.get("files", {})
        return {
            "uploaded_count": len(files),
            "total_files":    meta.get("total_files", 0),
            "yandex_folder":  meta.get("yandex_folder", ""),
            "uploaded_at":    meta.get("uploaded_at", ""),
        }
    except (json.JSONDecodeError, OSError):
        return None


def read_temp_mapping_info(temp_mapping_file: str = None) -> dict | None:
    temp_mapping_file = temp_mapping_file or TEMP_MAPPING_FILE
    if not os.path.exists(temp_mapping_file):
        return None
    try:
        with open(temp_mapping_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        files = data.get("files", {})
        return {
            "count":      len(files),
            "created_at": data.get("created_at", ""),
        }
    except (json.JSONDecodeError, OSError):
        return None


def reset_temp_mapping(temp_mapping_file: str = None, log: _Logger = None):
    temp_mapping_file = temp_mapping_file or TEMP_MAPPING_FILE
    log               = log or _Logger()
    if os.path.exists(temp_mapping_file):
        try:
            os.remove(temp_mapping_file)
            log.warn(f"Temp маппинг удалён: {temp_mapping_file}")
        except OSError as e:
            log.error(f"Не удалось удалить temp маппинг: {e}")


def _save_direct_mapping(result: dict, mapping_file: str, log: _Logger):
    try:
        os.makedirs(os.path.dirname(mapping_file), exist_ok=True)
        with open(mapping_file, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        count = len(result.get("files", {}))
        log.success(f"Маппинг сохранён: {os.path.basename(mapping_file)} ({count} записей)")
    except OSError as e:
        log.error(f"Ошибка сохранения маппинга: {e}")


def get_file_from_mapper(files: dict, file: str) -> str | None:
    if file not in files:
        return None
    return files[file]


# ─────────────────────────────────────────────────────────────────────────────
#  Яндекс Диск
# ─────────────────────────────────────────────────────────────────────────────

def get_direct_url(public_url: str) -> str | None:
    """Получает прямую ссылку на скачивание по публичной ссылке Яндекс Диска."""
    try:
        response = requests.get(
            "https://cloud-api.yandex.net/v1/disk/public/resources/download",
            params={"public_key": public_url},
            timeout=15,
        )
    except requests.RequestException:
        return None

    if response.status_code != 200:
        return None

    return response.json().get("href")


def get_all_direct_urls(
    mapping_file: str = None,
    temp_mapping_file: str = None,
    max_workers: int = None,
    progress_callback=None,
    log_callback=None,
    cancel_event: threading.Event = None,
) -> dict:
    mapping_file      = mapping_file      or MAPPING_FILE
    temp_mapping_file = temp_mapping_file or TEMP_MAPPING_FILE
    max_workers       = max_workers       or MAX_WORKERS

    log = _Logger(log_callback)

    files = load_mapping(mapping_file)
    if files is None:
        log.error(f"Маппинг не найден: {mapping_file}")
        if progress_callback:
            progress_callback(0, 0, 0)
        return {"done": 0, "total": 0, "errors": 0}

    existing = load_mapping(temp_mapping_file) or {}

    files_to_process = {
        filename: public_url
        for filename, public_url in files.items()
        if filename not in existing
    }

    total  = len(files)
    done   = len(existing)
    errors = 0

    direct_mapping = existing.copy()
    result = {
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "files": direct_mapping,
    }

    if done > 0:
        log.info(
            f"Найден существующий temp_mapping: {done} из {total} уже обработано, "
            f"осталось {len(files_to_process)}"
        )
    else:
        log.info(f"Начинаем обработку: {total} файлов")

    if progress_callback:
        with _progress_lock:
            progress_callback(done, total, errors)

    if not files_to_process:
        log.success("Все прямые ссылки уже получены — ничего не делаем")
        _save_direct_mapping(result, temp_mapping_file, log)
        return {"done": done, "total": total, "errors": errors}

    log.info(
        f"Запускаем получение прямых ссылок: {len(files_to_process)} файлов, "
        f"{max_workers} потоков"
    )

    executor = None
    try:
        executor = ThreadPoolExecutor(max_workers=max_workers)

        futures = {
            executor.submit(get_direct_url, public_url): filename
            for filename, public_url in files_to_process.items()
        }

        for future in as_completed(futures):
            filename = futures[future]

            if cancel_event and cancel_event.is_set():
                log.warn(f"Отменено пользователем. Обработано: {done}/{total}")
                break

            try:
                direct_url = future.result()
            except Exception as e:
                log.error(f"Исключение при обработке {filename}: {e}")
                direct_url = None

            if direct_url:
                with _mapping_lock:
                    direct_mapping[filename] = direct_url
                done += 1
                log.debug(f"Получена ссылка: {filename}")
            else:
                log.warn(f"Не удалось получить прямую ссылку: {filename}")
                errors += 1

            if progress_callback:
                with _progress_lock:
                    progress_callback(done, total, errors)

        if not (cancel_event and cancel_event.is_set()):
            log.success(f"Готово: {done}/{total}, ошибок: {errors}")

    except BaseException as e:
        log.error(f"Критическая ошибка: {e}")
        log.warn(f"Успело обработаться до ошибки: {done}/{total}")

    finally:
        if executor:
            executor.shutdown(wait=False, cancel_futures=True)
        _save_direct_mapping(result, temp_mapping_file, log)

    return {"done": done, "total": total, "errors": errors}


# ─────────────────────────────────────────────────────────────────────────────
#  Excel
# ─────────────────────────────────────────────────────────────────────────────

def load_xlsx(xlsx_file: str, log: _Logger = None) -> openpyxl.Workbook | None:
    log = log or _Logger()

    if not os.path.exists(xlsx_file):
        log.error(f"Excel файл не найден: {xlsx_file}")
        return None

    try:
        wb = openpyxl.load_workbook(xlsx_file)
        log.info(f"Excel файл загружен: {os.path.basename(xlsx_file)}")
        return wb
    except Exception as e:
        log.error(f"Ошибка открытия Excel файла: {e}")
        return None


def get_image_columns(ws) -> dict[str, int]:
    image_cols = {}
    for cell in ws[1]:
        if cell.value and str(cell.value).startswith("Картинка"):
            image_cols[cell.value] = cell.column
    return image_cols


def get_image_cells(ws) -> list[dict]:
    image_cols = get_image_columns(ws)
    cells = []

    for row in ws.iter_rows(min_row=2):
        for col_name, col_idx in image_cols.items():
            cell = row[col_idx - 1]
            if cell.value:
                cells.append({
                    "cell":     cell,
                    "col_name": col_name,
                    "row":      cell.row,
                    "url":      cell.value,
                    "filename": cell.value.split("/")[-1],
                })

    return cells


def replace_cell_url(cell, new_url: str) -> None:
    cell.value = new_url


def replace_all_urls(
    xlsx_file: str = None,
    temp_mapping_file: str = None,
    progress_callback=None,
    log_callback=None,
) -> dict:
    xlsx_file         = xlsx_file         or EXCEL_FILE
    temp_mapping_file = temp_mapping_file or TEMP_MAPPING_FILE

    log = _Logger(log_callback)

    mapped_files = load_mapping(temp_mapping_file)
    if mapped_files is None:
        log.error(f"Temp маппинг не найден: {temp_mapping_file}")
        if progress_callback:
            progress_callback(0, 0, 0)
        return {"replaced": 0, "skipped": 0, "total": 0}

    wb = load_xlsx(xlsx_file, log)
    if wb is None:
        if progress_callback:
            progress_callback(0, 0, 0)
        return {"replaced": 0, "skipped": 0, "total": 0}

    ws    = wb.active
    cells = get_image_cells(ws)
    total = len(cells)

    log.info(f"Найдено ячеек с картинками: {total}")

    if progress_callback:
        progress_callback(0, total, 0)

    replaced = 0
    skipped  = 0

    for i, cell_data in enumerate(cells, 1):
        filename = cell_data["filename"]
        new_url  = get_file_from_mapper(mapped_files, filename)

        if new_url:
            replace_cell_url(cell_data["cell"], new_url)
            replaced += 1
            log.debug(f"Заменено: {filename}")
        else:
            skipped += 1
            log.warn(f"Не найдено в маппинге: {filename}")

        if progress_callback:
            progress_callback(i, total, skipped)

    try:
        wb.save(xlsx_file)
        log.success(
            f"Excel сохранён: {os.path.basename(xlsx_file)} | "
            f"заменено: {replaced}, пропущено: {skipped}, всего: {total}"
        )
    except OSError as e:
        log.error(f"Ошибка сохранения Excel файла: {e}")
        return {"replaced": replaced, "skipped": skipped, "total": total}

    return {"replaced": replaced, "skipped": skipped, "total": total}


def replace_all(
    mapping_file: str = None,
    temp_mapping_file: str = None,
    xlsx_file: str = None,
    max_workers: int = None,
    progress_callback=None,
    log_callback=None,
    cancel_event: threading.Event = None,
) -> dict:
    mapping_file      = mapping_file      or MAPPING_FILE
    temp_mapping_file = temp_mapping_file or TEMP_MAPPING_FILE
    xlsx_file         = xlsx_file         or EXCEL_FILE
    max_workers       = max_workers       or MAX_WORKERS

    log = _Logger(log_callback)

    if not os.path.exists(mapping_file):
        log.error(f"Маппинг не найден: {mapping_file}. Запустите загрузчик фото.")
        return {
            "links":     {"done": 0, "total": 0, "errors": 0},
            "excel":     {"replaced": 0, "skipped": 0, "total": 0},
            "cancelled": False,
        }

    if not os.path.exists(xlsx_file):
        log.error(f"Excel файл не найден: {xlsx_file}")
        return {
            "links":     {"done": 0, "total": 0, "errors": 0},
            "excel":     {"replaced": 0, "skipped": 0, "total": 0},
            "cancelled": False,
        }

    def _links_progress(done, total, errors):
        if progress_callback:
            progress_callback("links", done, total, errors)

    def _excel_progress(done, total, errors):
        if progress_callback:
            progress_callback("excel", done, total, errors)

    log.info("═══ Фаза 1: получение прямых ссылок ═══")

    links_result = get_all_direct_urls(
        mapping_file=mapping_file,
        temp_mapping_file=temp_mapping_file,
        max_workers=max_workers,
        progress_callback=_links_progress,
        log_callback=log_callback,
        cancel_event=cancel_event,
    )

    cancelled = bool(cancel_event and cancel_event.is_set())

    if cancelled:
        log.warn(
            f"Операция отменена на фазе 1. "
            f"Прогресс сохранён ({links_result['done']}/{links_result['total']}). "
            f"При следующем запуске продолжится с места остановки."
        )
        return {
            "links":     links_result,
            "excel":     {"replaced": 0, "skipped": 0, "total": 0},
            "cancelled": True,
        }

    if links_result["errors"] > 0:
        log.warn(
            f"Фаза 1 завершена с {links_result['errors']} ошибками. "
            f"Фаза 2 выполнится для успешно полученных ссылок."
        )

    log.info("═══ Фаза 2: замена URL в Excel ═══")

    excel_result = replace_all_urls(
        xlsx_file=xlsx_file,
        temp_mapping_file=temp_mapping_file,
        progress_callback=_excel_progress,
        log_callback=log_callback,
    )

    log.success(
        f"Готово! Ссылок обработано: {links_result['done']}/{links_result['total']} | "
        f"URL заменено в Excel: {excel_result['replaced']}/{excel_result['total']}"
    )

    return {
        "links":     links_result,
        "excel":     excel_result,
        "cancelled": False,
    }


if __name__ == "__main__":
    result = replace_all(
        mapping_file=MAPPING_FILE,
        temp_mapping_file=TEMP_MAPPING_FILE,
        xlsx_file=EXCEL_FILE,
        max_workers=MAX_WORKERS,
    )

    links = result["links"]
    excel = result["excel"]

    if result["cancelled"]:
        print(f"\nОтменено. Сохранено: {links['done']}/{links['total']} прямых ссылок.")
    else:
        print(
            f"\nГотово!"
            f"\n  Прямых ссылок: {links['done']}/{links['total']}, ошибок: {links['errors']}"
            f"\n  Заменено в Excel: {excel['replaced']}/{excel['total']}, "
            f"пропущено: {excel['skipped']}"
        )
