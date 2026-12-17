"""
Giao diện Windows (Tkinter) cho F5-TTS Tiếng Việt Client.
Hỗ trợ kiểm tra kết nối Colab, lưu config.json, Single mode (nghe thử ngay),
và Batch mode từ file kịch bản .txt với thanh tiến độ + nút Dừng.
"""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, scrolledtext, ttk
except ImportError:  # pragma: no cover - phòng trường hợp môi trường không có tkinter
    tk = None  # type: ignore[assignment]
    ttk = None  # type: ignore[assignment]
    filedialog = None  # type: ignore[assignment]
    messagebox = None  # type: ignore[assignment]
    scrolledtext = None  # type: ignore[assignment]

try:
    import winsound
except ImportError:
    winsound = None  # type: ignore[assignment]

import voice_client


class VoiceCloningApp:
    """Ứng dụng desktop Windows điều khiển render giọng nói qua Colab API."""

    def __init__(self, root: Any) -> None:
        self.root = root
        self.root.title("F5-TTS Tiếng Việt — Windows Voice Cloning Client")
        self.root.geometry("820x740")
        self.root.minsize(740, 660)

        self.app_dir = Path(__file__).resolve().parent
        self.last_generated_wav: Path | None = None
        self.stop_event = threading.Event()
        self.is_busy = False

        # Nạp cấu hình từ config.json
        cfg = voice_client.load_config(voice_client.CONFIG_FILE)

        self.url_var = tk.StringVar(value=cfg["colab_url"])
        self.ref_audio_var = tk.StringVar(value=cfg["ref_audio_path"])
        self.output_dir_var = tk.StringVar(value=cfg["output_dir"])
        self.speed_var = tk.DoubleVar(value=float(cfg["speed"]))
        self.speed_label_var = tk.StringVar(value=f"{float(cfg['speed']):.2f}x")
        self.conn_status_var = tk.StringVar(value="Chưa kiểm tra kết nối")

        self.single_out_var = tk.StringVar(value="")

        default_script = self.app_dir / "script_sample.txt"
        self.batch_script_var = tk.StringVar(
            value="script_sample.txt" if default_script.is_file() else ""
        )
        self.split_mode_var = tk.StringVar(value="line")
        self.start_index_var = tk.IntVar(value=1)
        self.skip_existing_var = tk.BooleanVar(value=True)

        self.progress_status_var = tk.StringVar(value="Sẵn sàng.")
        self.progress_value_var = tk.DoubleVar(value=0.0)

        self._action_buttons: list[Any] = []
        self._build_ui(initial_ref_text=cfg["ref_text"])

    def _build_ui(self, initial_ref_text: str) -> None:
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(2, weight=1)

        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.grid(row=0, column=0, rowspan=3, sticky="nsew")
        main_frame.columnconfigure(0, weight=1)
        main_frame.rowconfigure(2, weight=1)

        # ------------------------------------------------------------------
        # PHẦN 1: CẤU HÌNH KẾT NỐI & GIỌNG MẪU
        # ------------------------------------------------------------------
        cfg_frame = ttk.LabelFrame(main_frame, text="1. Cấu hình kết nối Colab & Giọng mẫu", padding=10)
        cfg_frame.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        cfg_frame.columnconfigure(1, weight=1)

        # Colab URL
        ttk.Label(cfg_frame, text="Colab URL:").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=3)
        ttk.Entry(cfg_frame, textvariable=self.url_var).grid(row=0, column=1, sticky="ew", pady=3)
        self.btn_test_conn = ttk.Button(cfg_frame, text="Kiểm tra kết nối", command=self._on_test_connection)
        self.btn_test_conn.grid(row=0, column=2, sticky="ew", padx=(6, 0), pady=3)
        self._action_buttons.append(self.btn_test_conn)

        ttk.Label(cfg_frame, textvariable=self.conn_status_var, foreground="#444444").grid(
            row=1, column=1, columnspan=2, sticky="w", pady=(0, 4)
        )

        # File giọng mẫu
        ttk.Label(cfg_frame, text="File giọng mẫu:").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=3)
        ttk.Entry(cfg_frame, textvariable=self.ref_audio_var).grid(row=2, column=1, sticky="ew", pady=3)
        ttk.Button(cfg_frame, text="Chọn file...", command=self._browse_ref_audio).grid(
            row=2, column=2, sticky="ew", padx=(6, 0), pady=3
        )

        # Nội dung giọng mẫu (ref_text)
        ttk.Label(cfg_frame, text="Nội dung mẫu\n(ref_text):").grid(
            row=3, column=0, sticky="nw", padx=(0, 8), pady=3
        )
        self.ref_text_widget = tk.Text(cfg_frame, height=3, wrap="word", font=("Segoe UI", 9))
        self.ref_text_widget.grid(row=3, column=1, columnspan=2, sticky="ew", pady=3)
        self.ref_text_widget.insert("1.0", initial_ref_text)

        # Thư mục xuất
        ttk.Label(cfg_frame, text="Thư mục xuất:").grid(row=4, column=0, sticky="w", padx=(0, 8), pady=3)
        out_row = ttk.Frame(cfg_frame)
        out_row.grid(row=4, column=1, columnspan=2, sticky="ew", pady=3)
        out_row.columnconfigure(0, weight=1)
        ttk.Entry(out_row, textvariable=self.output_dir_var).grid(row=0, column=0, sticky="ew")
        ttk.Button(out_row, text="Chọn thư mục...", command=self._browse_output_dir).grid(
            row=0, column=1, padx=(6, 0)
        )
        ttk.Button(out_row, text="Mở thư mục", command=self._open_output_dir).grid(
            row=0, column=2, padx=(6, 0)
        )

        # Tốc độ & Lưu cấu hình
        ttk.Label(cfg_frame, text="Tốc độ đọc:").grid(row=5, column=0, sticky="w", padx=(0, 8), pady=(6, 0))
        speed_row = ttk.Frame(cfg_frame)
        speed_row.grid(row=5, column=1, columnspan=2, sticky="ew", pady=(6, 0))
        speed_row.columnconfigure(0, weight=1)
        speed_scale = ttk.Scale(
            speed_row,
            from_=0.7,
            to=1.3,
            variable=self.speed_var,
            command=self._on_speed_change,
        )
        speed_scale.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ttk.Label(speed_row, textvariable=self.speed_label_var, width=6).grid(row=0, column=1, padx=(0, 10))
        ttk.Button(speed_row, text="💾 Lưu cấu hình", command=self._on_save_config).grid(row=0, column=2)

        # ------------------------------------------------------------------
        # PHẦN 2: CHẾ ĐỘ TẠO GIỌNG (SINGLE / BATCH)
        # ------------------------------------------------------------------
        notebook = ttk.Notebook(main_frame)
        notebook.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        # --- Tab 1: Single Mode ---
        single_tab = ttk.Frame(notebook, padding=10)
        single_tab.columnconfigure(1, weight=1)
        notebook.add(single_tab, text="  Single Mode (Đọc 1 câu / đoạn)  ")

        ttk.Label(single_tab, text="Văn bản cần đọc:").grid(row=0, column=0, sticky="nw", padx=(0, 8), pady=3)
        self.gen_text_widget = tk.Text(single_tab, height=5, wrap="word", font=("Segoe UI", 10))
        self.gen_text_widget.grid(row=0, column=1, columnspan=2, sticky="ew", pady=3)
        self.gen_text_widget.insert("1.0", "Xin chào các bạn, đây là giọng nói thử nghiệm từ hệ thống AI tiếng Việt.")

        ttk.Label(single_tab, text="Tên file (tùy chọn):").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        single_opt_row = ttk.Frame(single_tab)
        single_opt_row.grid(row=1, column=1, columnspan=2, sticky="ew", pady=4)
        single_opt_row.columnconfigure(0, weight=1)
        ttk.Entry(single_opt_row, textvariable=self.single_out_var).grid(row=0, column=0, sticky="ew")
        ttk.Label(single_opt_row, text="(để trống sẽ tự đặt tên theo giờ)", foreground="#666666").grid(
            row=0, column=1, padx=(8, 0)
        )

        single_btn_row = ttk.Frame(single_tab)
        single_btn_row.grid(row=2, column=1, columnspan=2, sticky="w", pady=(6, 0))
        self.btn_single_run = ttk.Button(
            single_tab, text="🔊 Tạo giọng nói (.wav)", command=self._on_run_single
        )
        self.btn_single_run.grid(in_=single_btn_row, row=0, column=0, padx=(0, 8))
        self.btn_play_last = ttk.Button(
            single_tab, text="▶ Nghe thử", command=self._on_play_last, state="disabled"
        )
        self.btn_play_last.grid(in_=single_btn_row, row=0, column=1)
        self._action_buttons.append(self.btn_single_run)

        # --- Tab 2: Batch Mode ---
        batch_tab = ttk.Frame(notebook, padding=10)
        batch_tab.columnconfigure(1, weight=1)
        notebook.add(batch_tab, text="  Batch Mode (Hàng loạt từ file .txt)  ")

        ttk.Label(batch_tab, text="File kịch bản (.txt):").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(batch_tab, textvariable=self.batch_script_var).grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Button(batch_tab, text="Chọn file .txt...", command=self._browse_script_file).grid(
            row=0, column=2, padx=(6, 0), pady=4
        )

        ttk.Label(batch_tab, text="Cách tách câu:").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        split_row = ttk.Frame(batch_tab)
        split_row.grid(row=1, column=1, columnspan=2, sticky="w", pady=4)
        ttk.Radiobutton(
            split_row, text="Mỗi dòng = 1 file (001.wav, 002.wav...)", variable=self.split_mode_var, value="line"
        ).grid(row=0, column=0, padx=(0, 14))
        ttk.Radiobutton(
            split_row, text="Mỗi đoạn (cách dòng trống) = 1 file", variable=self.split_mode_var, value="paragraph"
        ).grid(row=0, column=1)

        ttk.Label(batch_tab, text="Tùy chọn:").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        opt_row = ttk.Frame(batch_tab)
        opt_row.grid(row=2, column=1, columnspan=2, sticky="w", pady=4)
        ttk.Label(opt_row, text="Bắt đầu từ số:").grid(row=0, column=0, padx=(0, 4))
        ttk.Spinbox(opt_row, from_=1, to=99999, textvariable=self.start_index_var, width=7).grid(
            row=0, column=1, padx=(0, 14)
        )
        ttk.Checkbutton(
            opt_row, text="Bỏ qua file đã có (--skip-existing)", variable=self.skip_existing_var
        ).grid(row=0, column=2)

        batch_btn_row = ttk.Frame(batch_tab)
        batch_btn_row.grid(row=3, column=1, columnspan=2, sticky="w", pady=(8, 0))
        self.btn_batch_run = ttk.Button(batch_tab, text="🚀 Chạy hàng loạt", command=self._on_run_batch)
        self.btn_batch_run.grid(in_=batch_btn_row, row=0, column=0, padx=(0, 8))
        self.btn_batch_stop = ttk.Button(
            batch_tab, text="⏹ Dừng", command=self._on_stop_batch, state="disabled"
        )
        self.btn_batch_stop.grid(in_=batch_btn_row, row=0, column=1)
        self._action_buttons.append(self.btn_batch_run)

        # ------------------------------------------------------------------
        # PHẦN 3: TIẾN ĐỘ & NHẬT KÝ HOẠT ĐỘNG
        # ------------------------------------------------------------------
        log_frame = ttk.LabelFrame(main_frame, text="3. Tiến độ & Nhật ký", padding=10)
        log_frame.grid(row=2, column=0, sticky="nsew")
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(2, weight=1)

        self.progressbar = ttk.Progressbar(
            log_frame, mode="determinate", maximum=100, variable=self.progress_value_var
        )
        self.progressbar.grid(row=0, column=0, sticky="ew", pady=(0, 4))

        ttk.Label(log_frame, textvariable=self.progress_status_var).grid(row=1, column=0, sticky="w", pady=(0, 6))

        self.log_box = scrolledtext.ScrolledText(
            log_frame, height=10, state="disabled", wrap="word", font=("Consolas", 9)
        )
        self.log_box.grid(row=2, column=0, sticky="nsew")

        self._log("Ứng dụng sẵn sàng. Hãy dán link gradio.live từ Colab và bấm 'Lưu cấu hình'.")

    # ------------------------------------------------------------------
    # TIỆN ÍCH GIAO DIỆN & CẤU HÌNH
    # ------------------------------------------------------------------
    def _log(self, msg: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] {msg}\n"

        def _append() -> None:
            self.log_box.configure(state="normal")
            self.log_box.insert("end", line)
            self.log_box.see("end")
            self.log_box.configure(state="disabled")

        self.root.after(0, _append)

    def _set_busy(self, busy: bool, indeterminate: bool = False, allow_stop: bool = False) -> None:
        self.is_busy = busy

        def _update() -> None:
            state = "disabled" if busy else "normal"
            for btn in self._action_buttons:
                btn.configure(state=state)
            self.btn_batch_stop.configure(state="normal" if (busy and allow_stop) else "disabled")

            if busy and indeterminate:
                self.progressbar.configure(mode="indeterminate")
                self.progressbar.start(12)
            else:
                self.progressbar.stop()
                self.progressbar.configure(mode="determinate")

        self.root.after(0, _update)

    def _collect_config(self) -> dict[str, Any]:
        return {
            "colab_url": self.url_var.get().strip(),
            "ref_audio_path": self.ref_audio_var.get().strip(),
            "ref_text": self.ref_text_widget.get("1.0", "end").strip(),
            "output_dir": self.output_dir_var.get().strip() or "output_audio",
            "speed": round(float(self.speed_var.get()), 2),
        }

    def _on_speed_change(self, _value: str) -> None:
        val = round(float(self.speed_var.get()), 2)
        self.speed_label_var.set(f"{val:.2f}x")

    def _browse_ref_audio(self) -> None:
        chosen = filedialog.askopenfilename(
            title="Chọn file giọng mẫu",
            filetypes=[("Audio files", "*.wav *.mp3 *.flac *.ogg"), ("All files", "*.*")],
        )
        if chosen:
            self.ref_audio_var.set(chosen)

    def _browse_output_dir(self) -> None:
        chosen = filedialog.askdirectory(title="Chọn thư mục lưu file .wav")
        if chosen:
            self.output_dir_var.set(chosen)

    def _browse_script_file(self) -> None:
        chosen = filedialog.askopenfilename(
            title="Chọn file kịch bản .txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if chosen:
            self.batch_script_var.set(chosen)

    def _open_output_dir(self) -> None:
        out_dir = Path(self.output_dir_var.get().strip() or "output_audio")
        out_dir.mkdir(parents=True, exist_ok=True)
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(out_dir.resolve()))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(out_dir.resolve())])
            else:
                subprocess.Popen(["xdg-open", str(out_dir.resolve())])
        except Exception as exc:
            messagebox.showerror("Lỗi", f"Không thể mở thư mục: {exc}")

    def _on_save_config(self) -> None:
        try:
            cfg = self._collect_config()
            saved = voice_client.save_config(cfg)
            self._log(f"💾 Đã lưu cấu hình vào {saved.name}.")
            messagebox.showinfo("Thành công", f"Đã lưu cấu hình vào:\n{saved}")
        except Exception as exc:
            messagebox.showerror("Lỗi lưu cấu hình", str(exc))

    # ------------------------------------------------------------------
    # TÁC VỤ NỀN (WORKER THREADS)
    # ------------------------------------------------------------------
    def _on_test_connection(self) -> None:
        if self.is_busy:
            return
        url = self.url_var.get().strip()
        self.conn_status_var.set("Đang kiểm tra kết nối...")
        self.progress_status_var.set("Đang kiểm tra kết nối Colab Server...")
        self._set_busy(True, indeterminate=True)
        self._log(f"🔌 Đang kiểm tra kết nối tới: {url}")

        def _worker() -> None:
            try:
                msg = voice_client.test_connection(url)
                self._log(f"✅ {msg}")
                self.root.after(0, lambda: self.conn_status_var.set("🟢 Kết nối thành công (/predict sẵn sàng)"))
                self.root.after(0, lambda: self.progress_status_var.set("Kết nối ổn định."))
            except Exception as exc:
                self._log(f"❌ Lỗi kết nối: {exc}")
                self.root.after(0, lambda: self.conn_status_var.set("🔴 Kết nối thất bại"))
                self.root.after(0, lambda: self.progress_status_var.set("Kiểm tra kết nối thất bại."))
                self.root.after(0, lambda err=str(exc): messagebox.showerror("Lỗi kết nối", err))
            finally:
                self._set_busy(False)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_run_single(self) -> None:
        if self.is_busy:
            return
        cfg = self._collect_config()
        gen_text = self.gen_text_widget.get("1.0", "end").strip()
        out_name = self.single_out_var.get().strip() or None

        self._set_busy(True, indeterminate=True)
        self.progress_status_var.set("Đang gửi yêu cầu lên Colab GPU Server...")
        self._log(f"🎙️ Single mode: đang render \"{gen_text[:60]}{'...' if len(gen_text) > 60 else ''}\"")

        def _worker() -> None:
            start = time.perf_counter()
            try:
                out_path = voice_client.generate_voice(
                    text=gen_text,
                    output_path=out_name,
                    colab_url=cfg["colab_url"],
                    ref_audio_path=cfg["ref_audio_path"],
                    ref_text=cfg["ref_text"],
                    speed=cfg["speed"],
                    output_dir=cfg["output_dir"],
                )
                elapsed = time.perf_counter() - start
                self.last_generated_wav = out_path
                self._log(f"✅ Hoàn thành ({elapsed:.1f}s): {out_path.resolve()}")
                self.root.after(0, lambda: self.progress_status_var.set(f"Xong: {out_path.name} ({elapsed:.1f}s)"))
                self.root.after(0, lambda: self.progress_value_var.set(100.0))
                self.root.after(0, lambda: self.btn_play_last.configure(state="normal"))
            except Exception as exc:
                self._log(f"❌ Lỗi Single mode: {exc}")
                self.root.after(0, lambda: self.progress_status_var.set("Render thất bại."))
                self.root.after(0, lambda err=str(exc): messagebox.showerror("Lỗi tạo giọng nói", err))
            finally:
                self._set_busy(False)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_play_last(self) -> None:
        if not self.last_generated_wav or not self.last_generated_wav.is_file():
            messagebox.showinfo("Thông báo", "Chưa có file âm thanh nào được tạo.")
            return
        wav_path = str(self.last_generated_wav.resolve())
        try:
            if winsound is not None:
                winsound.PlaySound(wav_path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            elif hasattr(os, "startfile"):
                os.startfile(wav_path)  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["afplay", wav_path])
            else:
                subprocess.Popen(["xdg-open", wav_path])
        except Exception as exc:
            messagebox.showerror("Lỗi phát âm thanh", f"Không thể phát file {wav_path}: {exc}")

    def _on_run_batch(self) -> None:
        if self.is_busy:
            return
        cfg = self._collect_config()
        script_file = self.batch_script_var.get().strip()
        if not script_file:
            messagebox.showwarning("Thiếu file kịch bản", "Vui lòng chọn file kịch bản .txt.")
            return

        split_mode = self.split_mode_var.get()
        start_idx = max(1, int(self.start_index_var.get()))
        skip_existing = bool(self.skip_existing_var.get())

        self.stop_event.clear()
        self.progress_value_var.set(0.0)
        self.progress_status_var.set("Đang chuẩn bị chạy hàng loạt...")
        self._set_busy(True, indeterminate=False, allow_stop=True)
        self._log(f"🚀 Batch mode bắt đầu: {script_file} (split={split_mode})")

        def _on_progress(current: int, total: int, status: str, message: str) -> None:
            pct = (current / total * 100.0) if total > 0 else 0.0
            self._log(f"[{current}/{total}] {message}")
            self.root.after(0, lambda p=pct: self.progress_value_var.set(p))
            self.root.after(
                0,
                lambda c=current, t=total, m=message: self.progress_status_var.set(f"[{c}/{t}] {m}"),
            )

        def _worker() -> None:
            start = time.perf_counter()
            try:
                paths = voice_client.generate_batch(
                    script_path=script_file,
                    output_dir=cfg["output_dir"],
                    split_mode=split_mode,
                    start_index=start_idx,
                    skip_existing=skip_existing,
                    colab_url=cfg["colab_url"],
                    ref_audio_path=cfg["ref_audio_path"],
                    ref_text=cfg["ref_text"],
                    speed=cfg["speed"],
                    on_progress=_on_progress,
                    stop_event=self.stop_event,
                )
                elapsed = time.perf_counter() - start
                if paths:
                    self.last_generated_wav = paths[-1]
                    self.root.after(0, lambda: self.btn_play_last.configure(state="normal"))
                summary = f"Hoàn tất batch: {len(paths)} file ({elapsed:.1f}s)."
                self._log(f"🏁 {summary}")
                self.root.after(0, lambda: self.progress_status_var.set(summary))
            except Exception as exc:
                self._log(f"❌ Lỗi Batch mode: {exc}")
                self.root.after(0, lambda: self.progress_status_var.set("Batch dừng do lỗi."))
                self.root.after(0, lambda err=str(exc): messagebox.showerror("Lỗi chạy hàng loạt", err))
            finally:
                self._set_busy(False)

        threading.Thread(target=_worker, daemon=True).start()

    def _on_stop_batch(self) -> None:
        if self.is_busy and not self.stop_event.is_set():
            self.stop_event.set()
            self._log("⏹ Đang gửi yêu cầu dừng sau câu hiện tại...")
            self.progress_status_var.set("Đang dừng sau câu hiện tại...")


def main() -> int:
    if tk is None:
        print(
            "❌ Không tìm thấy thư viện Tkinter trong bản Python này. "
            "Trên Windows, hãy cài lại Python từ python.org và tích chọn tcl/tk.",
            file=sys.stderr,
        )
        return 1

    os.chdir(Path(__file__).resolve().parent)
    root = tk.Tk()
    VoiceCloningApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
