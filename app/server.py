"""May chu web cho tro ly goi mon.

Chay:  uvicorn app.server:app --reload --port 8000
Mo trinh duyet: http://localhost:8000          (he C – LLM + cong cu)
                http://localhost:8000/?he=B    (he B – LLM chi dung cau lenh, de so sanh)
"""
import json
import time
import traceback
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .agent import TroLy

GOC = Path(__file__).resolve().parent.parent
load_dotenv(GOC / ".env")
LOG_DIR = GOC / "logs"
LOG_DIR.mkdir(exist_ok=True)

app = FastAPI(title="Trợ lý gọi món – Quán Ăn Biển Xanh")
app.mount("/img", StaticFiles(directory=GOC / "web" / "img"), name="img")

PHIEN: dict = {}          # session_id -> TroLy
_LLM = None               # dung chung mot ket noi LLM


def _llm():
    global _LLM
    if _LLM is None:
        import os
        if os.getenv("LLM_PROVIDER", "").lower() == "gia_lap":   # chi de kiem tra cai dat, khong phai LLM that
            import sys
            sys.path.insert(0, str(GOC / "tests"))
            from fake_llm import FakeLLM
            _LLM = FakeLLM()
        else:
            from .llm import LLM
            _LLM = LLM()
    return _LLM


def _ghi_log(ban_ghi: dict):
    tep = LOG_DIR / f"hoi_thoai_{datetime.now():%Y%m%d}.jsonl"
    with tep.open("a", encoding="utf-8") as f:
        f.write(json.dumps(ban_ghi, ensure_ascii=False) + "\n")


class YeuCauChat(BaseModel):
    session_id: str
    message: str
    he: str = "C"


class YeuCauReset(BaseModel):
    session_id: str


class PhanHoi(BaseModel):
    session_id: str
    luot: int
    danh_gia: str          # "huu_ich" | "chua_dung"
    ghi_chu: str = ""


@app.get("/")
def trang_chu():
    return FileResponse(GOC / "web" / "index.html")


@app.post("/api/chat")
def chat(yc: YeuCauChat):
    he = "B" if yc.he.upper() == "B" else "C"
    khoa = f"{he}:{yc.session_id}"
    try:
        if khoa not in PHIEN:
            PHIEN[khoa] = TroLy(he=he, llm=_llm())
        tl = PHIEN[khoa]
        kq = tl.tra_loi(yc.message.strip()[:500])
    except Exception as e:  # loi API key, mang, model... -> bao ro tren giao dien
        traceback.print_exc()
        return {"reply": f"Lỗi kết nối mô hình ngôn ngữ: {type(e).__name__}: {e}", "loi": "llm",
                "gio_hang": [], "tam_tinh": "0đ", "trace": [], "nut": [], "the_mon": [], "don_da_gui": []}
    luot = sum(1 for m in tl.messages if m.get("role") == "user")
    kq["luot"] = luot
    kq["he"] = he
    kq["mo_hinh"] = tl.llm.ten
    _ghi_log({"thoi_diem": datetime.now().isoformat(timespec="seconds"), "session": yc.session_id, "he": he,
              "mo_hinh": tl.llm.ten, "luot": luot, "khach": yc.message, "bot": kq["reply"],
              "cong_cu": [t["cong_cu"] for t in kq["trace"]],
              "goi_cong_cu": [{"ten": t["cong_cu"], "tham_so": t["tham_so"]} for t in kq["trace"]],
              "gio_hang": kq["gio_hang"],
              "thoi_gian": kq["thoi_gian"], "loi": kq["loi"]})
    return kq


@app.post("/api/reset")
def reset(yc: YeuCauReset):
    for he in ("B", "C"):
        PHIEN.pop(f"{he}:{yc.session_id}", None)
    return {"ok": True}


@app.post("/api/feedback")
def feedback(ph: PhanHoi):
    _ghi_log({"thoi_diem": datetime.now().isoformat(timespec="seconds"), "loai": "phan_hoi",
              **ph.model_dump()})
    return {"ok": True}


@app.get("/api/info")
def info():
    try:
        ten = _llm().ten
    except Exception as e:
        ten = f"chưa cấu hình ({e})"
    return {"mo_hinh": ten, "so_phien": len(PHIEN), "gio": time.strftime("%H:%M")}
