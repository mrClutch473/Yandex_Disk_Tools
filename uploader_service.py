import json
import logging
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from dotenv import load_dotenv
import requests

load_dotenv()

_BASE_DIR = (
    os.path.dirname(sys.executable)
    if getattr(sys, "frozen", False)
    else os.path.dirname(os.path.abspath(__file__))
)

INPUT_DIR         = "imgs"
TOKEN             = os.getenv("YANDEX_TOKEN")
YANDEX_UPLOAD_DIR = "clock_images"
MAPPING_FILE      = os.path.join(_BASE_DIR, "mapping.json")
MAX_WORKERS       = 15

_mapping_lock  = threading.Lock()
_progress_lock = threading.Lock()

# ─────────────────────────────────────────────────────────────────────────────
#  Логер
# ─────────────────────────────────────────────────────────────────────────────

logger = logging.getLogger("uploader")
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
#  ЯНДЕКС ДИСК (вспомогательные функции)
# ─────────────────────────────────────────────────────────────────────────────

def check_token(token: str = None) -> bool:
    token = token or TOKEN
    if not token:
        return False
    try:
        r = requests.get(
            "https://cloud-api.yandex.net/v1/disk/",
            headers={"Authorization": f"OAuth {token}"},
            timeout=10,
        )
        return r.status_code == 200
    except requests.RequestException:
        return False


def folder_exists(folder_path: str, token: str) -> str:
    try:
        r = requests.get(
            "https://cloud-api.yandex.net/v1/disk/resources",
            headers={"Authorization": f"OAuth {token}"},
            params={"path": folder_path},
            timeout=10,
        )
        if r.status_code == 200:
            return "exists"
        if r.status_code == 404:
            return "not_exists"
        return "error"
    except requests.RequestException:
        return "error"


def ensure_folder(folder_path: str, token: str, log: _Logger = None) -> str:
    log = log or _Logger()

    status = folder_exists(folder_path, token)
    if status == "exists":
        log.info(f"Папка '{folder_path}' уже существует на Яндекс Диске")
        return "exists"
    if status == "error":
        log.error(f"Не удалось проверить папку '{folder_path}' на Яндекс Диске")
        return "error"

    try:
        r = requests.put(
            "https://cloud-api.yandex.net/v1/disk/resources",
            headers={"Authorization": f"OAuth {token}"},
            params={"path": folder_path},
            timeout=15,
        )
    except requests.RequestException as e:
        log.error(f"Сетевая ошибка при создании папки '{folder_path}': {e}")
        return "error"

    if r.status_code == 201:
        log.success(f"Папка '{folder_path}' успешно создана на Яндекс Диске")
        return "created"
    if r.status_code == 409:
        log.info(f"Папка '{folder_path}' уже существует на Яндекс Диске")
        return "exists"

    log.error(
        f"Ошибка создания папки '{folder_path}': "
        f"HTTP {r.status_code} — {r.text[:120]}"
    )
    return "error"


