"""
Client Python chạy trên Windows kết nối tới F5-TTS Server trên Google Colab.

Có thể dùng trực tiếp qua dòng lệnh (Single mode / Batch mode), qua giao diện GUI
(`voice_gui.py`), hoặc import trực tiếp vào pipeline dựng video:
    from voice_client import generate_voice, generate_batch
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

try:
    from gradio_client import Client, handle_file
except ImportError as exc:  # pragma: no cover - chỉ xảy ra khi chưa cài dependencies
    raise ImportError(
        "Chưa cài đặt 'gradio_client'. Vui lòng chạy setup_windows.bat hoặc: pip install -r requirements.txt"
    ) from exc


# ==============================================================================
# CẤU HÌNH MẶC ĐỊNH & NẠP TỪ config.json
# ==============================================================================
CONFIG_FILE = Path(__file__).with_name("config.json")

_BUILTIN_DEFAULTS: dict[str, Any] = {
    "colab_url": "https://YOUR-LINK.gradio.live",
    "ref_audio_path": r"samples\adam_sample.wav",
    "ref_text": "nhập chính xác nội dung lời thoại của file giọng mẫu adam_sample.wav tại đây",
    "output_dir": r"output_audio",
    "speed": 1.0,
    "max_retries": 3,
    "retry_delay": 3.0,
}


def load_config(config_path: str | Path = CONFIG_FILE) -> dict[str, Any]:
    """Đọc cấu hình từ file JSON và gộp với giá trị mặc định."""
    cfg = dict(_BUILTIN_DEFAULTS)
    path = Path(config_path)
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
            if isinstance(raw, dict):
                for key in _BUILTIN_DEFAULTS:
                    if key in raw and raw[key] is not None:
                        cfg[key] = raw[key]
        except Exception as exc:
            print(f"⚠️ Không đọc được file cấu hình {path}: {exc}. Dùng cấu hình mặc định.", file=sys.stderr)

    cfg["colab_url"] = str(cfg["colab_url"])
    cfg["ref_audio_path"] = str(cfg["ref_audio_path"])
    cfg["ref_text"] = str(cfg["ref_text"])
    cfg["output_dir"] = str(cfg["output_dir"])
    cfg["speed"] = float(cfg["speed"])
    cfg["max_retries"] = int(cfg["max_retries"])
    cfg["retry_delay"] = float(cfg["retry_delay"])
    return cfg


def _apply_globals_from_config(cfg: dict[str, Any]) -> None:
    """Cập nhật các biến cấu hình toàn cục trong module từ dict cấu hình."""
    global COLAB_URL, REF_AUDIO_PATH, REF_TEXT, OUTPUT_DIR, DEFAULT_SPEED, MAX_RETRIES, RETRY_DELAY
    COLAB_URL = str(cfg["colab_url"])
    REF_AUDIO_PATH = str(cfg["ref_audio_path"])
    REF_TEXT = str(cfg["ref_text"])
    OUTPUT_DIR = str(cfg["output_dir"])
    DEFAULT_SPEED = float(cfg["speed"])
    MAX_RETRIES = int(cfg["max_retries"])
    RETRY_DELAY = float(cfg["retry_delay"])


def save_config(data: dict[str, Any], config_path: str | Path = CONFIG_FILE) -> Path:
    """Lưu cấu hình ra file JSON (UTF-8) và cập nhật biến cấu hình đang chạy."""
    path = Path(config_path)
    merged = load_config(path) if path.is_file() else dict(_BUILTIN_DEFAULTS)
    for key in _BUILTIN_DEFAULTS:
        if key in data and data[key] is not None:
            merged[key] = data[key]

    merged["speed"] = float(merged["speed"])
    merged["max_retries"] = int(merged["max_retries"])
    merged["retry_delay"] = float(merged["retry_delay"])

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    _apply_globals_from_config(merged)
    return path


# Nạp cấu hình ngay khi import module
_INITIAL_CFG = load_config(CONFIG_FILE)
COLAB_URL: str = _INITIAL_CFG["colab_url"]
REF_AUDIO_PATH: str = _INITIAL_CFG["ref_audio_path"]
REF_TEXT: str = _INITIAL_CFG["ref_text"]
OUTPUT_DIR: str = _INITIAL_CFG["output_dir"]
DEFAULT_SPEED: float = _INITIAL_CFG["speed"]
MAX_RETRIES: int = _INITIAL_CFG["max_retries"]
RETRY_DELAY: float = _INITIAL_CFG["retry_delay"]


# Cache kết nối Gradio Client theo URL để tái sử dụng trong batch / pipeline
_CLIENT_CACHE: dict[str, Client] = {}


def _configure_console_utf8() -> None:
    """Đảm bảo terminal Windows (cmd/PowerShell) in tiếng Việt có dấu không bị lỗi font."""
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _normalize_url(colab_url: str) -> str:
    """Chuẩn hóa và kiểm tra tính hợp lệ của Colab Gradio URL."""
    url = (colab_url or "").strip().rstrip("/")
    if not url or "YOUR-LINK" in url:
        raise ValueError(
            "Chưa cấu hình COLAB_URL. Hãy dán link https://xxxx.gradio.live từ Colab "
            "vào config.json / giao diện GUI hoặc truyền qua tham số --url."
        )
    if not (url.startswith("http://") or url.startswith("https://")):
        raise ValueError(f"COLAB_URL không hợp lệ (cần bắt đầu bằng http:// hoặc https://): {url}")
    return url


def _get_client(colab_url: str, force_new: bool = False) -> Client:
    """Lấy Gradio Client từ cache hoặc khởi tạo kết nối mới tới server Colab."""
    url = _normalize_url(colab_url)
    if force_new or url not in _CLIENT_CACHE:
        _CLIENT_CACHE[url] = Client(url)
    return _CLIENT_CACHE[url]


def _drop_cached_client(colab_url: str) -> None:
    """Xóa client bị lỗi khỏi cache để lần retry sau tự kết nối lại."""
    url = (colab_url or "").strip().rstrip("/")
    _CLIENT_CACHE.pop(url, None)


def test_connection(colab_url: str | None = None) -> str:
    """
    Kiểm tra kết nối tới Colab Gradio Server và xác nhận endpoint /predict hoạt động.

    Trả về:
        str: Thông báo kết nối thành công.
    """
    target_url = COLAB_URL if colab_url is None else colab_url
    clean_url = _normalize_url(target_url)

    try:
        client = _get_client(clean_url, force_new=True)
        if hasattr(client, "view_api"):
            api_info = client.view_api(return_format="dict")
            if isinstance(api_info, dict):
                endpoints = api_info.get("named_endpoints") or {}
                if endpoints and "/predict" not in endpoints:
                    raise RuntimeError("Server đã kết nối nhưng không tìm thấy endpoint /predict.")
        return f"Kết nối thành công tới {clean_url} (endpoint /predict sẵn sàng)."
    except (ValueError, RuntimeError):
        _drop_cached_client(clean_url)
        raise
    except Exception as exc:
        _drop_cached_client(clean_url)
        raise RuntimeError(f"Không thể kết nối tới Colab Server ({clean_url}): {exc}") from exc


def _extract_audio_path(result: Any) -> Path:
    """Trích xuất đường dẫn file âm thanh do gradio_client tải về máy local."""
    item = result
    if isinstance(item, (tuple, list)):
        if not item:
            raise RuntimeError("Server trả về kết quả rỗng.")
        item = item[0]

    if isinstance(item, dict):
        candidate = item.get("path") or item.get("name") or item.get("url")
    else:
        candidate = item

    if not candidate:
        raise RuntimeError(f"Không trích xuất được đường dẫn file âm thanh từ phản hồi: {result!r}")

    path = Path(str(candidate))
    if not path.is_file():
        raise RuntimeError(f"File âm thanh do client tải về không tồn tại trên ổ đĩa: {path}")
    return path


def _validate_inputs(
    text: str,
    colab_url: str,
    ref_audio_path: str | Path,
    ref_text: str,
    speed: float,
    max_retries: int,
) -> tuple[str, Path, str, float, int]:
    """Kiểm tra toàn bộ tham số đầu vào trước khi gọi API."""
    clean_url = _normalize_url(colab_url)

    if not text or not str(text).strip():
        raise ValueError("Văn bản cần đọc (text) không được để trống.")

    if not ref_text or not str(ref_text).strip():
        raise ValueError(
            "Thiếu REF_TEXT (lời thoại chuẩn của file giọng mẫu). "
            "Cần nhập chính xác nội dung file mẫu để khớp dấu tiếng Việt."
        )

    ref_path = Path(ref_audio_path)
    if not ref_path.is_file():
        raise FileNotFoundError(
            f"Không tìm thấy file giọng mẫu tại: {ref_path.resolve()} "
            "(hãy kiểm tra lại ref_audio_path trong config.json hoặc tham số --ref-audio)."
        )

    try:
        speed_val = float(speed)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Giá trị speed không hợp lệ: {speed}") from exc

    if not (0.7 <= speed_val <= 1.3):
        raise ValueError(f"Tốc độ đọc (speed={speed_val}) phải nằm trong khoảng 0.7 đến 1.3.")

    retries_val = max(1, int(max_retries))
    return clean_url, ref_path, str(ref_text).strip(), speed_val, retries_val


def _resolve_output_path(output_path: str | Path | None, output_dir: str | Path) -> Path:
    """Xác định đường dẫn file .wav đích trên Windows và tự tạo thư mục cha."""
    base_dir = Path(output_dir)
    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        final_path = base_dir / f"voice_{timestamp}.wav"
    else:
        candidate = Path(output_path)
        # Nếu chỉ truyền tên file (vd: "intro.wav"), tự lưu vào thư mục OUTPUT_DIR
        if not candidate.is_absolute() and candidate.parent == Path("."):
            final_path = base_dir / candidate
        else:
            final_path = candidate
        if not final_path.suffix:
            final_path = final_path.with_suffix(".wav")

    final_path.parent.mkdir(parents=True, exist_ok=True)
    return final_path


def generate_voice(
    text: str,
    output_path: str | Path | None = None,
    *,
    colab_url: str | None = None,
    ref_audio_path: str | Path | None = None,
    ref_text: str | None = None,
    speed: float | None = None,
    output_dir: str | Path | None = None,
    max_retries: int | None = None,
    retry_delay: float | None = None,
    client: Client | None = None,
) -> Path:
    """
    Gửi 1 đoạn văn bản lên Google Colab Server để render giọng nói và tải file .wav về máy.
    Hàm này thiết kế để có thể import thẳng vào pipeline dựng video tự động.

    Các tham số nếu để None sẽ tự động lấy từ cấu hình hiện tại (config.json).

    Trả về:
        Path: Đường dẫn tới file .wav đã lưu trên máy.
    """
    resolved_url = COLAB_URL if colab_url is None else colab_url
    resolved_ref_audio = REF_AUDIO_PATH if ref_audio_path is None else ref_audio_path
    resolved_ref_text = REF_TEXT if ref_text is None else ref_text
    resolved_speed = DEFAULT_SPEED if speed is None else speed
    resolved_output_dir = OUTPUT_DIR if output_dir is None else output_dir
    resolved_retries = MAX_RETRIES if max_retries is None else max_retries
    resolved_delay = RETRY_DELAY if retry_delay is None else retry_delay

    clean_url, ref_path, clean_ref_text, speed_val, retries_val = _validate_inputs(
        text=text,
        colab_url=resolved_url,
        ref_audio_path=resolved_ref_audio,
        ref_text=resolved_ref_text,
        speed=resolved_speed,
        max_retries=resolved_retries,
    )
    final_path = _resolve_output_path(output_path=output_path, output_dir=resolved_output_dir)

    last_error: Exception | None = None

    for attempt in range(1, retries_val + 1):
        try:
            active_client = client if client is not None else _get_client(clean_url, force_new=(attempt > 1))
            result = active_client.predict(
                ref_audio=handle_file(str(ref_path)),
                ref_text=clean_ref_text,
                gen_text=str(text).strip(),
                speed=speed_val,
                api_name="/predict",
            )
            downloaded_wav = _extract_audio_path(result)
            shutil.copy2(downloaded_wav, final_path)

            # Kiểm tra file .wav tải về hợp lệ (header WAV chuẩn tối thiểu 44 bytes)
            if not final_path.is_file() or final_path.stat().st_size <= 44:
                raise RuntimeError(f"File .wav nhận về bị rỗng hoặc lỗi kích thước: {final_path}")

            return final_path

        except (ValueError, FileNotFoundError, KeyboardInterrupt):
            raise
        except Exception as exc:
            last_error = exc
            if client is None:
                _drop_cached_client(clean_url)

            if attempt < retries_val:
                wait_sec = float(resolved_delay) * (2 ** (attempt - 1))
                print(
                    f"⚠️ Kết nối/render thất bại (lần {attempt}/{retries_val}): {exc}. "
                    f"Thử lại sau {wait_sec:.1f}s..."
                )
                time.sleep(wait_sec)

    raise RuntimeError(
        f"Không thể tạo giọng nói sau {retries_val} lần thử. Lỗi cuối cùng: {last_error}"
    ) from last_error


def load_script_entries(script_path: str | Path, split_mode: str = "line") -> list[str]:
    """
    Đọc file kịch bản .txt (UTF-8) thành danh sách các câu thoại.

    Args:
        script_path: Đường dẫn tới file kịch bản .txt.
        split_mode: 'line' (mỗi dòng là 1 câu) hoặc 'paragraph' (mỗi đoạn cách dòng trống là 1 câu).
    """
    path = Path(script_path)
    if not path.is_file():
        raise FileNotFoundError(f"Không tìm thấy file kịch bản: {path.resolve()}")

    if split_mode not in ("line", "paragraph"):
        raise ValueError(f"split_mode không hợp lệ: {split_mode}. Chỉ hỗ trợ 'line' hoặc 'paragraph'.")

    raw_text = path.read_text(encoding="utf-8-sig")

    if split_mode == "line":
        entries = [line.strip() for line in raw_text.splitlines() if line.strip()]
        return entries

    # Chế độ paragraph: các dòng liên tiếp gộp thành 1 đoạn, ngăn cách bằng dòng trống
    entries = []
    buffer: list[str] = []
    for line in raw_text.splitlines():
        stripped = line.strip()
        if stripped:
            buffer.append(stripped)
        elif buffer:
            entries.append(" ".join(buffer))
            buffer.clear()
    if buffer:
        entries.append(" ".join(buffer))
    return entries


def generate_batch(
    script_path: str | Path,
    *,
    output_dir: str | Path | None = None,
    split_mode: str = "line",
    start_index: int = 1,
    skip_existing: bool = False,
    colab_url: str | None = None,
    ref_audio_path: str | Path | None = None,
    ref_text: str | None = None,
    speed: float | None = None,
    max_retries: int | None = None,
    retry_delay: float | None = None,
    on_progress: Callable[[int, int, str, str], None] | None = None,
    stop_event: threading.Event | None = None,
) -> list[Path]:
    """
    Đọc file kịch bản .txt và tự động gọi API render lần lượt thành 001.wav, 002.wav, ...

    Tham số nâng cao cho GUI / Pipeline:
        on_progress: Callback (current, total, status, message) với status in
                     {'start', 'done', 'skip', 'error', 'stopped'}.
        stop_event: threading.Event để dừng batch an toàn giữa các câu.
    """
    resolved_url = COLAB_URL if colab_url is None else colab_url
    resolved_ref_audio = REF_AUDIO_PATH if ref_audio_path is None else ref_audio_path
    resolved_ref_text = REF_TEXT if ref_text is None else ref_text
    resolved_speed = DEFAULT_SPEED if speed is None else speed
    resolved_output_dir = OUTPUT_DIR if output_dir is None else output_dir
    resolved_retries = MAX_RETRIES if max_retries is None else max_retries
    resolved_delay = RETRY_DELAY if retry_delay is None else retry_delay

    entries = load_script_entries(script_path, split_mode=split_mode)
    if not entries:
        print(f"⚠️ File kịch bản '{script_path}' không có nội dung nào để đọc.")
        return []

    # Kiểm tra cấu hình cơ bản ngay từ đầu trước khi chạy hàng loạt
    _validate_inputs(
        text=entries[0],
        colab_url=resolved_url,
        ref_audio_path=resolved_ref_audio,
        ref_text=resolved_ref_text,
        speed=resolved_speed,
        max_retries=resolved_retries,
    )

    out_folder = Path(resolved_output_dir)
    out_folder.mkdir(parents=True, exist_ok=True)

    total = len(entries)
    generated_paths: list[Path] = []
    skipped_count = 0
    failed_items: list[tuple[int, str, str]] = []
    stopped_early = False
    batch_start = time.perf_counter()

    print(f"🚀 Bắt đầu batch {total} câu thoại -> lưu vào: {out_folder.resolve()}")
    print("-" * 70)

    for offset, line_text in enumerate(entries):
        step = offset + 1
        if stop_event is not None and stop_event.is_set():
            stopped_early = True
            msg = f"Đã dừng theo yêu cầu tại câu {step}/{total}."
            print(f"⏹ {msg}")
            if on_progress is not None:
                on_progress(offset, total, "stopped", msg)
            break

        file_idx = start_index + offset
        filename = f"{file_idx:03d}.wav"
        target_file = out_folder / filename
        preview = line_text if len(line_text) <= 60 else line_text[:57] + "..."

        if skip_existing and target_file.is_file() and target_file.stat().st_size > 44:
            msg = f"Bỏ qua {filename} (đã tồn tại): \"{preview}\""
            print(f"[{step}/{total}] ⏭️ {msg}")
            generated_paths.append(target_file)
            skipped_count += 1
            if on_progress is not None:
                on_progress(step, total, "skip", msg)
            continue

        start_msg = f"Đang render {filename}: \"{preview}\""
        print(f"[{step}/{total}] 🎙️ {start_msg}")
        if on_progress is not None:
            on_progress(step, total, "start", start_msg)

        item_start = time.perf_counter()
        try:
            saved_path = generate_voice(
                text=line_text,
                output_path=target_file,
                colab_url=resolved_url,
                ref_audio_path=resolved_ref_audio,
                ref_text=resolved_ref_text,
                speed=resolved_speed,
                output_dir=out_folder,
                max_retries=resolved_retries,
                retry_delay=resolved_delay,
            )
            elapsed = time.perf_counter() - item_start
            done_msg = f"Đã lưu {saved_path.name} ({elapsed:.1f}s)"
            print(f"          ✅ {done_msg}")
            generated_paths.append(saved_path)
            if on_progress is not None:
                on_progress(step, total, "done", done_msg)
        except Exception as exc:
            elapsed = time.perf_counter() - item_start
            err_msg = f"Lỗi {filename} sau {elapsed:.1f}s: {exc}"
            print(f"          ❌ {err_msg}")
            failed_items.append((file_idx, filename, str(exc)))
            if on_progress is not None:
                on_progress(step, total, "error", err_msg)

    total_elapsed = time.perf_counter() - batch_start
    success_new = len(generated_paths) - skipped_count
    status_label = "Đã tạm dừng batch" if stopped_early else "Hoàn tất batch"
    print("-" * 70)
    print(
        f"🏁 {status_label} trong {total_elapsed:.1f}s | "
        f"Thành công mới: {success_new} | Bỏ qua: {skipped_count} | Lỗi: {len(failed_items)}"
    )
    if failed_items:
        print("Danh sách câu bị lỗi:")
        for idx, fname, err in failed_items:
            print(f"  - Dòng #{idx} ({fname}): {err}")

    return generated_paths


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Windows Client gọi API F5-TTS Tiếng Việt trên Google Colab.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Ví dụ sử dụng:\n"
            '  python voice_client.py single "Xin chào các bạn đến với kênh của mình"\n'
            '  python voice_client.py single "Câu thoại test" --output intro.wav --speed 1.05\n'
            "  python voice_client.py batch script_sample.txt --output-dir output_audio\n"
            "  python voice_client.py batch kich_ban.txt --split paragraph --skip-existing\n"
        ),
    )

    subparsers = parser.add_subparsers(dest="mode", required=True, help="Chọn chế độ chạy")

    # Tham số dùng chung cho cả 2 mode (mặc định None để ưu tiên --config nếu không truyền cờ)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", default=str(CONFIG_FILE), help="Đường dẫn file config.json")
    common.add_argument("--url", default=None, help="Public URL gradio.live từ Google Colab")
    common.add_argument("--ref-audio", default=None, help="Đường dẫn file giọng mẫu (.wav/.mp3)")
    common.add_argument("--ref-text", default=None, help="Nội dung chính xác của file giọng mẫu")
    common.add_argument("--output-dir", default=None, help="Thư mục lưu file .wav đầu ra")
    common.add_argument("--speed", type=float, default=None, help="Tốc độ đọc (0.7 - 1.3)")
    common.add_argument("--retries", type=int, default=None, help="Số lần thử lại khi rớt mạng")

    # Single mode
    single_parser = subparsers.add_parser("single", parents=[common], help="Render 1 đoạn văn bản bất kỳ")
    single_parser.add_argument("text", help="Nội dung tiếng Việt cần chuyển thành giọng nói")
    single_parser.add_argument("--output", default=None, help="Tên file hoặc đường dẫn file .wav đầu ra")

    # Batch mode
    batch_parser = subparsers.add_parser("batch", parents=[common], help="Render hàng loạt từ file kịch bản .txt")
    batch_parser.add_argument("script_file", help="Đường dẫn tới file kịch bản .txt")
    batch_parser.add_argument(
        "--split",
        choices=["line", "paragraph"],
        default="line",
        help="Cách tách câu thoại: 'line' (mỗi dòng) hoặc 'paragraph' (mỗi đoạn cách dòng trống)",
    )
    batch_parser.add_argument("--start-index", type=int, default=1, help="Số thứ tự bắt đầu (mặc định 1 -> 001.wav)")
    batch_parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Bỏ qua file 00x.wav đã tồn tại để chạy tiếp khi bị gián đoạn",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_console_utf8()
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    url = args.url if args.url is not None else cfg["colab_url"]
    ref_audio = args.ref_audio if args.ref_audio is not None else cfg["ref_audio_path"]
    ref_text = args.ref_text if args.ref_text is not None else cfg["ref_text"]
    output_dir = args.output_dir if args.output_dir is not None else cfg["output_dir"]
    speed = args.speed if args.speed is not None else cfg["speed"]
    retries = args.retries if args.retries is not None else cfg["max_retries"]
    retry_delay = cfg["retry_delay"]

    try:
        if args.mode == "single":
            print("🎙️ Đang gửi yêu cầu render giọng nói lên Colab Server...")
            start = time.perf_counter()
            out_path = generate_voice(
                text=args.text,
                output_path=args.output,
                colab_url=url,
                ref_audio_path=ref_audio,
                ref_text=ref_text,
                speed=speed,
                output_dir=output_dir,
                max_retries=retries,
                retry_delay=retry_delay,
            )
            elapsed = time.perf_counter() - start
            print(f"✅ Hoàn thành ({elapsed:.1f}s)! File âm thanh đã lưu tại: {out_path.resolve()}")
            return 0

        if args.mode == "batch":
            results = generate_batch(
                script_path=args.script_file,
                output_dir=output_dir,
                split_mode=args.split,
                start_index=args.start_index,
                skip_existing=args.skip_existing,
                colab_url=url,
                ref_audio_path=ref_audio,
                ref_text=ref_text,
                speed=speed,
                max_retries=retries,
                retry_delay=retry_delay,
            )
            return 0 if results else 1

    except (ValueError, FileNotFoundError, RuntimeError) as exc:
        print(f"❌ Lỗi: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\n⛔ Đã dừng bởi người dùng.", file=sys.stderr)
        return 130

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
