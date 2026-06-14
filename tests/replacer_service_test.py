import json
import pytest
from unittest.mock import patch, MagicMock, call
import openpyxl
import requests
import replacer_service


# ─────────────────────────────────────────────────────────────────────────────
#  load_mapping
# ─────────────────────────────────────────────────────────────────────────────

def test_load_mapping_missing_file(tmp_path):
    result = replacer_service.load_mapping(str(tmp_path / "mapping.json"))
    assert result is None


def test_load_mapping_returns_files_dict(tmp_path):
    data = {
        "meta": {"yandex_folder": "clock_images"},
        "files": {"a.jpg": "https://ya.ru/a", "b.jpg": "https://ya.ru/b"},
    }
    f = tmp_path / "mapping.json"
    f.write_text(json.dumps(data), encoding="utf-8")

    result = replacer_service.load_mapping(str(f))
    assert result == {"a.jpg": "https://ya.ru/a", "b.jpg": "https://ya.ru/b"}


def test_load_mapping_empty_files(tmp_path):
    data = {"meta": {}, "files": {}}
    f = tmp_path / "mapping.json"
    f.write_text(json.dumps(data), encoding="utf-8")

    result = replacer_service.load_mapping(str(f))
    assert result == {}


# ─────────────────────────────────────────────────────────────────────────────
#  read_mapping_info
# ─────────────────────────────────────────────────────────────────────────────

def test_read_mapping_info_missing(tmp_path):
    result = replacer_service.read_mapping_info(str(tmp_path / "mapping.json"))
    assert result is None


def test_read_mapping_info_valid(tmp_path):
    data = {
        "meta": {
            "yandex_folder": "clock_images",
            "uploaded_at":   "2025-01-01 12:00",
            "total_files":   5,
        },
        "files": {f"img_{i}.jpg": f"https://ya.ru/{i}" for i in range(3)},
    }
    f = tmp_path / "mapping.json"
    f.write_text(json.dumps(data), encoding="utf-8")

    result = replacer_service.read_mapping_info(str(f))
    assert result["uploaded_count"] == 3
    assert result["total_files"]    == 5
    assert result["yandex_folder"]  == "clock_images"
    assert result["uploaded_at"]    == "2025-01-01 12:00"


# ─────────────────────────────────────────────────────────────────────────────
#  read_temp_mapping_info
# ─────────────────────────────────────────────────────────────────────────────

def test_read_temp_mapping_info_missing(tmp_path):
    result = replacer_service.read_temp_mapping_info(str(tmp_path / "temp_mapping.json"))
    assert result is None


def test_read_temp_mapping_info_valid(tmp_path):
    data = {
        "created_at": "2025-06-01 10:00",
        "files": {
            "a.jpg": "https://direct.ya.ru/a",
            "b.jpg": "https://direct.ya.ru/b",
        },
    }
    f = tmp_path / "temp_mapping.json"
    f.write_text(json.dumps(data), encoding="utf-8")

    result = replacer_service.read_temp_mapping_info(str(f))
    assert result["count"]      == 2
    assert result["created_at"] == "2025-06-01 10:00"


# ─────────────────────────────────────────────────────────────────────────────
#  reset_temp_mapping
# ─────────────────────────────────────────────────────────────────────────────

def test_reset_temp_mapping_deletes_file(tmp_path):
    f = tmp_path / "temp_mapping.json"
    f.write_text("{}", encoding="utf-8")
    assert f.exists()

    replacer_service.reset_temp_mapping(str(f))
    assert not f.exists()


def test_reset_temp_mapping_no_file(tmp_path):
    # Не должен падать если файла нет
    replacer_service.reset_temp_mapping(str(tmp_path / "temp_mapping.json"))


# ─────────────────────────────────────────────────────────────────────────────
#  get_file_from_mapper
# ─────────────────────────────────────────────────────────────────────────────

def test_get_file_from_mapper_found():
    files = {"a.jpg": "https://direct.ya.ru/a"}
    assert replacer_service.get_file_from_mapper(files, "a.jpg") == "https://direct.ya.ru/a"


def test_get_file_from_mapper_not_found():
    files = {"a.jpg": "https://direct.ya.ru/a"}
    assert replacer_service.get_file_from_mapper(files, "b.jpg") is None


def test_get_file_from_mapper_empty_dict():
    assert replacer_service.get_file_from_mapper({}, "a.jpg") is None


# ─────────────────────────────────────────────────────────────────────────────
#  get_direct_url
# ─────────────────────────────────────────────────────────────────────────────

def test_get_direct_url_success():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"href": "https://downloader.ya.ru/file.jpg"}

    with patch("replacer_service.requests.get", return_value=mock_resp):
        result = replacer_service.get_direct_url("https://ya.ru/public/abc")

    assert result == "https://downloader.ya.ru/file.jpg"


def test_get_direct_url_api_error():
    mock_resp = MagicMock()
    mock_resp.status_code = 404

    with patch("replacer_service.requests.get", return_value=mock_resp):
        result = replacer_service.get_direct_url("https://ya.ru/public/abc")

    assert result is None


