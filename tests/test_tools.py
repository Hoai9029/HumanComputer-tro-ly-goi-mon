"""Kiem tra cong cu va chot chan an toan. Chay: python -m tests.test_tools"""
from app.menu import goi_y_bua_an, MENU_BY_NAME, tim_mon
from app.tools import Phien, goi_cong_cu as g


def test_tim_mon():
    assert tim_mon("muc nuong") == "Mực nướng sa tế"
    assert tim_mon("LẨU HẢI SẢN") == "Lẩu hải sản"
    assert tim_mon("tom hap bja") == "Tôm hấp bia"
    assert tim_mon("nuoc ep cammm") == "Nước ép cam"
    assert tim_mon("phở bò") is None


def test_them_bot_sua():
    p = Phien()
    assert g(p, "them_mon", {"ten_mon": "muc nuong", "so_luong": 2, "ghi_chu": "ít cay"})["ket_qua"] == "da_them"
    g(p, "them_mon", {"ten_mon": "trà đá", "so_luong": 3})
    assert p.tam_tinh() == 2 * 120000 + 3 * 8000
    g(p, "bot_mon", {"ten_mon": "tra da", "so_luong": 1})
    assert [x["so_luong"] for x in p.gio_hang if x["ten"] == "Trà đá"] == [2]
    g(p, "sua_mon", {"ten_mon": "tra da", "ghi_chu_moi": "ít đá"})
    assert any(x["ten"] == "Trà đá" and x["ghi_chu"] == "ít đá" and x["so_luong"] == 2 for x in p.gio_hang)
    g(p, "bot_mon", {"ten_mon": "mực nướng"})
    assert all(x["ten"] != "Mực nướng sa tế" for x in p.gio_hang)


def test_het_hang_va_khong_co():
    p = Phien()
    kq = g(p, "them_mon", {"ten_mon": "lẩu hải sản"})
    assert kq["ket_qua"] == "het_hang" and kq["goi_y_thay_the"]["ten"] == "Lẩu cua đồng" and not p.gio_hang
    assert g(p, "them_mon", {"ten_mon": "phở bò"})["ket_qua"] == "khong_co_mon" and not p.gio_hang


def test_chot_chan_gui_don():
    p = Phien()
    g(p, "them_mon", {"ten_mon": "tôm hấp bia"})
    assert g(p, "gui_don", {"khach_da_xac_nhan": True})["ket_qua"] == "that_bai"      # chua xem lai
    g(p, "xem_lai_don", {})
    g(p, "them_mon", {"ten_mon": "trà đá"})                                             # sua sau khi xem lai
    assert g(p, "gui_don", {"khach_da_xac_nhan": True})["ket_qua"] == "that_bai"
    g(p, "xem_lai_don", {})
    assert g(p, "gui_don", {"khach_da_xac_nhan": False})["ket_qua"] == "that_bai"     # khach chua dong y
    assert g(p, "gui_don", {"khach_da_xac_nhan": True})["ket_qua"] == "da_gui"
    assert not p.gio_hang and len(p.don_da_gui) == 1
    assert g(p, "xem_hoa_don", {})["tong_cong"] == "158.000đ"


def test_goi_y_trong_ngan_sach():
    ds = goi_y_bua_an(4, 600000, ["khong_cay"])
    tong = sum(MENU_BY_NAME[x["ten"]]["gia"] * x["so_luong"] for x in ds)
    assert tong <= 600000 and len(ds) >= 3
    assert all(MENU_BY_NAME[x["ten"]]["cay"] == "khong_cay" and MENU_BY_NAME[x["ten"]]["con_hang"] for x in ds)


def test_tham_so_sai_khong_lam_sap():
    assert "loi" in g(Phien(), "them_mon", {"ten": "x"})
    assert "loi" in g(Phien(), "cong_cu_la", {})


if __name__ == "__main__":
    n = 0
    for ten, f in list(globals().items()):
        if ten.startswith("test_"):
            f(); n += 1; print("OK", ten)
    print(f"Tất cả {n} bài kiểm tra đều đạt.")
