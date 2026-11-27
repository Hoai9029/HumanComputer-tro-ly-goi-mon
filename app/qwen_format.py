"""Dinh dang hoi thoai theo mau (chat template) cua Qwen2.5 co goi cong cu.

Dung CHUNG cho:
- huan luyen (training/huan_luyen.py): bien hoi thoai thanh chuoi van ban + danh dau phan can hoc
- danh gia (training/danh_gia_mo_hinh.py)
- chay that trong ung dung (app/llm.py, provider "tinh_chinh")
=> mo hinh luc chay nhin thay DUNG dinh dang nhu luc hoc.

Mau goc cua Qwen2.5: cong cu dat trong the <tools>, mo hinh goi cong cu bang
<tool_call>{"name": ..., "arguments": {...}}</tool_call>, ket qua tra ve trong <tool_response>.
"""
import json
import re

from .menu import TEN_QUAN

# Cau lenh he thong gon cho mo hinh nho (cung y voi PROMPT_HE_C nhung ngan hon de huan luyen nhanh)
PROMPT_NHO = (
    f"Bạn là trợ lý gọi món tại bàn của {TEN_QUAN}, Bàn {{so_ban}}. Khách nhắn tiếng Việt, có thể không dấu, viết tắt, gõ sai.\n"
    "Quy tắc: không tự nghĩ ra món, giá hay tình trạng còn/hết, mọi thông tin lấy từ công cụ; "
    "mỗi món khách gọi thì gọi them_mon một lần, giữ đúng số lượng và ghi chú; "
    "món hết thì báo và giới thiệu món thay thế, chỉ thêm khi khách đồng ý; món không có thì nói rõ; "
    "gợi ý thì gọi goi_y_mon, chỉ thêm vào giỏ khi khách đồng ý; "
    "khách muốn chốt đơn thì gọi xem_lai_don và hỏi xác nhận, chỉ gọi gui_don ở lượt sau khi khách đồng ý; "
    "'món đó' là món vừa nhắc; câu mơ hồ thì hỏi lại; câu ngoài phạm vi thì từ chối lịch sự. "
    "Trả lời ngắn gọn, xưng mình, gọi khách là bạn, không dùng biểu tượng cảm xúc."
)

_HUONG_DAN_TOOLS = (
    "\n\n# Tools\n\nYou may call one or more functions to assist with the user query.\n\n"
    "You are provided with function signatures within <tools></tools> XML tags:\n<tools>\n{tools}\n</tools>\n\n"
    "For each function call, return a json object with function name and arguments within "
    "<tool_call></tool_call> XML tags:\n<tool_call>\n{{\"name\": <function-name>, \"arguments\": <args-json-object>}}\n</tool_call>"
)


def _dumps(x):
    return json.dumps(x, ensure_ascii=False, separators=(",", ":"))


def _gon_json(s):
    try:
        return _dumps(json.loads(s))
    except (json.JSONDecodeError, TypeError):
        return s


def tools_gon(tools):
    """Rut gon mo ta cong cu (bo mo ta tham so, chi giu cau dau) -> prompt ngan hon ~1/2,
    huan luyen nhanh hon. Mo hinh tinh chinh luon dung ban rut gon nay ca luc hoc lan luc chay."""
    ra = []
    for t in tools:
        f = t["function"]
        props = {}
        for k, v in f.get("parameters", {}).get("properties", {}).items():
            v2 = {"type": v["type"]}
            if "enum" in v:
                v2["enum"] = v["enum"]
            if "items" in v:
                v2["items"] = v["items"]
            props[k] = v2
        g = {"name": f["name"], "description": f["description"].split(". ")[0].rstrip(".")}
        if props:
            g["parameters"] = {"type": "object", "properties": props, "required": f["parameters"].get("required", [])}
        ra.append({"type": "function", "function": g})
    return ra


def he_thong(tools, so_ban="05", prompt=None):
    p = (prompt or PROMPT_NHO).replace("{so_ban}", so_ban)
    if tools:
        p += _HUONG_DAN_TOOLS.format(tools="\n".join(_dumps(t) for t in tools_gon(tools)))
    return p


def _tro_ly(m):
    """Noi dung luot assistant (van ban + cac lenh goi cong cu)."""
    phan = []
    if m.get("content"):
        phan.append(m["content"])
    for c in m.get("tool_calls") or []:
        f = c["function"]
        args = f["arguments"]
        args = json.loads(args) if isinstance(args, str) else args
        phan.append("<tool_call>\n" + _dumps({"name": f["name"], "arguments": args}) + "\n</tool_call>")
    return "\n".join(phan)


def doan_van(messages, tools, so_ban="05"):
    """Chuyen hoi thoai thanh danh sach (doan_van_ban, la_phan_can_hoc).

    Phan can hoc (loss) = noi dung cac luot assistant + <|im_end|>. Con lai chi lam ngu canh.
    messages[0] co the la system (se bi thay bang PROMPT_NHO + tools).
    """
    out = [("<|im_start|>system\n" + he_thong(tools, so_ban) + "<|im_end|>\n", False)]
    i = 1 if messages and messages[0]["role"] == "system" else 0
    while i < len(messages):
        m = messages[i]
        if m["role"] == "user":
            out.append(("<|im_start|>user\n" + m["content"] + "<|im_end|>\n", False))
        elif m["role"] == "assistant":
            out.append(("<|im_start|>assistant\n", False))
            out.append((_tro_ly(m) + "<|im_end|>", True))
            out.append(("\n", False))
        elif m["role"] == "tool":
            kq = []
            while i < len(messages) and messages[i]["role"] == "tool":
                kq.append("<tool_response>\n" + _gon_json(messages[i]["content"]) + "\n</tool_response>")
                i += 1
            out.append(("<|im_start|>user\n" + "\n".join(kq) + "<|im_end|>\n", False))
            continue
        i += 1
    return out


def tao_prompt(messages, tools, so_ban="05"):
    """Chuoi dau vao de mo hinh sinh luot assistant tiep theo."""
    return "".join(t for t, _ in doan_van(messages, tools, so_ban)) + "<|im_start|>assistant\n"


_TC = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)


def doc_dau_ra(text):
    """Tach van ban va cac lenh goi cong cu tu dau ra cua mo hinh.

    Tra ve (noi_dung, [(ten_cong_cu, tham_so_dict)]). Lenh goi hong JSON bi bo qua.
    """
    text = text.split("<|im_end|>")[0]
    calls = []
    for m in _TC.finditer(text):
        try:
            obj = json.loads(m.group(1))
            calls.append((obj["name"], obj.get("arguments") or {}))
        except (json.JSONDecodeError, KeyError, TypeError):
            continue
    noi_dung = _TC.sub("", text).strip()
    noi_dung = re.sub(r"</?tool_call>", "", noi_dung).strip()
    return noi_dung, calls
