"""LLM GIA LAP – chi dung de kiem tra code (vong lap goi cong cu, server, script danh gia)
khi chua co API key. Day KHONG phai mo hinh ngon ngu; so lieu chay bang gia lap khong
duoc dua vao bao cao.
"""
import json
import re
import uuid

from app.menu import MENU_BY_NAME, bo_dau, tim_mon


class _Fn:
    def __init__(self, name, arguments):
        self.name, self.arguments = name, arguments


class _Call:
    def __init__(self, name, args):
        self.id = "call_" + uuid.uuid4().hex[:8]
        self.type = "function"
        self.function = _Fn(name, json.dumps(args, ensure_ascii=False))


class _Msg:
    def __init__(self, content=None, tool_calls=None):
        self.content, self.tool_calls = content, tool_calls

    def model_dump(self, exclude_none=False):
        d = {"role": "assistant", "content": self.content}
        if self.tool_calls:
            d["tool_calls"] = [{"id": c.id, "type": "function",
                                "function": {"name": c.function.name, "arguments": c.function.arguments}}
                               for c in self.tool_calls]
        return {k: v for k, v in d.items() if v is not None} if exclude_none else d


class _Resp:
    def __init__(self, msg):
        self.choices = [type("C", (), {"message": msg})()]


SO = {"mot": 1, "hai": 2, "ba": 3, "bon": 4, "nam": 5}
GHI_CHU = ["it cay", "khong cay", "it da", "khong da", "ko da", "khong hanh", "it duong", "it ngot"]


def _tach_mon(cau):
    """Tim cac cum '[so] ten mon [ghi chu]' trong cau."""
    t = bo_dau(cau)
    phan = re.split(r",| va | voi |\bthem\b|\bcho\b|\blay\b", t)
    ds = []
    for p in phan:
        p = p.strip()
        m = re.match(r"(?:(\d+|mot|hai|ba|bon|nam)\s+)?(?:dia|ly|noi|phan|to|con\s)?\s*(.+)", p)
        if not m or not m.group(2):
            continue
        ghi = next((g for g in GHI_CHU if g in m.group(2)), "")
        ten_tho = m.group(2).replace(ghi, "").replace("nhe", "").replace("nha", "").strip()
        ten = None
        tu = ten_tho.split()
        for n in range(min(5, len(tu)), 0, -1):
            ten = tim_mon(" ".join(tu[:n]))
            if ten:
                break
        if ten:
            sl = m.group(1)
            sl = int(sl) if sl and sl.isdigit() else SO.get(sl, 1)
            ds.append((ten, sl, ghi.replace("ko", "khong")))
    return ds


class FakeLLM:
    ten = "gia_lap:luat"

    def __init__(self):
        self.cfg = {"model": "gia_lap"}

    def chat(self, messages, tools=None):
        if not tools:   # he B
            return _Resp(_Msg('Dạ vâng. <STATE>{"gio_hang": [], "da_gui_don": false}</STATE>'))
        cuoi = messages[-1]
        if cuoi["role"] == "tool":
            kq = [json.loads(m["content"]) for m in messages if m.get("role") == "tool"][-1]
            return _Resp(_Msg(self._noi(kq)))
        cau = cuoi["content"]
        t = bo_dau(cau)
        truoc = next((m for m in reversed(messages[:-1]) if m.get("role") == "tool"), None)
        vua_xem_lai = truoc and '"cho_xac_nhan"' in truoc["content"]
        if vua_xem_lai and re.search(r"\b(ok|dung|xac nhan|gui di)\b", t):
            return _Resp(_Msg(tool_calls=[_Call("gui_don", {"khach_da_xac_nhan": True})]))
        if re.search(r"gui don|chot|gui luon", t):
            return _Resp(_Msg(tool_calls=[_Call("xem_lai_don", {})]))
        if "thuc don" in t or "menu" in t:
            return _Resp(_Msg(tool_calls=[_Call("tra_thuc_don", {})]))
        if "goi y" in t:
            m = re.search(r"(\d+) nguoi", t)
            return _Resp(_Msg(tool_calls=[_Call("goi_y_mon", {"so_nguoi": int(m.group(1)) if m else None})]))
        if "tinh tien" in t or "hoa don" in t:
            return _Resp(_Msg(tool_calls=[_Call("xem_hoa_don", {})]))
        mon = _tach_mon(cau)
        if mon and re.search(r"\b(bo|bot|huy)\b", t):
            return _Resp(_Msg(tool_calls=[_Call("bot_mon", {"ten_mon": mon[0][0]})]))
        if mon:
            return _Resp(_Msg(tool_calls=[_Call("them_mon", {"ten_mon": a, "so_luong": b, "ghi_chu": c})
                                          for a, b, c in mon]))
        return _Resp(_Msg("Mình chỉ hỗ trợ gọi món tại quán thôi ạ. Bạn muốn gọi món gì?"))

    @staticmethod
    def _noi(kq):
        k = kq.get("ket_qua")
        if k == "da_them":
            return f"Đã thêm {kq['so_luong']} {kq['ten']}. Tạm tính {kq['gio_hang']['tam_tinh']}."
        if k == "het_hang":
            return f"{kq['ten']} đã hết. Bạn đổi sang {kq['goi_y_thay_the']['ten']} không?"
        if k == "khong_co_mon":
            return "Xin lỗi, quán không có món này."
        if k == "cho_xac_nhan":
            return f"Đơn của bạn tạm tính {kq['tam_tinh']}. Bạn xác nhận gửi đơn chứ?"
        if k == "da_gui":
            return f"Đã gửi đơn #{kq['ma_don']}, tổng {kq['tong']}."
        if "mon" in kq:
            return "\n".join(f"- {m['ten']}: {m['gia_hien_thi']}" for m in kq["mon"])
        return "Dạ vâng."
