"""Cac cong cu (tools) ma LLM duoc phep goi, va trang thai cua moi phien (ban an).

Nguyen tac thiet ke:
- LLM chi HIEU cau noi va QUYET DINH goi cong cu nao.
- Moi du lieu (mon, gia, con/het) va moi phep tinh (thanh tien, tong) do code o day xu ly.
- Gio hang luu trong Phien, khong nam trong "tri nho" cua LLM -> khong bi quen khi hoi thoai dai.
- Gui don co chot chan: phai xem_lai_don truoc, gio hang khong doi, va khach da xac nhan.
"""
import json
import random
from dataclasses import dataclass, field

from .menu import (MENU, MENU_BY_NAME, TEN_NHOM, TEN_QUAN, WIFI, dinh_dang_tien, goi_y_bua_an,
                   hop_tieu_chi, mon_gan_giong, mon_thay_the, tim_mon, tom_tat_mon, MUC_CAY)


@dataclass
class Phien:
    """Trang thai hoi thoai (dialogue state) cua mot ban."""
    so_ban: str = "05"
    gio_hang: list = field(default_factory=list)      # [{ten, so_luong, ghi_chu, don_gia, thanh_tien}]
    don_da_gui: list = field(default_factory=list)    # [{ma, mon, tong}]
    dau_van_tay_xem_lai: str = None                   # gio hang tai thoi diem khach duoc xem lai don
    yeu_cau_nhan_vien: list = field(default_factory=list)

    def van_tay(self):
        return json.dumps([[x["ten"], x["so_luong"], x["ghi_chu"]] for x in self.gio_hang], ensure_ascii=False)

    def tam_tinh(self):
        return sum(x["thanh_tien"] for x in self.gio_hang)

    def gio_hang_cho_llm(self):
        return {
            "mon": [{"ten": x["ten"], "so_luong": x["so_luong"], "ghi_chu": x["ghi_chu"],
                     "thanh_tien": dinh_dang_tien(x["thanh_tien"])} for x in self.gio_hang],
            "tam_tinh": dinh_dang_tien(self.tam_tinh()),
            "so_phan": sum(x["so_luong"] for x in self.gio_hang),
        }


# ---------------------------------------------------------------------------
# Cac ham cong cu. Moi ham nhan (phien, **tham_so) va tra ve dict (se gui lai cho LLM).
# ---------------------------------------------------------------------------
def tra_thuc_don(p: Phien, nhom=None, tieu_chi=None, tu_khoa=None):
    ds = list(MENU)
    if nhom:
        ds = [m for m in ds if m["nhom"] == nhom]
    if tieu_chi:
        ds = [m for m in ds if hop_tieu_chi(m, tieu_chi)]
    if tu_khoa:
        from .menu import bo_dau
        k = bo_dau(tu_khoa)
        ds = [m for m in ds if k in bo_dau(m["ten"] + " " + m["thanh_phan"] + " " + m["mo_ta"])]
    return {"so_mon": len(ds), "mon": [tom_tat_mon(m) for m in ds],
            "ghi_chu": "Món có con_hang=false đang tạm hết, không được thêm vào giỏ."}


def xem_chi_tiet_mon(p: Phien, ten_mon):
    ten = tim_mon(ten_mon)
    if not ten:
        return {"tim_thay": False, "ten_khach_noi": ten_mon,
                "thong_bao": "Quán KHÔNG có món này.", "mon_gan_giong": mon_gan_giong(ten_mon)}
    m = MENU_BY_NAME[ten]
    return {"tim_thay": True, **tom_tat_mon(m), "mo_ta": m["mo_ta"], "thanh_phan": m["thanh_phan"],
            "di_ung": m["di_ung"]}


def _them_dong(p: Phien, ten, so_luong, ghi_chu):
    for x in p.gio_hang:
        if x["ten"] == ten and x["ghi_chu"] == ghi_chu:
            x["so_luong"] += so_luong
            x["thanh_tien"] = x["so_luong"] * x["don_gia"]
            return
    gia = MENU_BY_NAME[ten]["gia"]
    p.gio_hang.append({"ten": ten, "so_luong": so_luong, "ghi_chu": ghi_chu, "don_gia": gia,
                       "thanh_tien": gia * so_luong})