def delete_all_files_in_folder(
    folder_path: str = None,
    token: str = None,
    log: _Logger = None,
) -> dict:
    """
    Удаляет все файлы внутри папки на Яндекс Диске.
    """
    folder_path = folder_path or YANDEX_UPLOAD_DIR
    token       = token or TOKEN
    log         = log or _Logger()

    headers = {"Authorization": f"OAuth {token}"}

    try:
        r = requests.get(
            "https://cloud-api.yandex.net/v1/disk/resources",
            headers=headers,
            params={"path": folder_path, "limit": 1000, "fields": "embedded.items.path,embedded.items.type"},
            timeout=15,
        )
    except requests.RequestException as e:
        log.error(f"Ошибка получения списка файлов: {e}")
        return {"deleted": 0, "errors": 0}

    if r.status_code == 404:
        log.warn(f"Папка '{folder_path}' не найдена на Яндекс Диске")
        return {"deleted": 0, "errors": 0}

    if r.status_code != 200:
        log.error(f"Ошибка получения содержимого папки: HTTP {r.status_code}")
        return {"deleted": 0, "errors": 0}

    items = r.json().get("_embedded", {}).get("items", [])
    files = [item["path"] for item in items if item.get("type") == "file"]

    if not files:
        log.info(f"Папка '{folder_path}' пуста — нечего удалять")
        return {"deleted": 0, "errors": 0}

    log.info(f"Найдено файлов для удаления: {len(files)}")

    deleted = 0
    errors  = 0

    for path in files:
        try:
            d = requests.delete(
                "https://cloud-api.yandex.net/v1/disk/resources",
                headers=headers,
                params={"path": path, "permanently": "true"},
                timeout=15,
            )
            if d.status_code in (204, 200):
                log.debug(f"Удалён: {path}")
                deleted += 1
            else:
                log.warn(f"Не удалось удалить {path}: HTTP {d.status_code}")
                errors += 1
        except requests.RequestException as e:
            log.error(f"Сетевая ошибка при удалении {path}: {e}")
            errors += 1

    log.success(f"Удалено: {deleted}, ошибок: {errors}")
    return {"deleted": deleted, "errors": errors}

def create_folder(folder_path: str, token: str = None):
    ensure_folder(folder_path, token or TOKEN)


def check_folder(folder_path: str, token: str = None, log: _Logger = None):
    token = token or TOKEN
    log   = log or _Logger()
    status = folder_exists(folder_path, token)
    if status == "exists":
        log.info(f"Папка существует: {folder_path}")
    elif status == "not_exists":
        log.info(f"Папка не найдена: {folder_path}")
    else:
        log.error(f"Ошибка при проверке папки: {folder_path}")


def check_file(remote_filename: str, token: str = None,
               yandex_dir: str = None, log: _Logger = None):
    token      = token or TOKEN
    yandex_dir = yandex_dir or YANDEX_UPLOAD_DIR
    log        = log or _Logger()
    try:
        r = requests.get(
            "https://cloud-api.yandex.net/v1/disk/resources",
            headers={"Authorization": f"OAuth {token}"},
            params={"path": f"/{yandex_dir}/{remote_filename}"},
            timeout=15,
        )
        if r.status_code == 200:
            d = r.json()
            log.info(f"Файл {d['name']}: {d['size']} байт, создан {d['created']}")
        elif r.status_code == 404:
            log.warn(f"Файл не найден: {remote_filename}")
        else:
            log.error(f"Ошибка проверки файла {remote_filename}: HTTP {r.status_code}")
    except requests.RequestException as e:
        log.error(f"Сетевая ошибка при проверке файла {remote_filename}: {e}")


def publish_and_get_links(remote_filename: str, token: str = None,
                          yandex_dir: str = None, log: _Logger = None):
    token      = token or TOKEN
    yandex_dir = yandex_dir or YANDEX_UPLOAD_DIR
    log        = log or _Logger()
    path       = f"/{yandex_dir}/{remote_filename}"

    try:
        requests.put(
            "https://cloud-api.yandex.net/v1/disk/resources/publish",
            headers={"Authorization": f"OAuth {token}"},
            params={"path": path},
            timeout=15,
        )
        r = requests.get(
            "https://cloud-api.yandex.net/v1/disk/resources",
            headers={"Authorization": f"OAuth {token}"},
            params={"path": path},
            timeout=15,
        )
        public_url = r.json().get("public_url")
        dl = requests.get(
            "https://cloud-api.yandex.net/v1/disk/public/resources/download",
            params={"public_key": public_url},
            timeout=15,
        )
        direct_url = dl.json().get("href")
        return public_url, direct_url
    except requests.RequestException as e:
        log.error(f"Ошибка получения ссылок для {remote_filename}: {e}")
        return None, None


# ─────────────────────────────────────────────────────────────────────────────
#  ЯНДЕКС ДИСК (main)
# ─────────────────────────────────────────────────────────────────────────────

