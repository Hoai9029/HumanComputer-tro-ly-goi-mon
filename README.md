# Trợ lý gọi món tại bàn bằng mã QR – Quán Ăn Biển Xanh

Hệ thống hội thoại thông minh hỗ trợ khách gọi món tại bàn: mô hình ngôn ngữ lớn (LLM) kết hợp gọi công cụ (tool calling). Mô hình Qwen2.5-1.5B-Instruct được tinh chỉnh bằng LoRA trên bộ dữ liệu hội thoại gọi món tiếng Việt và chạy offline bằng Ollama.

Tiểu luận học phần Tương tác người máy, Trường Đại học Quy Nhơn.

- Sinh viên: Lê Nguyên Hoài – MSSV 4651050085 – Chuyên ngành Trí tuệ nhân tạo
- Lớp học phần: 251105031501
- Giảng viên: TS. Lê Quang Hùng

![Kiến trúc hệ thống](docs/so_do_kien_truc.png)

## 1. Ý tưởng chính

LLM lo phần hiểu, công cụ lo phần làm.

- Mô hình đọc câu của khách (có dấu, không dấu, viết tắt) và quyết định gọi công cụ nào, với tham số gì.
- 12 công cụ viết bằng Python thực hiện thao tác trên dữ liệu thật: thực đơn, giá, món còn hay hết, giỏ hàng, tổng tiền.
- Công cụ `gui_don` có chốt chặn trong code. Đơn chỉ được gửi khi đã đọc lại đơn (`xem_lai_don`), giỏ hàng không đổi từ lúc đọc lại, và khách đã xác nhận (`khach_da_xac_nhan=true`).

| Nhóm | Công cụ |
|---|---|
| Tra cứu | `tra_thuc_don`, `xem_chi_tiet_mon`, `goi_y_mon`, `thong_tin_quan` |
| Giỏ hàng | `them_mon`, `bot_mon`, `sua_mon`, `xem_gio_hang` |
| Chốt đơn | `xem_lai_don`, `gui_don` |
| Phục vụ | `goi_nhan_vien`, `xem_hoa_don` |

## 2. Cấu trúc thư mục

```
app/            Máy chủ FastAPI, vòng lặp tác tử, 12 công cụ, định dạng prompt Qwen
web/            Giao diện web gọi món (mở sau khi quét mã QR)
data/menu.json  Thực đơn của quán
training/       Tạo dữ liệu, huấn luyện LoRA, đánh giá, xuất GGUF
  du_lieu/      Bộ dữ liệu thực nghiệm (train / val / test và các nguồn)
eval/           Bộ kiểm thử độc lập 30 hội thoại viết tay và chương trình chấm
tests/          Kiểm thử các công cụ và chốt chặn gửi đơn
ket_qua/        Kết quả thực nghiệm và hình ảnh
docs/           Sơ đồ kiến trúc
```

## 3. Dữ liệu thực nghiệm

Tổng cộng 1.548 hội thoại, 4.998 lượt khách, 5.478 lệnh gọi công cụ (chi tiết trong `training/du_lieu/THONG_KE_DU_LIEU.md`).

| Nguồn | Hội thoại | Lượt khách | Tệp |
|---|---|---|---|
| Taskmaster-2 (Google Research), chuyển thể sang tiếng Việt và thực đơn của quán | 348 | 1.236 | `taskmaster.jsonl` |
| Tự tạo bằng chương trình từ thực đơn | 1.200 | 3.762 | `tu_tao.jsonl` |

- Chia theo hội thoại, tỉ lệ 80/10/10: `train.jsonl` 1.238, `val.jsonl` 155, `test.jsonl` 155.
- `taskmaster_mau_goc.jsonl` cho phép đối chiếu câu tiếng Anh gốc với câu tiếng Việt đã chuyển thể.
- `goc/food-ordering.json` là dữ liệu gốc Taskmaster-2.
- Mỗi dòng trong tệp `.jsonl` là một hội thoại theo định dạng `messages` (system, user, assistant kèm `tool_calls`, tool).
- Bộ kiểm thử độc lập `eval/hoi_thoai_kiem_thu.json` gồm 30 hội thoại, 96 lượt, viết tay, không trùng câu nào với dữ liệu huấn luyện.