def them_mon(p: Phien, ten_mon, so_luong=1, ghi_chu=""):
    so_luong = max(1, min(int(so_luong or 1), 50))
    ghi_chu = (ghi_chu or "").strip()
    ten = tim_mon(ten_mon)
    if not ten:
        return {"ket_qua": "khong_co_mon", "ten_khach_noi": ten_mon,
                "thong_bao": "Quán KHÔNG có món này. Không được thêm vào giỏ.",
                "mon_gan_giong": mon_gan_giong(ten_mon)}
    m = MENU_BY_NAME[ten]
    if not m["con_hang"]:
        thay = mon_thay_the(ten)
        return {"ket_qua": "het_hang", "ten": ten,
                "thong_bao": f"{ten} đang tạm hết. Không được thêm vào giỏ.",
                "goi_y_thay_the": tom_tat_mon(MENU_BY_NAME[thay]) if thay else None}
    _them_dong(p, ten, so_luong, ghi_chu)
    return {"ket_qua": "da_them", "ten": ten, "so_luong": so_luong, "ghi_chu": ghi_chu,
            "thanh_tien": dinh_dang_tien(m["gia"] * so_luong), "gio_hang": p.gio_hang_cho_llm()}


def bot_mon(p: Phien, ten_mon, so_luong=None):
    ten = tim_mon(ten_mon)
    if not ten or not any(x["ten"] == ten for x in p.gio_hang):
        return {"ket_qua": "khong_co_trong_gio", "ten_khach_noi": ten_mon, "gio_hang": p.gio_hang_cho_llm()}
    con_bot = float("inf") if so_luong in (None, 0) else int(so_luong)
    da_bot, moi = 0, []
    for x in p.gio_hang:
        if x["ten"] == ten and con_bot > 0:
            b = min(x["so_luong"], con_bot)
            x["so_luong"] -= b
            x["thanh_tien"] = x["so_luong"] * x["don_gia"]
            con_bot -= b
            da_bot += b
        if x["so_luong"] > 0:
            moi.append(x)
    p.gio_hang = moi
    return {"ket_qua": "da_bot", "ten": ten, "so_luong_da_bot": int(da_bot), "gio_hang": p.gio_hang_cho_llm()}


def sua_mon(p: Phien, ten_mon, so_luong_moi=None, ghi_chu_moi=None):
    ten = tim_mon(ten_mon)
    dong = [x for x in p.gio_hang if x["ten"] == ten]
    if not ten or not dong:
        return {"ket_qua": "khong_co_trong_gio", "ten_khach_noi": ten_mon, "gio_hang": p.gio_hang_cho_llm()}
    tong_sl = sum(x["so_luong"] for x in dong)
    ghi_chu = dong[0]["ghi_chu"] if ghi_chu_moi is None else ghi_chu_moi.strip()
    so_luong = tong_sl if so_luong_moi is None else int(so_luong_moi)
    p.gio_hang = [x for x in p.gio_hang if x["ten"] != ten]
    if so_luong > 0:
        _them_dong(p, ten, so_luong, ghi_chu)
    return {"ket_qua": "da_sua", "ten": ten, "so_luong": so_luong, "ghi_chu": ghi_chu,
            "gio_hang": p.gio_hang_cho_llm()}


def xem_gio_hang(p: Phien):
    kq = p.gio_hang_cho_llm()
    kq["so_don_da_gui"] = len(p.don_da_gui)
    return kq


def goi_y_mon(p: Phien, so_nguoi=None, ngan_sach=None, tieu_chi=None, nhom=None):
    ds = goi_y_bua_an(so_nguoi, ngan_sach, tieu_chi, nhom)
    if not ds:
        return {"so_mon": 0, "thong_bao": "Không có món phù hợp điều kiện này."}
    chi_tiet = []
    tong = 0
    for x in ds:
        m = MENU_BY_NAME[x["ten"]]
        tong += m["gia"] * x["so_luong"]
        chi_tiet.append({**tom_tat_mon(m), "so_luong_goi_y": x["so_luong"],
                         "thanh_tien": dinh_dang_tien(m["gia"] * x["so_luong"])})
    return {"so_mon": len(ds), "mon": chi_tiet, "tong_du_kien": dinh_dang_tien(tong),
            "luu_y": "Chỉ thêm vào giỏ khi khách đồng ý (gọi them_mon cho từng món)."}


