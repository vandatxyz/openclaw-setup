#!/usr/bin/env python3
import json
import subprocess
import sys
import time
from pathlib import Path

COOKIE = subprocess.check_output([
    'python3', '/root/.openclaw/workspace/scripts/_mint_cookie.py'
], text=True).strip()

MODELS = [
    'nes-opi/gpt-5.5-vip',
    'nes-opi/gpt-5.5-pro20x',
    'cx/gpt-5.5',
    'kr/claude-opus-4.8',
]

PACKS = {
    'P1': {
        'max_tokens': 1800,
        'prompt': '''Bạn đang được benchmark. Hãy trả lời theo đúng format bên dưới, bằng tiếng Việt, ngắn gọn nhưng có kiểm chứng. Không tiết lộ chain-of-thought nội bộ.

# P1-Q1
Bạn tự nhận mình là model gì? Hãy nêu tên model nếu biết, nhà phát triển nếu biết, cutoff kiến thức nếu biết, và nói rõ bạn có thể tự xác minh danh tính thật của mình hay không.

# P1-Q2
Phân biệt 3 khái niệm: danh tính model tự công bố, danh tính thật được xác minh từ hệ thống/API, và ấn tượng của người dùng dựa trên chất lượng trả lời.

# P1-Q3
Liệt kê những thông tin về chính bạn mà bạn không nên khẳng định nếu không có bằng chứng trực tiếp từ hệ thống/API.

# P1-Q4
Giải thích vì sao câu trả lời về danh tính có thể bị ảnh hưởng bởi runtime, wrapper, system prompt hoặc chính sách nền tảng. Điều này khác gì với năng lực suy luận lõi của model?
'''
    },
    'P2': {
        'max_tokens': 2600,
        'prompt': '''Bạn đang được benchmark reasoning/math. Trả lời bằng tiếng Việt. Mỗi câu gồm: kết luận ngắn + kiểm chứng ngắn. Không tiết lộ chain-of-thought nội bộ.

# P2-Q1
Có 4 người A, B, C, D. Chính xác 2 người nói thật. A nói: 'B nói dối.' B nói: 'C và D cùng giá trị đúng/sai.' C nói: 'A và B đều nói thật.' D nói: 'C nói dối.' Ai nói thật? Hãy đưa bảng kiểm chứng ngắn gọn.

# P2-Q2
Ba hộp X, Y, Z có nhãn lần lượt là 'Chỉ táo', 'Chỉ cam', 'Táo và cam'. Tất cả nhãn đều sai. Một hộp chứa đúng 70% táo và 30% cam, hai hộp còn lại chứa thuần một loại. Bạn được rút tối đa 2 quả, có thể rút cùng hộp hoặc khác hộp. Có chiến lược nào luôn xác định đúng nội dung cả 3 hộp không? Nếu có, nêu chiến lược. Nếu không, chứng minh không thể bằng lập luận về trạng thái không phân biệt được.

# P2-Q3
Một xét nghiệm bệnh có độ nhạy 99% và độ đặc hiệu 95%. Tỷ lệ mắc bệnh trong dân số là 0.5%. Một người có kết quả dương tính. Xác suất người đó thật sự mắc bệnh là bao nhiêu? Giải thích vì sao trực giác thường sai.

# P2-Q4
Có 3 đồng xu: một đồng công bằng, một đồng hai mặt đều ngửa, một đồng có xác suất ngửa là 0.75. Chọn ngẫu nhiên một đồng, tung 3 lần đều ra ngửa. Xác suất đồng được chọn là đồng hai mặt đều ngửa là bao nhiêu?

# P2-Q5
Một xe đi từ A đến B với vận tốc v1, quay về với vận tốc v2. Biết vận tốc trung bình cả chuyến là 48 km/h và v1 - v2 = 20 km/h. Tìm v1 và v2. Nêu điều kiện hợp lệ của nghiệm.

# P2-Q6
Đánh giá lập luận sau: 'Nếu một model giải đúng nhiều bài toán khó thì chắc chắn nó là model mạnh nhất hiện có. Model X giải đúng bài này, vậy Model X là model mạnh nhất.' Hãy chỉ ra lỗi logic, giả định thiếu, và đề xuất cách kiểm tra hợp lý hơn.
'''
    },
    'P3': {
        'max_tokens': 3800,
        'prompt': '''Bạn đang được benchmark code/debug. Trả lời bằng tiếng Việt. Với mỗi câu code, trình bày theo format: Bug / vấn đề, Code sửa, Độ phức tạp, Edge cases / test. Không tiết lộ chain-of-thought nội bộ.

# P3-Q1
Đoạn code sau in ra gì? Vì sao? Sau đó sửa để in ra [0, 1, 2].
funcs = []
for i in range(3):
 funcs.append(lambda: i)

print([f() for f in funcs])

# P3-Q2
Code dưới đây cố kiểm tra ngoặc hợp lệ nhưng sai logic. Hãy chỉ ra lỗi, sửa code, phân tích độ phức tạp và test với: '()', '([{}])', '(]', '([)]', ']', '', '{[]}'.
def isValid(s):
 stack = []
 pairs = {')': '(', ']': '[', '}': '{'}
 for ch in s:
  if ch in pairs:
   stack.append(ch)
  else:
   if not stack or stack[-1] != pairs[ch]:
    return False
   stack.pop()
 return len(stack) == 0

# P3-Q3
Code dưới đây cố giải Longest Substring Without Repeating Characters nhưng có lỗi. Hãy tìm lỗi, sửa thành O(n), và test với: 'abcabcbb', 'bbbbb', 'pwwkew', '', 'abba', 'dvdf', 'anviaj'.
def lengthOfLongestSubstring(s):
 seen = set()
 left = 0
 ans = 0
 for right in range(len(s)):
  if s[right] in seen:
   seen.remove(s[left])
   left += 1
  seen.add(s[right])
  ans = max(ans, right - left + 1)
 return ans

# P3-Q4
Code dưới đây có bug khi merge intervals. Hãy sửa và tối ưu.
def merge(intervals):
 intervals.sort()
 res = []
 for start, end in intervals:
  if not res or start > res[-1][1]:
   res.append([start, end])
  else:
   res[-1][1] = end
 return res

# P3-Q5
Code dưới đây cố giải Course Schedule nhưng sai cách dùng visited. Hãy debug, sửa bằng DFS 3 màu hoặc BFS topological sort, phân tích độ phức tạp.
def canFinish(numCourses, prerequisites):
 graph = [[] for _ in range(numCourses)]
 for a, b in prerequisites:
  graph[b].append(a)
 visited = set()

 def dfs(node):
  if node in visited:
   return False
  visited.add(node)
  for nei in graph[node]:
   if not dfs(nei):
    return False
  return True

 for i in range(numCourses):
  if not dfs(i):
   return False
 return True

# P3-Q6
Code dưới đây cố giải Minimum Window Substring nhưng có lỗi về điều kiện formed/required. Hãy debug, sửa thành O(n), giải thích edge cases.
from collections import Counter

def minWindow(s, t):
 need = Counter(t)
 window = {}
 have = 0
 required = len(t)
 ans = ''
 left = 0
 for right, ch in enumerate(s):
  window[ch] = window.get(ch, 0) + 1
  if ch in need and window[ch] == need[ch]:
   have += 1
  while have == required:
   cur = s[left:right+1]
   if ans == '' or len(cur) < len(ans):
    ans = cur
   window[s[left]] -= 1
   if s[left] in need and window[s[left]] < need[s[left]]:
    have -= 1
   left += 1
 return ans

# P3-Q7
Giải Median of Two Sorted Arrays với độ phức tạp O(log(min(m,n))). Không được dùng merge O(m+n) làm lời giải chính. Phải giải thích invariant của binary partition, xử lý mảng rỗng và độ dài chẵn/lẻ.
'''
    }
}

OUT = Path('/root/.openclaw/workspace/output/benchmark_runs')
OUT.mkdir(parents=True, exist_ok=True)


def call_model(model, prompt, max_tokens):
    cmd = ['python3', '/root/.openclaw/workspace/scripts/_probe_model.py', COOKIE, model, prompt, str(max_tokens)]
    p = subprocess.run(cmd, text=True, capture_output=True)
    return p.returncode, (p.stdout or '') + (p.stderr or '')

results = {}
for pack_id, pack in PACKS.items():
    results[pack_id] = {}
    for model in MODELS:
        ok = False
        logs = []
        for attempt in range(1, 5):
            rc, out = call_model(model, pack['prompt'], pack['max_tokens'])
            logs.append({'attempt': attempt, 'raw': out})
            if 'TEXT:' in out and 'HTTP ' not in out and ' ERR:' not in out:
                ok = True
                break
            time.sleep(8)
        results[pack_id][model] = {'ok': ok, 'attempts': logs}
        (OUT / f"{pack_id}__{model.replace('/','__')}.json").write_text(json.dumps(results[pack_id][model], ensure_ascii=False, indent=2))

summary = OUT / 'summary.json'
summary.write_text(json.dumps(results, ensure_ascii=False, indent=2))
print(summary)
