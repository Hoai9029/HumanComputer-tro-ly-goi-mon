"""Thuc don (Knowledge Base) va cac ham tra cuu dung chung.

Moi thong tin ve mon, gia, tinh trang con/het deu lay tu data/menu.json,
khong bao gio do LLM tu nghi ra.
"""
import difflib
import json
import re
import unicodedata
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parent.parent / "data" / "menu.json").read_text(encoding="utf-8"))
TEN_QUAN = DATA["ten_quan"]
WIFI = DATA["wifi"]
MENU = DATA["mon_an"]
MENU_BY_NAME = {m["ten"]: m for m in MENU}

TEN_NHOM = {"hai_san": "Hải sản", "lau": "Lẩu", "com": "Cơm", "rau": "Rau", "do_uong": "Đồ uống"}
MUC_CAY = {"cay": "cay", "cay_nhe": "cay nhẹ", "khong_cay": "không cay"}


def bo_dau(text: str) -> str:
    """'Mực Nướng' -> 'muc nuong' (bo dau, chu thuong, gop khoang trang)."""
    text = (text or "").replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", text.lower()).strip()


_ALIAS = {}
for _m in MENU:
    _ALIAS[bo_dau(_m["ten"])] = _m["ten"]
    for _a in _m.get("ten_goi_khac", []):
        _ALIAS[bo_dau(_a)] = _m["ten"]


def tim_mon(text: str):
    """Tra ve ten mon chuan, hoac None neu quan khong co mon nay.

    Khop chinh xac (khong phan biet dau), roi khop gan dung de chiu loi go sai
    ("muc nuog", "lau hai sna").
    """
    if not text:
        return None
    key = bo_dau(text)
    for tien_to in ("mon ", "phan ", "dia ", "ly ", "noi ", "con ", "to "):
        if key.startswith(tien_to) and key[len(tien_to):] in _ALIAS:
            return _ALIAS[key[len(tien_to):]]
    if key in _ALIAS:
        return _ALIAS[key]
    gan = difflib.get_close_matches(key, list(_ALIAS), n=1, cutoff=0.78)
    return _ALIAS[gan[0]] if gan else None


def mon_gan_giong(text: str, n: int = 3):
    """Cac mon co ten gan giong (dung de goi y khi khach hoi mon quan khong co)."""
    key = bo_dau(text)
    gan = difflib.get_close_matches(key, list(_ALIAS), n=n * 3, cutoff=0.4)
    ket_qua = []
    for g in gan:
        if _ALIAS[g] not in ket_qua:
            ket_qua.append(_ALIAS[g])
    return ket_qua[:n]


def dinh_dang_tien(so) -> str:
    return f"{int(so):,}".replace(",", ".") + "đ"


def tom_tat_mon(m: dict) -> dict:
    return {
        "ten": m["ten"], "gia": m["gia"], "gia_hien_thi": dinh_dang_tien(m["gia"]),
        "nhom": TEN_NHOM[m["nhom"]], "do_cay": MUC_CAY[m["cay"]], "mon_chay": m["chay"],
        "dac_san": m["dac_san"], "con_hang": m["con_hang"], "khau_phan": m["khau_phan"],
    }


def hop_tieu_chi(m: dict, tieu_chi) -> bool:
    for tc in tieu_chi or []:
        if tc == "khong_cay" and m["cay"] != "khong_cay":
            return False
        if tc == "chay" and not m["chay"]:
            return False
        if tc == "dac_san" and not m["dac_san"]:
            return False
        if tc == "duoi_100k" and m["gia"] >= 100000:
            return False
    return True


def mon_thay_the(ten: str):
    """Mon con hang cung nhom, gia gan nhat."""
    goc = MENU_BY_NAME[ten]
    ung_vien = [m for m in MENU if m["con_hang"] and m["nhom"] == goc["nhom"] and m["ten"] != ten]
    if not ung_vien:
        return None
    return min(ung_vien, key=lambda m: abs(m["gia"] - goc["gia"]))["ten"]


def goi_y_bua_an(so_nguoi=None, ngan_sach=None, tieu_chi=None, nhom=None):
    """Chon mon theo dieu kien. Tra ve list [{ten, so_luong}].

    - Khong co so nguoi/ngan sach: tra ve toi da 4 mon hop tieu chi (uu tien dac san).
    - Co so nguoi/ngan sach: ghep bua an can doi (mon chinh + rau + do uong cho moi nguoi)
      khong vuot ngan sach.
    """
    con_hang = [m for m in MENU if m["con_hang"]]
    if nhom:
        con_hang_nhom = [m for m in con_hang if m["nhom"] == nhom]
    else:
        con_hang_nhom = con_hang

    if not so_nguoi and not ngan_sach:
        hop = [m for m in con_hang_nhom if hop_tieu_chi(m, tieu_chi)]
        hop.sort(key=lambda m: (m["nhom"] == "do_uong", not m["dac_san"], m["gia"]))
        return [{"ten": m["ten"], "so_luong": 1} for m in hop[:4]]

    so_nguoi = int(so_nguoi or 2)
    ngan_sach = int(ngan_sach or 10**9)
    chinh = [m for m in con_hang_nhom if m["nhom"] in ("lau", "hai_san", "com") and hop_tieu_chi(m, tieu_chi)]
    chinh.sort(key=lambda m: (not m["dac_san"], -m["gia"]))
    rau = [m for m in con_hang if m["nhom"] == "rau" and hop_tieu_chi(m, tieu_chi)]
    nuoc = [m for m in con_hang if m["nhom"] == "do_uong" and hop_tieu_chi(m, tieu_chi)]

    chon, tong = [], 0
    so_mon_chinh = 1 if so_nguoi <= 2 else (2 if so_nguoi <= 4 else 3)
    for m in chinh:
        if len(chon) >= so_mon_chinh:
            break
        if tong + m["gia"] <= ngan_sach:
            chon.append({"ten": m["ten"], "so_luong": 1})
            tong += m["gia"]
    for m in rau[:1]:
        if tong + m["gia"] <= ngan_sach:
            chon.append({"ten": m["ten"], "so_luong": 1})
            tong += m["gia"]
    if nuoc:
        for n in sorted(nuoc, key=lambda m: -m["gia"]):
            if tong + n["gia"] * so_nguoi <= ngan_sach:
                chon.append({"ten": n["ten"], "so_luong": so_nguoi})
                break
    return chon