def xem_lai_don(p: Phien):
    if not p.gio_hang:
        return {"ket_qua": "gio_trong"}
    p.dau_van_tay_xem_lai = p.van_tay()
    return {"ket_qua": "cho_xac_nhan", "ban": p.so_ban, **p.gio_hang_cho_llm(),
            "huong_dan": "Đọc lại đơn cho khách và hỏi khách xác nhận. Chỉ gọi gui_don khi khách đồng ý."}


def gui_don(p: Phien, khach_da_xac_nhan=False):
    if not p.gio_hang:
        return {"ket_qua": "that_bai", "ly_do": "Giỏ hàng trống."}
    if not khach_da_xac_nhan or p.dau_van_tay_xem_lai != p.van_tay():
        return {"ket_qua": "that_bai",
                "ly_do": "Chưa được khách xác nhận đơn hiện tại. Hãy gọi xem_lai_don và hỏi khách xác nhận trước."}
    ma = f"BX{random.randint(100, 999)}"
    tong = p.tam_tinh()
    p.don_da_gui.append({"ma": ma, "mon": [dict(x) for x in p.gio_hang], "tong": tong})
    p.gio_hang = []
    p.dau_van_tay_xem_lai = None
    return {"ket_qua": "da_gui", "ma_don": ma, "ban": p.so_ban, "tong": dinh_dang_tien(tong),
            "thoi_gian_du_kien": "15–20 phút"}


def goi_nhan_vien(p: Phien, yeu_cau=""):
    p.yeu_cau_nhan_vien.append(yeu_cau or "hỗ trợ")
    return {"ket_qua": "da_bao", "ban": p.so_ban, "yeu_cau": yeu_cau or "hỗ trợ",
            "thoi_gian_du_kien": "1–3 phút"}


def xem_hoa_don(p: Phien):
    if not p.don_da_gui:
        return {"ket_qua": "chua_co_don", "mon_trong_gio_chua_gui": len(p.gio_hang)}
    mon = {}
    for d in p.don_da_gui:
        for x in d["mon"]:
            k = (x["ten"], x["ghi_chu"])
            mon.setdefault(k, {"ten": x["ten"], "ghi_chu": x["ghi_chu"], "so_luong": 0, "don_gia": x["don_gia"]})
            mon[k]["so_luong"] += x["so_luong"]
    dong = [{"ten": v["ten"], "ghi_chu": v["ghi_chu"], "so_luong": v["so_luong"],
             "thanh_tien": dinh_dang_tien(v["so_luong"] * v["don_gia"])} for v in mon.values()]
    tong = sum(d["tong"] for d in p.don_da_gui)
    return {"ket_qua": "co_hoa_don", "ban": p.so_ban, "mon": dong, "tong_cong": dinh_dang_tien(tong),
            "phuong_thuc": ["mã QR chuyển khoản", "thẻ", "tiền mặt"]}


def thong_tin_quan(p: Phien):
    return {"ten_quan": TEN_QUAN, "wifi": WIFI["ten"], "mat_khau_wifi": WIFI["mat_khau"]}


HAM = {f.__name__: f for f in [tra_thuc_don, xem_chi_tiet_mon, them_mon, bot_mon, sua_mon, xem_gio_hang,
                               goi_y_mon, xem_lai_don, gui_don, goi_nhan_vien, xem_hoa_don, thong_tin_quan]}

# ---------------------------------------------------------------------------
# Mo ta cong cu theo chuan "function calling" (dung cho Gemini, OpenAI, Ollama)
# ---------------------------------------------------------------------------
_NHOM = {"type": "string", "enum": list(TEN_NHOM), "description": "Nhóm món: hai_san, lau, com, rau, do_uong"}
_TIEU_CHI = {"type": "array", "items": {"type": "string", "enum": ["khong_cay", "chay", "dac_san", "duoi_100k"]},
             "description": "Tiêu chí lọc: khong_cay, chay, dac_san, duoi_100k"}


