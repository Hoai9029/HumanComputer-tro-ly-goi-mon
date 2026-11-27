"""Ket noi mo hinh ngon ngu lon.

Ho tro:
- gemini : Google Gemini qua API GOC cua Google (generateContent), gui key qua header
           "x-goog-api-key" -> dung duoc ca key moi dang "AQ." lan key cu dang "AIza".
- ollama : mo hinh chay tren may (vd. qwen2.5:7b) qua API tuong thich OpenAI.
- openai : OpenAI hoac dich vu tuong thich OpenAI.
- tinh_chinh : mo hinh Qwen2.5 DA TINH CHINH bang LoRA tren du lieu goi mon cua nhom (training/),
           chay tren may qua Ollama. Dung dung dinh dang hoi thoai luc huan luyen (app/qwen_format.py).
Cau hinh trong file .env (xem .env.example).

Du lieu hoi thoai trong agent.py luon theo dinh dang OpenAI (role/content/tool_calls);
lop GeminiGoc tu chuyen doi qua lai voi dinh dang cua Gemini.
"""
import json
import os
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

MAC_DINH = {
    "gemini": {"base_url": "https://generativelanguage.googleapis.com/v1beta", "model": "gemini-3.8-flash",
               "key_env": "GEMINI_API_KEY"},
    "ollama": {"base_url": "http://localhost:11434/v1", "model": "qwen2.5:7b", "key_env": None},
    "openai": {"base_url": None, "model": "gpt-4o-mini", "key_env": "OPENAI_API_KEY"},
    "tinh_chinh": {"base_url": "http://localhost:11434", "model": "bienxanh-qwen", "key_env": None},
}


def cau_hinh():
    provider = (os.getenv("LLM_PROVIDER") or "gemini").strip().lower()
    if provider not in MAC_DINH:
        raise ValueError(f"LLM_PROVIDER '{provider}' không hợp lệ. Chọn: gemini, ollama, openai, tinh_chinh")
    md = MAC_DINH[provider]
    key = (os.getenv(md["key_env"], "") if md["key_env"] else "ollama").strip().strip('"').strip("'")
    if md["key_env"] and (not key or key.startswith("dan_key")):
        raise RuntimeError(f"Chưa có {md['key_env']} trong file .env (dán API key thật vào)")
    return {
        "provider": provider,
        "model": (os.getenv("LLM_MODEL") or md["model"]).strip(),
        "base_url": os.getenv("LLM_BASE_URL") or md["base_url"],
        "api_key": key,
        "temperature": float(os.getenv("LLM_TEMPERATURE", "0.2")),
    }


class LoiLLM(Exception):
    pass


# ---------------------------------------------------------------------------
# Doi tuong tra ve giong cau truc cua thu vien openai (agent.py dung chung)
# ---------------------------------------------------------------------------
class _Fn:
    def __init__(self, name, arguments):
        self.name, self.arguments = name, arguments


class _Call:
    def __init__(self, id_, name, args):
        self.id, self.type, self.function = id_, "function", _Fn(name, json.dumps(args, ensure_ascii=False))


class _Msg:
    def __init__(self, content, tool_calls, raw_parts):
        self.content, self.tool_calls, self._raw = content, tool_calls or None, raw_parts

    def model_dump(self, exclude_none=False):
        d = {"role": "assistant", "content": self.content, "_gemini_parts": self._raw}
        if self.tool_calls:
            d["tool_calls"] = [{"id": c.id, "type": "function",
                                "function": {"name": c.function.name, "arguments": c.function.arguments}}
                               for c in self.tool_calls]
        return {k: v for k, v in d.items() if v is not None} if exclude_none else d


class _Resp:
    def __init__(self, msg):
        self.choices = [type("Choice", (), {"message": msg})()]


