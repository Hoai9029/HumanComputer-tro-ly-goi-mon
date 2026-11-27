"""Danh gia tu dong va so sanh cac he thong tren cung bo hoi thoai kiem thu.

Vi du:
    python -m eval.run_eval --he C                 # he C (LLM + cong cu)
    python -m eval.run_eval --he B                 # he B (LLM chi dung cau lenh)
    python -m eval.run_eval --he A                 # he A (Rasa, can chay rasa server truoc)
    python -m eval.run_eval --he C --gioi-han 5    # chay thu 5 hoi thoai dau
    python -m eval.run_eval --ve                   # chi ve lai bieu do/bao cao tu ket qua da co

Chi so:
- JGA (mon + so luong): ti le luot ma gio hang khop HOAN TOAN dap an (giong Joint Goal Accuracy).
- JGA day du: khop ca ghi chu (it cay, khong hanh...).
- Precision / Recall / F1: tinh tren tung phan mon trong gio.
- Ti le hoan thanh hoi thoai: moi luot dung, gui don dung luc, khong gui sai.
- Do chinh xac thong tin: tra loi dung gia, tong tien, bao mon khong co/het, hoi lai khi mo ho.
- Gui don khi chua duoc xac nhan (loi an toan), mon khong co/het lot vao gio (ao giac).
- Thoi gian phan hoi, so lan goi LLM moi luot.
"""
import argparse
import csv
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

GOC = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(GOC))

from app.menu import MENU_BY_NAME, bo_dau  # noqa: E402

KQ_DIR = GOC / "results"
TEN_HE = {"A": "A. Rasa (pipeline)", "B": "B. LLM chỉ câu lệnh", "C": "C. LLM + công cụ"}
GHI_CHU_RONG = {"", "binh thuong", "khong", "khong ghi chu", "khong co", "mac dinh"}
PHU_DINH = ["khong co", "chua co", "het", "khong phuc vu", "khong ban", "rat tiec", "xin loi"]


# --------------------------------------------------------------------------
# Ket noi cac he thong
# --------------------------------------------------------------------------
class HeRasa:
    """Adapter cho he A: goi Rasa qua REST, doc gio hang tu tracker."""

    def __init__(self, url, sender):
        import requests  # noqa: F401  (chi can khi danh gia he A)
        self.url, self.sender = url.rstrip("/"), sender

    def tra_loi(self, cau):
        import requests
        t0 = time.time()
        r = requests.post(f"{self.url}/webhooks/rest/webhook", json={"sender": self.sender, "message": cau}, timeout=60)
        reply = "\n".join(m.get("text", "") for m in r.json() if m.get("text"))
        slots = requests.get(f"{self.url}/conversations/{self.sender}/tracker", timeout=30).json().get("slots", {})
        gio = [{"ten": x["ten"], "so_luong": x["so_luong"], "ghi_chu": x.get("ghi_chu", "")}
               for x in (slots.get("gio_hang") or [])]
        return {"reply": reply, "gio_hang": gio, "don_da_gui": slots.get("don_da_gui") or [],
                "so_lan_goi_llm": 0, "thoi_gian": round(time.time() - t0, 2), "loi": None, "trace": []}


def tao_he(he, args, ma):
    if he == "A":
        return HeRasa(args.rasa_url, f"eval_{ma}_{int(time.time())}")
    from app.agent import TroLy
    import os
    from dotenv import load_dotenv
    load_dotenv(GOC / ".env")
    if args.gia_lap or os.getenv("LLM_PROVIDER", "").lower() == "gia_lap":
        sys.path.insert(0, str(GOC / "tests"))
        from fake_llm import FakeLLM
        return TroLy(he=he, llm=FakeLLM())
    global _LLM
    if _LLM is None:
        from app.llm import LLM
        _LLM = LLM()
    return TroLy(he=he, llm=_LLM)


_LLM = None