def _publish_and_get_public_link(remote_filename: str, token: str,
                                  yandex_dir: str, log: _Logger) -> str | None:
    path = f"/{yandex_dir}/{remote_filename}"
    try:
        pub = requests.put(
            "https://cloud-api.yandex.net/v1/disk/resources/publish",
            headers={"Authorization": f"OAuth {token}"},
            params={"path": path},
            timeout=15,
        )
    except requests.RequestException as e:
        log.error(f"Сетевая ошибка при публикации {remote_filename}: {e}")
        return None

    if pub.status_code not in (200, 204):
        log.error(f"Ошибка публикации {remote_filename}: HTTP {pub.status_code}")
        return None

    try:
        r = requests.get(
            "https://cloud-api.yandex.net/v1/disk/resources",
            headers={"Authorization": f"OAuth {token}"},
            params={"path": path},
            timeout=15,
        )
    except requests.RequestException as e:
        log.error(f"Ошибка получения ссылки для {remote_filename}: {e}")
        return None

    if r.status_code != 200:
        log.error(f"Ошибка получения ссылки {remote_filename}: HTTP {r.status_code}")
        return None

    return r.json().get("public_url")


def publish_and_get_public_link(remote_filename: str, token: str,
                                 yandex_dir: str) -> str | None:
    return _publish_and_get_public_link(remote_filename, token, yandex_dir, _Logger())


def upload_file(local_filename: str, remote_filename: str, input_dir: str,
                token: str, yandex_dir: str,
                log: _Logger = None) -> str | None:
    log = log or _Logger()

    try:
        r = requests.get(
            "https://cloud-api.yandex.net/v1/disk/resources/upload",
            headers={"Authorization": f"OAuth {token}"},
            params={"path": f"/{yandex_dir}/{remote_filename}", "overwrite": "true"},
            timeout=15,
        )
    except requests.RequestException as e:
        log.error(f"Сетевая ошибка при получении upload URL для {remote_filename}: {e}")
        return None

    if r.status_code != 200:
        log.error(
            f"Не удалось получить upload URL для {remote_filename}: "
            f"HTTP {r.status_code} — {r.text[:80]}"
        )
        return None

    upload_url = r.json().get("href")
    if not upload_url:
        log.error(f"Пустой upload URL для {remote_filename}")
        return None

    file_path = os.path.join(input_dir, local_filename)
    try:
        with open(file_path, "rb") as f:
            up = requests.put(upload_url, data=f, timeout=120)
    except OSError as e:
        log.error(f"Ошибка чтения файла {local_filename}: {e}")
        return None
    except requests.RequestException as e:
        log.error(f"Сетевая ошибка при загрузке {remote_filename}: {e}")
        return None

    if up.status_code != 201:
        log.error(f"Ошибка загрузки {remote_filename}: HTTP {up.status_code}")
        return None

    log.info(f"Загружен: {remote_filename}")

    public_url = _publish_and_get_public_link(remote_filename, token, yandex_dir, log)
    if public_url:
        log.debug(f"Ссылка: {remote_filename} → {public_url[:60]}…")
    else:
        log.warn(f"Файл загружен, но публичная ссылка не получена: {remote_filename}")
    return public_url


def get_files_to_upload(input_dir: str, mapping_file: str) -> tuple:
    mapping_existed = os.path.exists(mapping_file)

    if mapping_existed:
        with open(mapping_file, "r", encoding="utf-8") as f:
            result = json.load(f)
        mapping = result.get("files", {})
    else:
        mapping = {}
        result = {
            "meta": {
                "yandex_folder":  "",
                "uploaded_at":    datetime.now().strftime("%Y-%m-%d %H:%M"),
                "total_files":    0,
                "uploaded_files": 0,
            },
            "files": mapping,
        }

    files = sorted(
        f for f in os.listdir(input_dir)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    )
    files_to_upload = [f for f in files if f not in mapping]

    return files, files_to_upload, mapping, result, mapping_existed


def read_mapping_info(mapping_file: str) -> dict | None:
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