# ---------------------------------------------------------------------------
# Gemini – API goc
# ---------------------------------------------------------------------------
class GeminiGoc:
    def __init__(self, cfg):
        import httpx
        self.cfg = cfg
        self.http = httpx.Client(timeout=120, headers={"x-goog-api-key": cfg["api_key"],
                                                       "Content-Type": "application/json"})
        self.url = f"{cfg['base_url'].rstrip('/')}/models/{cfg['model']}:generateContent"
        self._ho_tro_thinking = True

    @staticmethod
    def _tools(tools):
        decl = []
        for t in tools or []:
            f = dict(t["function"])
            if not f.get("parameters", {}).get("properties"):
                f.pop("parameters", None)          # cong cu khong co tham so
            decl.append(f)
        return [{"functionDeclarations": decl}] if decl else None

    @staticmethod
    def _contents(messages):
        system, contents, ten_theo_id = None, [], {}
        for m in messages:
            r = m.get("role")
            if r == "system":
                system = {"parts": [{"text": m["content"]}]}
            elif r == "user":
                contents.append({"role": "user", "parts": [{"text": m["content"]}]})
            elif r == "assistant":
                for c in m.get("tool_calls") or []:
                    ten_theo_id[c["id"]] = c["function"]["name"]
                if m.get("_gemini_parts"):
                    parts = m["_gemini_parts"]      # giu nguyen (ke ca thoughtSignature)
                else:
                    parts = ([{"text": m["content"]}] if m.get("content") else []) + [
                        {"functionCall": {"name": c["function"]["name"], "args": json.loads(c["function"]["arguments"])}}
                        for c in m.get("tool_calls") or []]
                if parts:
                    contents.append({"role": "model", "parts": parts})
            elif r == "tool":
                part = {"functionResponse": {"name": ten_theo_id.get(m["tool_call_id"], "cong_cu"),
                                             "response": {"ket_qua": json.loads(m["content"])}}}
                if contents and contents[-1]["role"] == "user" and "functionResponse" in contents[-1]["parts"][0]:
                    contents[-1]["parts"].append(part)  # gop cac ket qua cong cu cua cung mot luot
                else:
                    contents.append({"role": "user", "parts": [part]})
        return system, contents

    def chat(self, messages, tools=None):
        system, contents = self._contents(messages)
        body = {"contents": contents, "generationConfig": {"temperature": self.cfg["temperature"]}}
        if system:
            body["systemInstruction"] = system
        t = self._tools(tools)
        if t:
            body["tools"] = t
        muc = (os.getenv("LLM_THINKING") or "low").strip().lower()
        if muc != "mac_dinh" and self._ho_tro_thinking:
            # Gemini the he 3 mac dinh "suy nghi" lau; goi mon khong can suy luan sau -> giam de tra loi nhanh
            body["generationConfig"]["thinkingConfig"] = {"thinkingLevel": muc}
        t0 = time.time()
        r = self.http.post(self.url, json=body)
        if r.status_code == 400 and "thinking" in r.text.lower() and "thinkingConfig" in body["generationConfig"]:
            self._ho_tro_thinking = False           # mo hinh khong ho tro tuy chon nay -> goi lai binh thuong
            body["generationConfig"].pop("thinkingConfig")
            r = self.http.post(self.url, json=body)
        print(f"[LLM] {self.cfg['model']} trả lời sau {time.time() - t0:.1f} giây (HTTP {r.status_code})")
        if r.status_code != 200:
            raise LoiLLM(f"HTTP {r.status_code}: {r.text[:800]}")
        data = r.json()
        cands = data.get("candidates") or []
        if not cands:
            raise LoiLLM(f"Gemini không trả lời: {json.dumps(data, ensure_ascii=False)[:500]}")
        parts = cands[0].get("content", {}).get("parts", []) or []
        text = "".join(p.get("text", "") for p in parts if "text" in p and not p.get("thought"))
        calls = [_Call("call_" + uuid.uuid4().hex[:10], p["functionCall"]["name"], p["functionCall"].get("args", {}))
                 for p in parts if "functionCall" in p]
        return _Resp(_Msg(text or None, calls, parts))


