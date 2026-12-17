# 🎙️ AI Voice Cloning Tiếng Việt (Client–Server với F5-TTS)

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Trungtd1352/Webflow/blob/main/colab_voice_server.ipynb)

👉 **Mở Server Colab 1-Click:** [Bấm vào đây để mở `colab_voice_server.ipynb` trên Google Colab](https://colab.research.google.com/github/Trungtd1352/Webflow/blob/main/colab_voice_server.ipynb)

Bộ công cụ chuyển văn bản thành giọng nói tiếng Việt (Text-to-Speech & Voice Cloning) sử dụng checkpoint **`hynt/F5-TTS-Vietnamese-ViVoice`** theo mô hình **Client–Server**:

- **Server (`colab_voice_server.ipynb`):** Chạy trên **Google Colab Pro (GPU)**, tự cài thư viện, tải model (cache vào Google Drive) và mở API công khai qua Gradio (`*.gradio.live/predict`).
- **Client Windows (`voice_gui.py` & `voice_client.py`):** Cài đặt chỉ bằng 1 lần bấm đúp `setup_windows.bat`, có **giao diện Desktop tiếng Việt**, nút **Nghe thử**, **Single mode**, **Batch mode** (kéo-thả file `.txt` vào `run_batch.bat` để xuất `001.wav`, `002.wav`...), và hàm `generate_voice()` để import thẳng vào pipeline dựng video tự động.

---

## Khởi chạy nhanh trong 3 bước

### Bước 1: Mở Server trên Google Colab Pro (1-Click)
1. Bấm nút **Open in Colab** ở đầu trang (hoặc mở link: `https://colab.research.google.com/github/Trungtd1352/Webflow/blob/main/colab_voice_server.ipynb`).
2. Vào **Runtime -> Change runtime type**, chọn **Hardware accelerator: GPU** (T4, L4 hoặc A100), nhấn **Save**.
3. Chạy cell duy nhất trong notebook và cấp quyền Google Drive (lần đầu tải model về `MyDrive/F5_TTS_Vietnamese/model/`, các lần sau dùng lại ngay).
   - *(Mẹo)* Bạn có thể bỏ sẵn file `adam_sample.wav` vào `MyDrive/F5_TTS_Vietnamese/adam_sample.wav` trên Drive.
4. Khi thấy dòng **`Running on public URL: https://xxxxxxxx.gradio.live`**, copy đường dẫn này (giữ nguyên tab Colab đang chạy).

### Bước 2: Cài đặt trên Windows (chỉ làm 1 lần)
1. Tải toàn bộ thư mục này về Windows (**Code -> Download ZIP** rồi giải nén, hoặc chạy `git clone https://github.com/Trungtd1352/Webflow.git`).
2. Đặt file giọng mẫu sạch tiếng của bạn vào `samples\adam_sample.wav` *(tối ưu 8–12 giây; nếu dùng file 12–20 giây cần đảm bảo nội dung mẫu `ref_text` khớp chuẩn phần đầu)*.
3. Bấm đúp chuột vào **`setup_windows.bat`** để tự động tạo môi trường ảo `venv` và cài `gradio_client`.

### Bước 3: Sử dụng ngay trên Windows
- **Cách dễ nhất (Giao diện Desktop):** Bấm đúp vào **`run_gui.bat`** -> dán link `https://xxxx.gradio.live`, chọn file giọng mẫu, nhập `ref_text`, bấm **Kiểm tra kết nối** và **💾 Lưu cấu hình** (lưu vào `config.json` để dùng cho cả GUI, CLI và script tự động) -> dùng tab **Single Mode** hoặc **Batch Mode**.
- **Chạy nhanh Batch Mode (Kéo-thả file `.txt`):** Kéo thả file kịch bản `.txt` bất kỳ thả vào file **`run_batch.bat`** (hoặc bấm đúp `run_batch.bat` để chạy thử `script_sample.txt`) -> tự động xuất `001.wav`, `002.wav`, `003.wav`... vào `output_audio/`.
- **Chạy nhanh Single Mode:** Bấm đúp **`run_single.bat`** và gõ từng câu tiếng Việt muốn đọc.

---

## Cấu hình qua `config.json` & Dòng lệnh (CLI)

File `config.json` lưu cấu hình dùng chung cho toàn bộ công cụ:

```json
{
  "colab_url": "https://YOUR-LINK.gradio.live",
  "ref_audio_path": "samples\\adam_sample.wav",
  "ref_text": "nhập chính xác nội dung lời thoại của file giọng mẫu adam_sample.wav tại đây",
  "output_dir": "output_audio",
  "speed": 1.0,
  "max_retries": 3,
  "retry_delay": 3.0
}
```

Lệnh CLI (trong `venv`):

```powershell
# Single mode
venv\Scripts\python.exe voice_client.py single "Xin chào các bạn đến với kênh của mình." --output intro.wav --speed 1.05

# Batch mode (mỗi dòng = 1 file)
venv\Scripts\python.exe voice_client.py batch script_sample.txt

# Batch mode (mỗi đoạn cách dòng trống = 1 file, bỏ qua file đã render)
venv\Scripts\python.exe voice_client.py batch script_sample.txt --split paragraph --skip-existing
```

---

## Import thẳng `generate_voice()` vào pipeline làm video tự động

Xem file mẫu chạy được ngay tại `example_video_pipeline.py`:

```python
from voice_client import generate_voice

wav_path = generate_voice(
    text="Câu thoại cho cảnh một của video.",
    output_path="scene_001.wav",
)
print("Đã render xong:", wav_path)
```

*(Các tham số `colab_url`, `ref_audio_path`, `ref_text`, `speed`, `output_dir` mặc định tự đọc từ `config.json`, hoặc bạn có thể truyền đè trực tiếp trong hàm.)*

---

## Lưu ý & Xử lý sự cố nhanh

- **Đọc sai dấu tiếng Việt / méo chữ:** Kiểm tra `ref_text` trong `config.json`/GUI xem đã gõ chính xác từng từ và dấu câu khớp file `adam_sample.wav` chưa. Server đã tự động chuyển chữ thường (lowercase) để khớp bộ dữ liệu train `ViVoice`.
- **Link `gradio.live` hết hạn:** Link miễn phí của Gradio có hiệu lực tối đa **72 giờ** hoặc đến khi phiên Colab tắt. Khi mở lại Colab, chỉ cần dán link mới vào GUI rồi bấm **💾 Lưu cấu hình**.
- **Bản quyền model:** Checkpoint `hynt/F5-TTS-Vietnamese-ViVoice` dùng giấy phép **CC-BY-NC-SA-4.0** (nghiên cứu / phi thương mại; chỉ clone giọng khi có sự đồng ý hợp pháp).