def _save_mapping(result: dict, mapping_file: str, log: _Logger):
    try:
        with open(mapping_file, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        count = len(result.get("files", {}))
        log.success(f"Маппинг сохранён: {os.path.basename(mapping_file)} ({count} записей)")
    except OSError as e:
        log.error(f"Ошибка сохранения маппинга: {e}")


def upload_all(
    input_dir: str = None,
    token: str = None,
    yandex_dir: str = None,
    mapping_file: str = None,
    max_workers: int = None,
    progress_callback=None,
    log_callback=None,
    cancel_event: threading.Event = None,
) -> dict:
    input_dir    = input_dir    or INPUT_DIR
    token        = token        or TOKEN
    yandex_dir   = yandex_dir   or YANDEX_UPLOAD_DIR
    mapping_file = mapping_file or MAPPING_FILE
    max_workers  = max_workers  or MAX_WORKERS

    log = _Logger(log_callback)

    if not os.path.isdir(input_dir):
        log.error(f"Локальная папка не найдена: {input_dir}")
        if progress_callback:
            progress_callback(0, 0, 0)
        return {"done": 0, "total": 0, "errors": 0}

    folder_status = ensure_folder(yandex_dir, token, log)
    if folder_status == "error":
        log.error(f"Не удалось подготовить папку '{yandex_dir}' на Яндекс Диске")
        if progress_callback:
            progress_callback(0, 0, 0)
        return {"done": 0, "total": 0, "errors": 0}

    files, files_to_upload, mapping, result, mapping_existed = get_files_to_upload(
        input_dir, mapping_file
    )
    total = len(files)

    if mapping_existed:
        log.info(
            f"Маппинг загружен: уже загружено {len(mapping)} из {total} файлов, "
            f"осталось {len(files_to_upload)}"
        )
    else:
        log.info(f"Маппинг не найден, начинаем с нуля. Файлов к загрузке: {total}")

    result["meta"]["yandex_folder"] = yandex_dir
    result["meta"]["total_files"]   = total
    result["meta"]["uploaded_at"]   = datetime.now().strftime("%Y-%m-%d %H:%M")

    done   = len(mapping)
    errors = 0

    if progress_callback:
        with _progress_lock:
            progress_callback(done, total, errors)

    if not files_to_upload:
        log.success("Все файлы уже загружены — ничего не делаем")
        _save_mapping(result, mapping_file, log)
        return {"done": done, "total": total, "errors": errors}

    log.info(f"Запускаем загрузку: {len(files_to_upload)} файлов, {max_workers} потоков")

    executor = None
    try:
        executor = ThreadPoolExecutor(max_workers=max_workers)

        futures = {
            executor.submit(
                upload_file, fn, fn, input_dir, token, yandex_dir, log
            ): fn
            for fn in files_to_upload
        }

        for future in as_completed(futures):
            filename = futures[future]

            if cancel_event and cancel_event.is_set():
                log.warn(f"Загрузка отменена пользователем. Загружено: {done}/{total}")
                break

            try:
                public_url = future.result()
            except Exception as e:
                log.error(f"Исключение при обработке результата {filename}: {e}")
                public_url = None

            if public_url:
                with _mapping_lock:
                    mapping[filename] = public_url
                done += 1
            else:
                log.warn(f"Пропущен (не получена ссылка): {filename}")
                errors += 1

            if progress_callback:
                with _progress_lock:
                    progress_callback(done, total, errors)

        if not (cancel_event and cancel_event.is_set()):
            log.success(f"Загрузка завершена: {done}/{total}, ошибок: {errors}")

    except BaseException as e:
        log.error(f"Критическая ошибка в процессе загрузки: {e}")
        log.warn(f"Успело загрузиться до ошибки: {done}/{total}")

    finally:
        if executor:
            executor.shutdown(wait=False, cancel_futures=True)
        result["meta"]["uploaded_files"] = len(mapping)
        _save_mapping(result, mapping_file, log)

    return {"done": done, "total": total, "errors": errors}


if __name__ == "__main__":
    pass