Tạo lại bộ dữ liệu:

```
python -m training.tao_du_lieu_taskmaster --so-hoi-thoai 400
python -m training.tao_du_lieu_tu_tao --so-mau 1200
python -m training.gop_du_lieu
```

## 4. Cài đặt và chạy ứng dụng

Yêu cầu: Python 3.11 và Ollama (https://ollama.com/download).

```
python -m venv venv
venv\Scripts\activate            (Windows)   |   source venv/bin/activate   (Linux/macOS)
pip install -r requirements.txt
copy .env.example .env           (Windows)   |   cp .env.example .env       (Linux/macOS)
```

Nạp mô hình đã huấn luyện vào Ollama:

1. Tải tệp `bienxanh-qwen-q8_0.gguf` ở mục **Releases** của kho này.
2. Đặt tệp vào `training/ket_qua/`.
3. Trong thư mục `training`, chạy:

```
ollama create bienxanh-qwen -f Modelfile
```

Chạy máy chủ (tệp `.env` đã đặt sẵn `LLM_PROVIDER=tinh_chinh`, `LLM_MODEL=bienxanh-qwen`):

```
python -m uvicorn app.server:app --port 8000
```

Mở http://localhost:8000 để gọi món.

Kiểm thử công cụ và chốt chặn, không cần mô hình:

```
python -m tests.test_tools
```

## 5. Huấn luyện

- Cấu hình LoRA: r = 16, α = 32, dropout 0,05, gắn vào 7 lớp chiếu; 18.464.768 tham số được học, khoảng 1,2% mô hình.
- Học: lr 2e-4 (cosine), batch hiệu dụng 8, 2 epoch, 286 bước, GPU Tesla T4 trên Kaggle.
- Loss chỉ tính trên phần của trợ lý (lệnh gọi công cụ và câu trả lời), chiếm 11,5% số token.

Các notebook nằm trong `training/`: `huan_luyen_kaggle.ipynb`, `huan_luyen_colab.ipynb`, `xuat_gguf_kaggle.ipynb`.

Lệnh tương đương khi chạy trên máy có GPU:

```
pip install -r requirements-huan-luyen.txt
python -m training.huan_luyen --so-epoch 2 --rank 16 --alpha 32
python -m training.danh_gia_mo_hinh --so-sanh
python -m training.xuat_gguf --kieu q8_0
```

## 6. Đánh giá

Tập test (trước và sau huấn luyện):

```
python -m training.danh_gia_mo_hinh --so-sanh
```

Bộ kiểm thử độc lập, chạy toàn bộ ứng dụng:

```
python -m eval.run_eval --he C --thu-muc results_tinh_chinh
```

Kết quả chi tiết: [ket_qua/KET_QUA.md](ket_qua/KET_QUA.md).

| Chỉ số (bộ kiểm thử độc lập) | Kết quả |
|---|---|
| JGA (lượt có giỏ hàng đúng hoàn toàn) | 93,62% |
| F1 theo món | 96,30% |
| Hoàn thành hội thoại | 76,67% (23/30) |
| Gửi đơn khi chưa xác nhận / món ảo / lỗi định dạng | 0 / 0 / 0 |
| Thời gian trung bình mỗi lượt | 0,84 giây |

## 7. Nguồn dữ liệu và giấy phép

- Taskmaster-2 (Google Research, giấy phép CC BY 4.0): https://github.com/google-research-datasets/Taskmaster/tree/master/TM-2-2020
- Mô hình gốc Qwen2.5-1.5B-Instruct (Qwen Team, Alibaba Cloud, giấy phép Apache 2.0): https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct
- Thư viện: Hugging Face Transformers, PEFT, llama.cpp, Ollama, FastAPI.