# ---------------------------------------------------------------------------
# Ollama / OpenAI – API tuong thich OpenAI
# ---------------------------------------------------------------------------
class TuongThichOpenAI:
    def __init__(self, cfg):
        from openai import OpenAI
        self.cfg = cfg
        kw = {"api_key": cfg["api_key"]}
        if cfg["base_url"]:
            kw["base_url"] = cfg["base_url"]
        self.client = OpenAI(**kw)

    def chat(self, messages, tools=None):
        from openai import APIStatusError
        msgs = [{k: v for k, v in m.items() if k != "_gemini_parts"} for m in messages]
        kw = {"model": self.cfg["model"], "messages": msgs, "temperature": self.cfg["temperature"]}
        if tools:
            kw["tools"], kw["tool_choice"] = tools, "auto"
        try:
            return self.client.chat.completions.create(**kw)
        except APIStatusError as e:
            raise LoiLLM(f"HTTP {e.status_code}: {getattr(e.response, 'text', '')[:800]}") from e


# ---------------------------------------------------------------------------
# Mo hinh da tinh chinh (LoRA) chay qua Ollama, che do "raw": tu dung prompt giong luc huan luyen
# ---------------------------------------------------------------------------
class TinhChinhOllama:
    def __init__(self, cfg):
        import httpx
        self.cfg = cfg
        self.http = httpx.Client(timeout=300)
        self.url = cfg["base_url"].rstrip("/").removesuffix("/v1") + "/api/generate"

    def chat(self, messages, tools=None):
        from .qwen_format import doc_dau_ra, tao_prompt
        msgs = [{k: v for k, v in m.items() if k != "_gemini_parts"} for m in messages]
        prompt = tao_prompt(msgs, tools or [], so_ban=os.getenv("SO_BAN", "05"))
        body = {"model": self.cfg["model"], "prompt": prompt, "raw": True, "stream": False,
                "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 300, "stop": ["<|im_end|>"]}}
        t0 = time.time()
        r = self.http.post(self.url, json=body)
        print(f"[LLM] {self.cfg['model']} (tinh chỉnh) trả lời sau {time.time() - t0:.1f} giây (HTTP {r.status_code})")
        if r.status_code != 200:
            raise LoiLLM(f"HTTP {r.status_code}: {r.text[:500]}")
        noi_dung, calls = doc_dau_ra(r.json().get("response", ""))
        return _Resp(_Msg(noi_dung if not calls else (noi_dung or None),
                          [_Call("call_" + uuid.uuid4().hex[:10], ten, ts) for ten, ts in calls], None))


class LLM:
    """Diem goi chung. Tu thu lai khi bi gioi han toc do (429), qua tai (5xx) hoac loi mang."""

    def __init__(self, cfg=None):
        self.cfg = cfg or cau_hinh()
        self.ben = {"gemini": GeminiGoc, "tinh_chinh": TinhChinhOllama}.get(self.cfg["provider"], TuongThichOpenAI)(self.cfg)
        self.ten = f"{self.cfg['provider']}:{self.cfg['model']}"

    def chat(self, messages, tools=None, so_lan_thu=4):
        cho = 3
        for lan in range(so_lan_thu):
            try:
                return self.ben.chat(messages, tools)
            except LoiLLM as e:
                ma = str(e)[5:8]
                if ma == "429" and ("per day" in str(e).lower() or "perday" in str(e).lower()):
                    # Het luot mien phi TRONG NGAY: thu lai cung vo ich -> bao ngay
                    raise LoiLLM("Hết lượt gọi miễn phí trong ngày của mô hình " + self.cfg["model"]
                                 + ". Đổi LLM_MODEL sang mô hình khác trong .env, hoặc đợi lượt được làm mới.") from e
                if not (ma == "429" or ma.startswith("5")) or lan == so_lan_thu - 1:
                    raise
                loi = e
            except Exception as e:  # loi mang
                if "Connect" not in type(e).__name__ and "Timeout" not in type(e).__name__ or lan == so_lan_thu - 1:
                    raise
                loi = e
            print(f"[LLM] {str(loi)[:80]} – thử lại sau {cho} giây...")
            time.sleep(cho)
            cho = min(cho * 2, 20)
