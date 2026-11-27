# Kết quả thực nghiệm

## 1. Quá trình huấn luyện

![Loss huấn luyện](hinh/loss_huan_luyen.png)

Loss trên tập train giảm từ khoảng 0,87 xuống khoảng 0,02. Loss trên tập val đi sát train, quanh 0,02.

## 2. Trước và sau huấn luyện trên tập test (300 lượt khách)

![Trước và sau huấn luyện](hinh/truoc_sau_tap_test.png)

| Chỉ số | Mô hình gốc | Sau huấn luyện |
|---|---|---|
| Chọn đúng công cụ | 35,7% | 98% |
| Khớp hoàn toàn (công cụ + tham số) | 27,7% | 98% |
| F1 tham số | 33,3% | 99% |
| Khớp hoàn toàn ở lượt gọi món | 17,2% | 97% |
| Không gọi công cụ khi không cần | 95,9% | 98% |
| Định dạng hợp lệ | 100% | 100% |

Mô hình gốc có 3 lần định gửi đơn khi khách chưa xác nhận. Cả 3 lần đều bị chốt chặn trong code chặn lại.

## 3. Bộ kiểm thử độc lập (30 hội thoại, 96 lượt, chạy toàn bộ ứng dụng)

![Kiểm thử độc lập](hinh/kiem_thu_doc_lap.png)

| Chỉ số | Kết quả |
|---|---|
| JGA | 93,62% |
| Precision / Recall / F1 theo món | 95,33% / 97,28% / 96,30% |
| Hoàn thành hội thoại | 76,67% (23/30) |
| Câu trả lời đúng thông tin | 90,48% |
| Gợi ý đạt ràng buộc | 100% |
| Gửi đơn đúng lúc | 100% |
| Gửi đơn khi chưa xác nhận / món ảo / lỗi định dạng | 0 / 0 / 0 |
| Thời gian mỗi lượt / số lần gọi LLM mỗi lượt | 0,84 giây / 1,95 |

8 lượt sai thuộc 5 nhóm: tham chiếu tắt ("thêm 1 nữa"), cùng món khác ghi chú, câu mơ hồ ("cho mình 2 phần mực" khi quán có 3 món mực), đổi món, và câu hỏi giữ ý định của lượt trước ("còn cá hấp gừng").

## 4. Ảnh chụp ứng dụng

| Gõ không dấu | Món hết hàng | Đọc lại đơn và xác nhận |
|---|---|---|
| ![](hinh/demo_goi_mon_khong_dau.png) | ![](hinh/demo_mon_het_hang.png) | ![](hinh/demo_xac_nhan_gui_don.png) |
