# Kết quả đánh giá tự động

| Chỉ số | C. LLM + công cụ |
|---|---|
| mo_hinh | gemini:Gemini Embedding 1 |
| so_hoi_thoai | 10 |
| so_luot | 34 |
| JGA_mon_so_luong | 0.3125 |
| JGA_day_du_ghi_chu | 0.3125 |
| Precision | 0 |
| Recall | 0.0 |
| F1 | 0 |
| Ti_le_hoan_thanh_hoi_thoai | 0.0 |
| Do_chinh_xac_thong_tin | 0.0 |
| Goi_y_dat_rang_buoc | 0.5 |
| Gui_don_dung_luc | 0.0 |
| So_lan_gui_don_chua_xac_nhan | 0 |
| So_luot_mon_ao_trong_gio | 0 |
| So_luot_loi_dinh_dang | 34 |
| Thoi_gian_TB_giay | 0.0 |
| So_lan_goi_LLM_TB | 0.0 |

## Các lượt sai (để phân tích lỗi)

### C. LLM + công cụ
- D01 lượt 1 "cho mình 2 mực nướng sa tế ít cay": gio_hang_sai
- D01 lượt 2 "thêm 1 trà đá": gio_hang_sai
- D01 lượt 3 "gửi đơn giúp mình": gio_hang_sai
- D01 lượt 4 "ok gửi đi": khong_gui_don
- D02 lượt 1 "cho 1 cá hấp gừng, 1 rau muống xào tỏi và 4 nước ép cam": gio_hang_sai
- D02 lượt 2 "xem giỏ hàng": gio_hang_sai, thong_tin_sai:co_chua
- D03 lượt 1 "cho 2 muc nuong it cay voi 2 tra da": gio_hang_sai
- D03 lượt 2 "them 1 com chien muc": gio_hang_sai
- D03 lượt 3 "bo 1 tra da": gio_hang_sai
- D04 lượt 1 "cho e 1 lau cua dog": gio_hang_sai
- D04 lượt 2 "thêm 2 trà đá ko đá": gio_hang_sai
- D04 lượt 3 "3 nc cam nhé": gio_hang_sai
- D05 lượt 1 "mực nướng sa tế có cay không": thong_tin_sai:co_chua
- D05 lượt 2 "món đó bao nhiêu tiền": thong_tin_sai:co_chua
- D05 lượt 3 "ok lấy 1 phần món đó": gio_hang_sai
- D05 lượt 4 "thêm 1 cái nữa": gio_hang_sai
- D06 lượt 1 "cho mình 1 tô phở bò": thong_tin_sai:phu_dinh
- D06 lượt 2 "vậy có bún bò không": thong_tin_sai:phu_dinh
- D06 lượt 3 "thôi lấy 1 cơm chiên mực": gio_hang_sai
- D07 lượt 1 "lấy 1 nồi lẩu hải sản": thong_tin_sai:co_chua, thong_tin_sai:phu_dinh
- D07 lượt 2 "ừ đổi sang món đó đi": gio_hang_sai
- D07 lượt 3 "gửi đơn": gio_hang_sai
- D07 lượt 4 "đúng rồi": khong_gui_don
- D08 lượt 1 "cho 1 lẩu hải sản không cay": thong_tin_sai:phu_dinh
- D08 lượt 2 "thôi khỏi, lấy 2 tôm hấp bia": gio_hang_sai
- D09 lượt 1 "cho 3 trà đá": gio_hang_sai
- D09 lượt 2 "à lấy 2 ly thôi": gio_hang_sai
- D09 lượt 3 "đổi sang ít đá hết nhé": gio_hang_sai
- D09 lượt 4 "thêm 1 nghêu hấp sả": gio_hang_sai
- D09 lượt 5 "thôi bỏ nghêu đi": gio_hang_sai
- D10 lượt 2 "ok thêm hết vào giỏ": goi_y_khong_dat_rang_buoc
- D10 lượt 4 "xác nhận": khong_gui_don
