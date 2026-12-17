"""
Ví dụ tích hợp thẳng hàm generate_voice() vào pipeline xưởng làm video tự động.
Trước khi chạy, hãy cấu hình sẵn Colab URL và giọng mẫu trong config.json hoặc qua voice_gui.py.
"""

from pathlib import Path
from voice_client import generate_voice, load_config


def run_video_voiceover() -> None:
    cfg = load_config()
    scenes = [
        ("scene_001.wav", "Xin chào các bạn, chào mừng đã đến với video mới hôm nay."),
        ("scene_002.wav", "Chỉ cần một giọng mẫu sạch, hệ thống sẽ tự động lồng tiếng cho từng cảnh quay."),
        ("scene_003.wav", "Hãy nhấn đăng ký kênh để không bỏ lỡ những video tiếp theo nhé."),
    ]

    output_dir = Path(cfg["output_dir"]) / "video_demo"
    print(f"🎬 Bắt đầu render {len(scenes)} phân cảnh vào: {output_dir.resolve()}")

    for idx, (filename, narration) in enumerate(scenes, start=1):
        wav_path = generate_voice(
            text=narration,
            output_path=output_dir / filename,
            # Các tham số khác tự động lấy từ config.json (hoặc có thể truyền đè tại đây)
        )
        print(f"  [{idx}/{len(scenes)}] ✅ Đã tạo: {wav_path}")

    print("🏁 Xong! Bạn có thể ghép các file .wav này vào FFmpeg / MoviePy / CapCut.")


if __name__ == "__main__":
    run_video_voiceover()
