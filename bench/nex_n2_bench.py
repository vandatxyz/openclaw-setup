#!/usr/bin/env python3
import json, os, time, urllib.request, urllib.error, re, sys

KEY = os.environ.get("OR_KEY", "").strip()
MODEL = "nex-agi/nex-n2-pro:free"
URL = "https://openrouter.ai/api/v1/chat/completions"

QUESTIONS = [
    {
        "id": 1, "cat": "Toán cơ bản",
        "q": "Tính: 17 * 23 + 145 - 60 / 4. Chỉ trả về con số kết quả cuối cùng.",
        "answer": "521",
        "check": lambda t: "521" in t,
    },
    {
        "id": 2, "cat": "Logic suy luận",
        "q": "Tất cả con mèo đều là động vật. Một số động vật biết bơi. Hỏi: có thể kết luận chắc chắn rằng một số con mèo biết bơi không? Trả lời CÓ hoặc KHÔNG và giải thích ngắn.",
        "answer": "KHÔNG",
        "check": lambda t: re.search(r"\bkh[oô]ng\b", t.lower()[:80]) is not None,
    },
    {
        "id": 3, "cat": "Lập trình Python",
        "q": "Viết một hàm Python `is_palindrome(s)` trả về True nếu chuỗi là palindrome (bỏ qua hoa thường và khoảng trắng). Chỉ trả về code.",
        "answer": "function correctness",
        "check": lambda t: ("def is_palindrome" in t) and ("return" in t),
    },
    {
        "id": 4, "cat": "Toán đố",
        "q": "Một cái ao có lá sen, mỗi ngày diện tích lá sen tăng gấp đôi. Sau 30 ngày thì lá sen phủ kín ao. Hỏi ngày thứ mấy thì lá sen phủ nửa ao? Trả về số ngày.",
        "answer": "29",
        "check": lambda t: re.search(r"\b29\b", t) is not None,
    },
    {
        "id": 5, "cat": "Kiến thức chung",
        "q": "Hành tinh nào trong hệ Mặt Trời có nhiều mặt trăng được xác nhận nhất tính đến nay? Trả lời tên hành tinh.",
        "answer": "Sao Thổ (Saturn)",
        "check": lambda t: ("thổ" in t.lower()) or ("saturn" in t.lower()),
    },
    {
        "id": 6, "cat": "Tiếng Việt - ngữ pháp",
        "q": "Sửa lỗi chính tả trong câu sau và viết lại câu đúng: 'Tôi rất thít ăn cơm xườn vào buổi xáng.'",
        "answer": "thích, sườn, sáng",
        "check": lambda t: ("thích" in t.lower()) and ("sườn" in t.lower()) and ("sáng" in t.lower()),
    },
    {
        "id": 7, "cat": "Suy luận nhiều bước",
        "q": "An hơn Bình 3 tuổi. Bình kém Cường 5 tuổi. Tổng tuổi của ba người là 64. Hỏi An bao nhiêu tuổi? Trả về số tuổi của An.",
        "answer": "24",
        "check": lambda t: re.search(r"\b24\b", t) is not None,
    },
    {
        "id": 8, "cat": "Instruction following",
        "q": "Liệt kê đúng 3 loại trái cây có màu đỏ, mỗi loại trên một dòng, đánh số 1. 2. 3. Không thêm bất kỳ chữ nào khác.",
        "answer": "exactly 3 numbered lines",
        "check": lambda t: len([l for l in t.strip().splitlines() if re.match(r"^\s*[123][\.\)]", l)]) == 3,
    },
    {
        "id": 9, "cat": "Code debug",
        "q": "Đoạn code Python sau bị lỗi gì và sửa thế nào? `def add(a, b): return a + b\\nprint(add(5))`. Giải thích ngắn gọn.",
        "answer": "missing argument b",
        "check": lambda t: ("thiếu" in t.lower() or "missing" in t.lower() or "argument" in t.lower() or "tham số" in t.lower()),
    },
    {
        "id": 10, "cat": "Toán logic",
        "q": "Dãy số: 2, 6, 12, 20, 30, ... Số tiếp theo là gì? Trả về con số.",
        "answer": "42",
        "check": lambda t: re.search(r"\b42\b", t) is not None,
    },
    {
        "id": 11, "cat": "Reasoning bẫy",
        "q": "Nếu 5 cái máy làm 5 sản phẩm trong 5 phút, thì 100 cái máy làm 100 sản phẩm trong bao nhiêu phút? Trả về số phút.",
        "answer": "5",
        "check": lambda t: re.search(r"\b5\b", t.strip()[:60]) is not None and "100" not in t.strip()[:5],
    },
]

def ask(q):
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": q}],
        "max_tokens": 1200,
        "temperature": 0.3,
    }).encode()
    req = urllib.request.Request(URL, data=body, headers={
        "Authorization": f"Bearer {KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://9router.local",
        "X-Title": "nex-bench",
    })
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            j = json.load(r)
        dt = time.time() - t0
        msg = j["choices"][0]["message"]
        content = msg.get("content") or ""
        usage = j.get("usage", {})
        return content, dt, usage, None
    except urllib.error.HTTPError as e:
        return "", time.time()-t0, {}, f"HTTP {e.code}: {e.read().decode()[:200]}"
    except Exception as e:
        return "", time.time()-t0, {}, str(e)

results = []
print(f"Benchmark model: {MODEL}\n" + "="*60)
for item in QUESTIONS:
    content, dt, usage, err = ask(item["q"])
    if err:
        ok = False
        print(f"[{item['id']:2}] {item['cat']:22} ERROR: {err}")
    else:
        try:
            ok = bool(item["check"](content))
        except Exception:
            ok = False
        mark = "✅" if ok else "❌"
        toks = usage.get("completion_tokens", "?")
        print(f"[{item['id']:2}] {item['cat']:22} {mark}  {dt:5.1f}s  out={toks}tok")
    results.append({
        "id": item["id"], "cat": item["cat"], "q": item["q"],
        "expected": item["answer"], "ok": ok, "latency": round(dt,2),
        "usage": usage, "answer": content, "error": err,
    })
    time.sleep(2)

score = sum(1 for r in results if r["ok"])
avg_lat = sum(r["latency"] for r in results)/len(results)
print("="*60)
print(f"ĐIỂM: {score}/{len(QUESTIONS)}  |  Latency TB: {avg_lat:.1f}s")

with open("/root/.openclaw/workspace/bench/nex_n2_results.json", "w") as f:
    json.dump({"model": MODEL, "score": f"{score}/{len(QUESTIONS)}",
               "avg_latency": round(avg_lat,2), "results": results}, f,
              ensure_ascii=False, indent=2)
print("Chi tiết: bench/nex_n2_results.json")