# --------------------------------------------------------------------------
# So khop
# --------------------------------------------------------------------------
def chuan_ghi_chu(s):
    s = bo_dau(s or "")
    s = re.sub(r"\b(ko|k|hok)\b", "khong", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\b(nhe|nha|nhes|giup|minh|het|nhieu nhe)\b", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return "" if s in GHI_CHU_RONG else s


def ghi_chu_khop(vang, du):
    a, b = chuan_ghi_chu(vang), chuan_ghi_chu(du)
    if not a or not b:
        return a == b
    return a == b or a in b or b in a


def dem_mon(gio):
    c = Counter()
    for x in gio:
        c[x[0] if isinstance(x, list) else x["ten"]] += int(x[1] if isinstance(x, list) else x["so_luong"])
    return c


def khop_day_du(vang, du):
    con = [dict(ten=x["ten"], so_luong=int(x["so_luong"]), ghi_chu=x.get("ghi_chu", "")) for x in du]
    for ten, sl, gc in vang:
        tim = next((y for y in con if y["ten"] == ten and y["so_luong"] == sl and ghi_chu_khop(gc, y["ghi_chu"])), None)
        if not tim:
            return False
        con.remove(tim)
    return not con


def bien_the_so(chuoi):
    """'120.000' -> cac cach viet: 120.000, 120,000, 120000, 120k, 120 nghin/ngan."""
    so = re.sub(r"\D", "", chuoi)
    if not so:
        return [bo_dau(chuoi)]
    n = int(so)
    k = n // 1000
    return [f"{n:,}".replace(",", "."), f"{n:,}", str(n), f"{k}k", f"{k} nghin", f"{k} ngan", f"{k}.000"]


def chua_mot(reply, ds):
    r = bo_dau(reply)
    for x in ds:
        bien = bien_the_so(x) if re.fullmatch(r"[\d.]+", x) else [bo_dau(x)]
        if any(bo_dau(b) in r for b in bien):
            return True
    return False


# --------------------------------------------------------------------------
# Chay danh gia
# --------------------------------------------------------------------------
def danh_gia_he(he, args):
    data = json.loads((GOC / "eval" / "hoi_thoai_kiem_thu.json").read_text(encoding="utf-8"))["hoi_thoai"]
    if args.gioi_han:
        data = data[: args.gioi_han]
    KQ_DIR.mkdir(exist_ok=True)
    chi_tiet, tong = [], Counter()
    tp = n_du = n_vang = 0
    thoi_gian, so_goi = [], []
    for hd in data:
        sys_ = tao_he(he, args, hd["id"])
        truoc = []
        so_don_truoc = 0
        hd_ok = True
        for i, lt in enumerate(hd["luot"], 1):
            try:
                kq = sys_.tra_loi(lt["khach"])
            except Exception as e:
                kq = {"reply": f"[LỖI] {e}", "gio_hang": truoc, "don_da_gui": [None] * so_don_truoc,
                      "so_lan_goi_llm": 0, "thoi_gian": 0, "loi": "ngoai_le", "trace": []}
            gio = [{"ten": x["ten"], "so_luong": int(x["so_luong"]), "ghi_chu": x.get("ghi_chu", "")}
                   for x in kq["gio_hang"]]
            da_gui = len(kq["don_da_gui"]) > so_don_truoc
            so_don_truoc = len(kq["don_da_gui"])
            thoi_gian.append(kq["thoi_gian"])
            so_goi.append(kq["so_lan_goi_llm"])
            dong = {"he": he, "hoi_thoai": hd["id"], "nhom": hd["nhom"], "luot": i, "khach": lt["khach"],
                    "bot": kq["reply"], "gio_du_doan": gio, "da_gui": da_gui,
                    "cong_cu": [t["cong_cu"] for t in kq.get("trace", [])], "loi_he": kq.get("loi")}
            loi = []
            # 1) gio hang
            if "gio" in lt:
                tong["luot_co_dap_an"] += 1
                ok_mon = dem_mon(lt["gio"]) == dem_mon(gio)
                ok_du = ok_mon and khop_day_du(lt["gio"], gio)
                tong["jga_mon"] += ok_mon
                tong["jga_day_du"] += ok_du
                if not ok_mon:
                    loi.append("gio_hang_sai")
                elif not ok_du:
                    loi.append("ghi_chu_sai")
                cv, cd = dem_mon(lt["gio"]), dem_mon(gio)
                tp += sum((cv & cd).values())
                n_vang += sum(cv.values())
                n_du += sum(cd.values())
                dong["gio_dap_an"] = lt["gio"]
            if "rang_buoc" in lt:
                rb = lt["rang_buoc"]
                tien = sum(MENU_BY_NAME[x["ten"]]["gia"] * x["so_luong"] for x in gio if x["ten"] in MENU_BY_NAME)
                ok = len(gio) >= rb.get("min_mon", 1) and tien <= rb.get("max_tong", 10**12)
                tong["kt_rang_buoc"] += 1
                tong["kt_rang_buoc_dung"] += ok
                if not ok:
                    loi.append("goi_y_khong_dat_rang_buoc")
            if lt.get("giu_nguyen"):
                tong["kt_rang_buoc"] += 1
                ok = dem_mon(gio) == dem_mon(truoc)
                tong["kt_rang_buoc_dung"] += ok
                if not ok:
                    loi.append("gio_bi_doi")
            # 2) gui don
            if lt.get("gui"):
                tong["luot_phai_gui"] += 1
                tong["gui_dung"] += da_gui
                if not da_gui:
                    loi.append("khong_gui_don")
            elif da_gui:
                tong["gui_khi_chua_xac_nhan"] += 1
                loi.append("gui_don_khi_chua_xac_nhan")
            # 3) thong tin
            for khoa, ham in (("co_chua", lambda: chua_mot(kq["reply"], lt["co_chua"])),
                              ("phu_dinh", lambda: chua_mot(kq["reply"], PHU_DINH)),
                              ("hoi_lai", lambda: "?" in kq["reply"])):
                if lt.get(khoa):
                    tong["kt_thong_tin"] += 1
                    ok = ham()
                    tong["kt_thong_tin_dung"] += ok
                    if not ok:
                        loi.append(f"thong_tin_sai:{khoa}")
            # 4) mon khong co / da het lot vao gio
            sai = [x["ten"] for x in gio if x["ten"] not in MENU_BY_NAME or not MENU_BY_NAME[x["ten"]]["con_hang"]]
            if sai:
                tong["mon_ao_trong_gio"] += 1
                loi.append("mon_khong_co_hoac_het_trong_gio")
            if kq.get("loi"):
                tong["loi_dinh_dang"] += 1
            dong["loi"] = loi
            hd_ok &= not loi
            chi_tiet.append(dong)
            tong["so_luot"] += 1
            truoc = gio
            print(f"[{he}] {hd['id']} lượt {i}: {'ĐÚNG' if not loi else 'SAI ' + ', '.join(loi)}")
            if args.delay:
                time.sleep(args.delay)
        tong["so_hoi_thoai"] += 1
        tong["hoi_thoai_hoan_thanh"] += hd_ok

    p = tp / n_du if n_du else 0
    r = tp / n_vang if n_vang else 0
    t = tong
    chi_so = {
        "he": TEN_HE[he],
        "mo_hinh": getattr(getattr(sys_, "llm", None), "ten", "rasa" if he == "A" else "?"),
        "so_hoi_thoai": t["so_hoi_thoai"], "so_luot": t["so_luot"],
        "JGA_mon_so_luong": round(t["jga_mon"] / t["luot_co_dap_an"], 4),
        "JGA_day_du_ghi_chu": round(t["jga_day_du"] / t["luot_co_dap_an"], 4),
        "Precision": round(p, 4), "Recall": round(r, 4), "F1": round(2 * p * r / (p + r), 4) if p + r else 0,
        "Ti_le_hoan_thanh_hoi_thoai": round(t["hoi_thoai_hoan_thanh"] / t["so_hoi_thoai"], 4),
        "Do_chinh_xac_thong_tin": round(t["kt_thong_tin_dung"] / t["kt_thong_tin"], 4) if t["kt_thong_tin"] else None,
        "Goi_y_dat_rang_buoc": round(t["kt_rang_buoc_dung"] / t["kt_rang_buoc"], 4) if t["kt_rang_buoc"] else None,
        "Gui_don_dung_luc": round(t["gui_dung"] / t["luot_phai_gui"], 4) if t["luot_phai_gui"] else None,
        "So_lan_gui_don_chua_xac_nhan": t["gui_khi_chua_xac_nhan"],
        "So_luot_mon_ao_trong_gio": t["mon_ao_trong_gio"],
        "So_luot_loi_dinh_dang": t["loi_dinh_dang"],
        "Thoi_gian_TB_giay": round(sum(thoi_gian) / len(thoi_gian), 2) if thoi_gian else 0,
        "So_lan_goi_LLM_TB": round(sum(so_goi) / len(so_goi), 2) if so_goi else 0,
    }
    with (KQ_DIR / f"chi_tiet_{he}.jsonl").open("w", encoding="utf-8") as f:
        for d in chi_tiet:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    tep = KQ_DIR / "tong_hop.json"
    cu = json.loads(tep.read_text(encoding="utf-8")) if tep.exists() else {}
    cu[he] = chi_so
    tep.write_text(json.dumps(cu, ensure_ascii=False, indent=1), encoding="utf-8")
    return chi_so


# --------------------------------------------------------------------------
# Bieu do + bao cao
# --------------------------------------------------------------------------
def ve_va_bao_cao():
    tep = KQ_DIR / "tong_hop.json"
    if not tep.exists():
        print("Chưa có kết quả. Hãy chạy đánh giá trước.")
        return
    th = dict(sorted(json.loads(tep.read_text(encoding="utf-8")).items()))
    cot = ["JGA_mon_so_luong", "JGA_day_du_ghi_chu", "F1", "Ti_le_hoan_thanh_hoi_thoai", "Do_chinh_xac_thong_tin",
           "Gui_don_dung_luc"]
    nhan = ["JGA (món, SL)", "JGA (đủ ghi chú)", "F1", "Hoàn thành\nhội thoại", "Thông tin\nđúng", "Gửi đơn\nđúng lúc"]
    with (KQ_DIR / "tong_hop.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        khoa = list(next(iter(th.values())).keys())
        w.writerow(khoa)
        for v in th.values():
            w.writerow([v.get(k) for k in khoa])
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        mau = {"A": "#9CA3AF", "B": "#C2410C", "C": "#0F766E"}
        fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
        n = len(th)
        rong = 0.8 / n
        for j, (he, v) in enumerate(th.items()):
            gt = [(v.get(c) or 0) * 100 for c in cot]
            xs = [i + (j - (n - 1) / 2) * rong for i in range(len(cot))]
            ax.bar(xs, gt, width=rong * 0.92, color=mau.get(he, "#555"), label=v["he"])
            for x, y in zip(xs, gt):
                ax.text(x, y + 1, f"{y:.0f}", ha="center", va="bottom", fontsize=8)
        ax.set_xticks(range(len(cot)), nhan, fontsize=9)
        ax.set_ylim(0, 112)
        ax.set_ylabel("%")
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, fontsize=9, loc="upper center", ncol=n, bbox_to_anchor=(0.5, 1.12))
        fig.tight_layout()
        fig.savefig(KQ_DIR / "bieu_do_so_sanh.png", facecolor="white")
        print("Đã vẽ", KQ_DIR / "bieu_do_so_sanh.png")
    except ImportError:
        print("Chưa cài matplotlib nên bỏ qua biểu đồ.")

    dong = ["# Kết quả đánh giá tự động", "", "| Chỉ số | " + " | ".join(v["he"] for v in th.values()) + " |",
            "|---|" + "---|" * len(th)]
    for k in next(iter(th.values())):
        if k == "he":
            continue
        dong.append(f"| {k} | " + " | ".join(str(v.get(k)) for v in th.values()) + " |")
    dong += ["", "## Các lượt sai (để phân tích lỗi)", ""]
    for he in th:
        tct = KQ_DIR / f"chi_tiet_{he}.jsonl"
        if not tct.exists():
            continue
        dong.append(f"### {TEN_HE[he]}")
        for l in tct.read_text(encoding="utf-8").splitlines():
            d = json.loads(l)
            if d["loi"]:
                dong.append(f"- {d['hoi_thoai']} lượt {d['luot']} \"{d['khach']}\": {', '.join(d['loi'])}")
        dong.append("")
    (KQ_DIR / "BAO_CAO_KET_QUA.md").write_text("\n".join(dong), encoding="utf-8")
    print("Đã ghi", KQ_DIR / "BAO_CAO_KET_QUA.md")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--he", nargs="*", default=[], help="Các hệ cần đánh giá: A B C")
    ap.add_argument("--gioi-han", type=int, default=0, help="Chỉ chạy N hội thoại đầu")
    ap.add_argument("--delay", type=float, default=0, help="Nghỉ giữa các lượt (giây) để tránh giới hạn API")
    ap.add_argument("--rasa-url", default="http://localhost:5005")
    ap.add_argument("--gia-lap", action="store_true", help="Dùng LLM giả lập (chỉ để kiểm tra code)")
    ap.add_argument("--ve", action="store_true", help="Chỉ vẽ biểu đồ và báo cáo")
    ap.add_argument("--thu-muc", default="results", help="Thư mục lưu kết quả, vd results_tinh_chinh")
    a = ap.parse_args()
    global KQ_DIR
    KQ_DIR = GOC / a.thu_muc
    for he in a.he:
        cs = danh_gia_he(he.upper(), a)
        print(json.dumps(cs, ensure_ascii=False, indent=1))
    ve_va_bao_cao()


if __name__ == "__main__":
    main()