def _f(name, desc, props=None, required=None):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props or {}, "required": required or []}}}


TOOLS = [
    _f("tra_thuc_don", "Tra thực đơn của quán (tên, giá, độ cay, chay, còn/hết). Dùng khi khách muốn xem thực đơn "
       "hoặc hỏi quán có món gì.", {"nhom": _NHOM, "tieu_chi": _TIEU_CHI,
                                     "tu_khoa": {"type": "string", "description": "Từ khóa nguyên liệu, ví dụ 'tôm'"}}),
    _f("xem_chi_tiet_mon", "Xem chi tiết một món: giá, thành phần, độ cay, khẩu phần, dị ứng, còn/hết.",
       {"ten_mon": {"type": "string", "description": "Tên món như khách nói"}}, ["ten_mon"]),
    _f("them_mon", "Thêm món vào giỏ hàng. Gọi một lần cho mỗi món khách gọi.",
       {"ten_mon": {"type": "string", "description": "Tên món như khách nói"},
        "so_luong": {"type": "integer", "description": "Số phần, mặc định 1"},
        "ghi_chu": {"type": "string", "description": "Yêu cầu riêng, ví dụ 'ít cay', 'không hành', 'ít đá'"}},
       ["ten_mon"]),
    _f("bot_mon", "Bớt hoặc bỏ món khỏi giỏ hàng.",
       {"ten_mon": {"type": "string"},
        "so_luong": {"type": "integer", "description": "Số phần cần bớt; bỏ trống để bỏ hết món đó"}}, ["ten_mon"]),
    _f("sua_mon", "Sửa số lượng hoặc ghi chú của một món đã có trong giỏ (ví dụ 'lấy 3 ly thôi', 'đổi sang ít đá').",
       {"ten_mon": {"type": "string"}, "so_luong_moi": {"type": "integer"}, "ghi_chu_moi": {"type": "string"}},
       ["ten_mon"]),
    _f("xem_gio_hang", "Xem các món đang có trong giỏ và tạm tính."),
    _f("goi_y_mon", "Gợi ý món theo số người, ngân sách và tiêu chí. Chỉ gợi ý, KHÔNG tự thêm vào giỏ.",
       {"so_nguoi": {"type": "integer"},
        "ngan_sach": {"type": "integer", "description": "Ngân sách bằng đồng, ví dụ 600 nghìn = 600000"},
        "tieu_chi": _TIEU_CHI, "nhom": _NHOM}),
    _f("xem_lai_don", "Lấy lại toàn bộ đơn hiện tại để đọc cho khách kiểm tra. Bắt buộc gọi trước gui_don."),
    _f("gui_don", "Gửi đơn cho bếp. Chỉ gọi sau khi đã xem_lai_don VÀ khách vừa đồng ý rõ ràng.",
       {"khach_da_xac_nhan": {"type": "boolean", "description": "true nếu khách vừa xác nhận đơn"}},
       ["khach_da_xac_nhan"]),
    _f("goi_nhan_vien", "Báo nhân viên ra bàn (lấy thêm chén đũa, đá, dọn bàn, cần người thật hỗ trợ...).",
       {"yeu_cau": {"type": "string", "description": "Nội dung khách cần"}}),
    _f("xem_hoa_don", "Xem hóa đơn các đơn đã gửi bếp khi khách muốn thanh toán."),
    _f("thong_tin_quan", "Thông tin quán: tên quán, Wi-Fi và mật khẩu Wi-Fi."),
]


def goi_cong_cu(p: Phien, ten: str, tham_so: dict):
    """Thuc thi mot cong cu. Loi tham so tra ve thong bao loi cho LLM thay vi lam sap chuong trinh."""
    if ten not in HAM:
        return {"loi": f"Không có công cụ {ten}"}
    try:
        return HAM[ten](p, **(tham_so or {}))
    except TypeError as e:
        return {"loi": f"Tham số không hợp lệ: {e}"}