def test_get_direct_url_network_error():
    with patch("replacer_service.requests.get",
               side_effect=requests.RequestException("timeout")):
        result = replacer_service.get_direct_url("https://ya.ru/public/abc")

    assert result is None


def test_get_direct_url_missing_href():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {}

    with patch("replacer_service.requests.get", return_value=mock_resp):
        result = replacer_service.get_direct_url("https://ya.ru/public/abc")

    assert result is None


# ─────────────────────────────────────────────────────────────────────────────
#  get_image_columns
# ─────────────────────────────────────────────────────────────────────────────

def _make_ws_with_headers(*headers):
    """Создаёт лист openpyxl с заданными заголовками в первой строке."""
    wb = openpyxl.Workbook()
    ws = wb.active
    for i, h in enumerate(headers, 1):
        ws.cell(row=1, column=i, value=h)
    return ws


def test_get_image_columns_finds_картинка():
    ws = _make_ws_with_headers("Название", "Картинка1", "Цена", "Картинка2")
    cols = replacer_service.get_image_columns(ws)
    assert "Картинка1" in cols
    assert "Картинка2" in cols
    assert "Название"  not in cols
    assert "Цена"      not in cols


def test_get_image_columns_empty_sheet():
    wb = openpyxl.Workbook()
    ws = wb.active
    cols = replacer_service.get_image_columns(ws)
    assert cols == {}


def test_get_image_columns_no_картинка():
    ws = _make_ws_with_headers("Название", "Цена", "Артикул")
    cols = replacer_service.get_image_columns(ws)
    assert cols == {}


# ─────────────────────────────────────────────────────────────────────────────
#  get_image_cells
# ─────────────────────────────────────────────────────────────────────────────

def test_get_image_cells_extracts_filename():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.cell(row=1, column=1, value="Название")
    ws.cell(row=1, column=2, value="Картинка1")
    ws.cell(row=2, column=1, value="Часы Rolex")
    ws.cell(row=2, column=2, value="https://old.site.ru/images/rolex_001.jpg")

    cells = replacer_service.get_image_cells(ws)

    assert len(cells) == 1
    assert cells[0]["filename"] == "rolex_001.jpg"
    assert cells[0]["url"]      == "https://old.site.ru/images/rolex_001.jpg"
    assert cells[0]["row"]      == 2


def test_get_image_cells_skips_empty_cells():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.cell(row=1, column=1, value="Картинка1")
    ws.cell(row=2, column=1, value=None)  # пустая ячейка
    ws.cell(row=3, column=1, value="https://old.site.ru/images/watch.jpg")

    cells = replacer_service.get_image_cells(ws)

    assert len(cells) == 1
    assert cells[0]["filename"] == "watch.jpg"


def test_get_image_cells_multiple_columns():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.cell(row=1, column=1, value="Картинка1")
    ws.cell(row=1, column=2, value="Картинка2")
    ws.cell(row=2, column=1, value="https://old.site.ru/images/a.jpg")
    ws.cell(row=2, column=2, value="https://old.site.ru/images/b.jpg")

    cells = replacer_service.get_image_cells(ws)

    filenames = {c["filename"] for c in cells}
    assert filenames == {"a.jpg", "b.jpg"}


# ─────────────────────────────────────────────────────────────────────────────
#  replace_cell_url
# ─────────────────────────────────────────────────────────────────────────────

def test_replace_cell_url():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.cell(row=1, column=1, value="https://old.url/photo.jpg")
    cell = ws.cell(row=1, column=1)

    replacer_service.replace_cell_url(cell, "https://new.direct.url/photo.jpg")

    assert cell.value == "https://new.direct.url/photo.jpg"


# ─────────────────────────────────────────────────────────────────────────────
#  replace_all_urls (интеграционный тест с реальным xlsx)
# ─────────────────────────────────────────────────────────────────────────────

def _make_xlsx(path, rows: list[dict]):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.cell(row=1, column=1, value="Название")
    ws.cell(row=1, column=2, value="Картинка1")
    for i, row in enumerate(rows, 2):
        ws.cell(row=i, column=1, value=row.get("name", ""))
        ws.cell(row=i, column=2, value=row.get("img", ""))
    wb.save(str(path))


def _make_temp_mapping(path, files: dict):
    data = {"created_at": "2025-06-01 10:00", "files": files}
    path.write_text(json.dumps(data), encoding="utf-8")


