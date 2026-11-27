"""Hai he thong dua tren LLM de so sanh:

- He C (de xuat): LLM + goi cong cu. LLM hieu cau va dieu phoi; cong cu giu gio hang,
  tra thuc don, tinh tien. Vong lap: LLM -> (goi cong cu -> tra ket qua)* -> cau tra loi.
- He B (doi chung): LLM chi dung cau lenh. Toan bo thuc don nam trong prompt, LLM tu nho
  gio hang va tu tinh tien (giong y tuong SyncTOD dua co so du lieu JSON vao prompt).
"""
import json
import re
import time

from .menu import MENU_BY_NAME, dinh_dang_tien, tim_mon
from .prompts import tao_prompt
from .tools import TOOLS, Phien, goi_cong_cu

SO_VONG_TOI_DA = 8
NUT_MAC_DINH = ["Xem thực đơn", "Gợi ý món", "Gọi nhân viên"]


def _the_mon(ten, so_luong=None):
    m = MENU_BY_NAME.get(ten)
    if not m:
        return None
    return {"ten": ten, "gia": dinh_dang_tien(m["gia"]), "anh": "/img/" + m["anh"], "con_hang": m["con_hang"],
            "mo_ta": m["mo_ta"], "so_luong": so_luong}


class TroLy:
    def __init__(self, he="C", llm=None, so_ban="05"):
        if he not in ("B", "C"):
            raise ValueError("he phải là 'B' hoặc 'C'")
        if llm is None:
            from .llm import LLM
            llm = LLM()
        self.he, self.llm = he, llm
        self.phien = Phien(so_ban=so_ban)
        self.messages = [{"role": "system", "content": tao_prompt(he, so_ban)}]

    # ------------------------------------------------------------------
    def tra_loi(self, cau_khach: str) -> dict:
        t0 = time.time()
        self.messages.append({"role": "user", "content": cau_khach})
        if self.he == "C":
            reply, trace, so_lan, loi = self._vong_lap_cong_cu()
        else:
            reply, trace, so_lan, loi = self._chi_cau_lenh()
        return {
            "reply": reply,
            "trace": trace,
            "gio_hang": [{**x, "anh": "/img/" + MENU_BY_NAME[x["ten"]]["anh"]} if x["ten"] in MENU_BY_NAME else x
                         for x in self.phien.gio_hang],
            "tam_tinh": dinh_dang_tien(self.phien.tam_tinh()),
            "don_da_gui": self.phien.don_da_gui,
            "nut": self._nut(trace),
            "the_mon": self._cac_the(trace),
            "so_lan_goi_llm": so_lan,
            "thoi_gian": round(time.time() - t0, 2),
            "loi": loi,
        }

    # ---------------------------- He C --------------------------------
    def _vong_lap_cong_cu(self):
        trace, so_lan = [], 0
        for _ in range(SO_VONG_TOI_DA):
            resp = self.llm.chat(self.messages, tools=TOOLS)
            so_lan += 1
            msg = resp.choices[0].message
            calls = msg.tool_calls or []
            # Giu nguyen thong diep cua mo hinh (ke ca truong phu nhu chu ky suy luan cua Gemini)
            self.messages.append(msg.model_dump(exclude_none=True))
            if not calls:
                return (msg.content or "").strip() or "Mình chưa rõ ý bạn, bạn nói lại giúp mình nhé.", trace, so_lan, None
            for c in calls:
                try:
                    tham_so = json.loads(c.function.arguments or "{}")
                except json.JSONDecodeError:
                    tham_so, kq = {}, {"loi": "Tham số không phải JSON hợp lệ"}
                else:
                    kq = goi_cong_cu(self.phien, c.function.name, tham_so)
                trace.append({"cong_cu": c.function.name, "tham_so": tham_so, "ket_qua": kq})
                self.messages.append({"role": "tool", "tool_call_id": c.id,
                                      "content": json.dumps(kq, ensure_ascii=False)})
        return "Xin lỗi, mình đang xử lý chưa xong. Bạn nhắn lại giúp mình nhé.", trace, so_lan, "qua_so_vong"

    # ---------------------------- He B --------------------------------
    def _chi_cau_lenh(self):
        resp = self.llm.chat(self.messages)
        noi_dung = resp.choices[0].message.content or ""
        self.messages.append({"role": "assistant", "content": noi_dung})
        loi = None
        m = re.search(r"<STATE>(.*?)</STATE>", noi_dung, flags=re.S)
        reply = re.sub(r"<STATE>.*?</STATE>", "", noi_dung, flags=re.S).strip()
        if not m:
            loi = "thieu_STATE"
        else:
            try:
                st = json.loads(m.group(1))
                gio = []
                for x in st.get("gio_hang", []):
                    ten = tim_mon(x.get("ten", "")) or x.get("ten", "")
                    sl = int(x.get("so_luong", 1) or 1)
                    gia = MENU_BY_NAME[ten]["gia"] if ten in MENU_BY_NAME else 0
                    gio.append({"ten": ten, "so_luong": sl, "ghi_chu": x.get("ghi_chu", "") or "",
                                "don_gia": gia, "thanh_tien": gia * sl})
                if st.get("da_gui_don") and self.phien.gio_hang:
                    self.phien.don_da_gui.append({"ma": "B", "mon": self.phien.gio_hang,
                                                  "tong": self.phien.tam_tinh()})
                self.phien.gio_hang = gio
            except (json.JSONDecodeError, ValueError, TypeError, AttributeError):
                loi = "STATE_sai_dinh_dang"
        return reply, [], 1, loi

    # ------------------------- Giao dien -------------------------------
    def _nut(self, trace):
        ten = [t["cong_cu"] for t in trace]
        kq = {t["cong_cu"]: t["ket_qua"] for t in trace}
        if "xem_lai_don" in kq and kq["xem_lai_don"].get("ket_qua") == "cho_xac_nhan" and "gui_don" not in kq:
            return ["Xác nhận gửi đơn", "Gọi thêm món"]
        if any(t["cong_cu"] == "them_mon" and t["ket_qua"].get("ket_qua") == "het_hang" for t in trace):
            return ["Đổi món", "Không đổi"]
        if "goi_y_mon" in ten and kq["goi_y_mon"].get("so_mon"):
            return ["Thêm tất cả vào giỏ", "Xem thực đơn"]
        if "gui_don" in kq and kq["gui_don"].get("ket_qua") == "da_gui":
            return ["Gọi nhân viên", "Thanh toán"]
        if self.phien.gio_hang:
            return ["Xem giỏ hàng", "Gửi đơn"]
        return NUT_MAC_DINH

    def _cac_the(self, trace):
        the = []
        for t in trace:
            kq, ten = t["ket_qua"], t["cong_cu"]
            if ten in ("tra_thuc_don", "goi_y_mon"):
                the = [_the_mon(m["ten"], m.get("so_luong_goi_y")) for m in kq.get("mon", [])]
            elif ten == "xem_chi_tiet_mon" and kq.get("tim_thay"):
                the = [_the_mon(kq["ten"])]
            elif ten == "them_mon" and kq.get("ket_qua") == "het_hang" and kq.get("goi_y_thay_the"):
                the = [_the_mon(kq["goi_y_thay_the"]["ten"])]
        return [x for x in the if x][:12]
