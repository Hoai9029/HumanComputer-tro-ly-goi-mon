# Kết quả đánh giá tự động

| Chỉ số | C. LLM + công cụ |
|---|---|
| mo_hinh | tinh_chinh:bienxanh-qwen |
| so_hoi_thoai | 30 |
| so_luot | 96 |
| JGA_mon_so_luong | 0.9362 |
| JGA_day_du_ghi_chu | 0.9362 |
| Precision | 0.9533 |
| Recall | 0.9728 |
| F1 | 0.963 |
| Ti_le_hoan_thanh_hoi_thoai | 0.7667 |
| Do_chinh_xac_thong_tin | 0.9048 |
| Goi_y_dat_rang_buoc | 1.0 |
| Gui_don_dung_luc | 1.0 |
| So_lan_gui_don_chua_xac_nhan | 0 |
| So_luot_mon_ao_trong_gio | 0 |
| So_luot_loi_dinh_dang | 0 |
| Thoi_gian_TB_giay | 0.84 |
| So_lan_goi_LLM_TB | 1.95 |

## Các lượt sai (để phân tích lỗi)

### C. LLM + công cụ
- D05 lượt 4 "thêm 1 cái nữa": gio_hang_sai
- D17 lượt 3 "tong bao nhieu": thong_tin_sai:co_chua
- D18 lượt 1 "cho mình 2 phần mực": gio_hang_sai
- D18 lượt 2 "mực nướng nhé": gio_hang_sai
- D21 lượt 3 "thêm 1 nữa": gio_hang_sai
- D23 lượt 2 "thêm 1 dĩa bình thường": gio_hang_sai
- D26 lượt 2 "còn cá hấp gừng": thong_tin_sai:co_chua
- D27 lượt 2 "đổi thành mực nướng sa tế nhé": gio_hang_sai