def test_replace_all_urls_replaces_correctly(tmp_path):
    xlsx_path = tmp_path / "output.xlsx"
    temp_path = tmp_path / "temp_mapping.json"

    _make_xlsx(xlsx_path, [
        {"name": "Часы A", "img": "https://old.site/watch_a.jpg"},
        {"name": "Часы B", "img": "https://old.site/watch_b.jpg"},
    ])
    _make_temp_mapping(temp_path, {
        "watch_a.jpg": "https://direct.ya.ru/watch_a.jpg",
        "watch_b.jpg": "https://direct.ya.ru/watch_b.jpg",
    })

    result = replacer_service.replace_all_urls(
        xlsx_file=str(xlsx_path),
        temp_mapping_file=str(temp_path),
    )

    assert result["replaced"] == 2
    assert result["skipped"]  == 0
    assert result["total"]    == 2

    # Проверяем что ссылки реально записались в файл
    wb = openpyxl.load_workbook(str(xlsx_path))
    ws = wb.active
    assert ws.cell(row=2, column=2).value == "https://direct.ya.ru/watch_a.jpg"
    assert ws.cell(row=3, column=2).value == "https://direct.ya.ru/watch_b.jpg"


def test_replace_all_urls_skips_missing_in_mapping(tmp_path):
    xlsx_path = tmp_path / "output.xlsx"
    temp_path = tmp_path / "temp_mapping.json"

    _make_xlsx(xlsx_path, [
        {"name": "Часы A", "img": "https://old.site/watch_a.jpg"},
        {"name": "Часы B", "img": "https://old.site/watch_b.jpg"},  # нет в маппинге
    ])
    _make_temp_mapping(temp_path, {
        "watch_a.jpg": "https://direct.ya.ru/watch_a.jpg",
        # watch_b.jpg отсутствует
    })

    result = replacer_service.replace_all_urls(
        xlsx_file=str(xlsx_path),
        temp_mapping_file=str(temp_path),
    )

    assert result["replaced"] == 1
    assert result["skipped"]  == 1
    assert result["total"]    == 2

    # watch_b.jpg должен остаться со старым URL
    wb = openpyxl.load_workbook(str(xlsx_path))
    ws = wb.active
    assert ws.cell(row=3, column=2).value == "https://old.site/watch_b.jpg"


def test_replace_all_urls_no_temp_mapping(tmp_path):
    xlsx_path = tmp_path / "output.xlsx"
    _make_xlsx(xlsx_path, [{"name": "A", "img": "https://old.site/a.jpg"}])

    result = replacer_service.replace_all_urls(
        xlsx_file=str(xlsx_path),
        temp_mapping_file=str(tmp_path / "nonexistent.json"),
    )

    assert result == {"replaced": 0, "skipped": 0, "total": 0}


def test_replace_all_urls_no_xlsx(tmp_path):
    temp_path = tmp_path / "temp_mapping.json"
    _make_temp_mapping(temp_path, {"a.jpg": "https://direct.ya.ru/a.jpg"})

    result = replacer_service.replace_all_urls(
        xlsx_file=str(tmp_path / "nonexistent.xlsx"),
        temp_mapping_file=str(temp_path),
    )

    assert result == {"replaced": 0, "skipped": 0, "total": 0}


# ─────────────────────────────────────────────────────────────────────────────
#  replace_all (оркестратор — проверяем условия входа)
# ─────────────────────────────────────────────────────────────────────────────

def test_replace_all_no_mapping_file(tmp_path):
    result = replacer_service.replace_all(
        mapping_file=str(tmp_path / "mapping.json"),       # не существует
        temp_mapping_file=str(tmp_path / "temp.json"),
        xlsx_file=str(tmp_path / "output.xlsx"),
    )
    assert result["links"]["done"]    == 0
    assert result["excel"]["replaced"] == 0
    assert result["cancelled"]         is False


def test_replace_all_no_xlsx_file(tmp_path):
    mapping_path = tmp_path / "mapping.json"
    mapping_path.write_text(
        json.dumps({"meta": {}, "files": {"a.jpg": "https://ya.ru/a"}}),
        encoding="utf-8",
    )

    result = replacer_service.replace_all(
        mapping_file=str(mapping_path),
        temp_mapping_file=str(tmp_path / "temp.json"),
        xlsx_file=str(tmp_path / "nonexistent.xlsx"),   # не существует
    )

    assert result["excel"]["replaced"] == 0
    assert result["cancelled"]         is False


def test_replace_all_cancelled(tmp_path):
    import threading

    mapping_path = tmp_path / "mapping.json"
    mapping_path.write_text(
        json.dumps({"meta": {}, "files": {"a.jpg": "https://ya.ru/a"}}),
        encoding="utf-8",
    )
    xlsx_path = tmp_path / "output.xlsx"
    _make_xlsx(xlsx_path, [{"name": "A", "img": "https://old.site/a.jpg"}])

    cancel = threading.Event()
    cancel.set()  # уже отменён до старта

    # Мокаем get_direct_url чтобы не ходить в сеть
    with patch("replacer_service.get_direct_url", return_value=None):
        result = replacer_service.replace_all(
            mapping_file=str(mapping_path),
            temp_mapping_file=str(tmp_path / "temp.json"),
            xlsx_file=str(xlsx_path),
            cancel_event=cancel,
        )

    assert result["cancelled"] is True
    assert result["excel"]["replaced"] == 0
