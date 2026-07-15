#!/usr/bin/env python3
import json, subprocess, time
from pathlib import Path

COOKIE = subprocess.check_output(['python3','/root/.openclaw/workspace/scripts/_mint_cookie.py'], text=True).strip()
MODELS = [
    'nes-opi/gpt-5.5-vip',
    'nes-opi/gpt-5.5-pro20x',
    'cx/gpt-5.5',
    'kr/claude-opus-4.8',
]
OUT = Path('/root/.openclaw/workspace/output/benchmark_runs')
OUT.mkdir(parents=True, exist_ok=True)

P3A = '''Bạn đang được benchmark code/debug. Trả lời bằng tiếng Việt. Với mỗi câu code, trình bày theo format: Bug / vấn đề, Code sửa, Độ phức tạp, Edge cases / test. Không tiết lộ chain-of-thought nội bộ.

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
'''

P3B = '''Bạn đang được benchmark code/debug. Trả lời bằng tiếng Việt. Với mỗi câu code, trình bày theo format: Bug / vấn đề, Code sửa, Độ phức tạp, Edge cases / test. Không tiết lộ chain-of-thought nội bộ.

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

def call(model, prompt, max_tokens=2400):
    p = subprocess.run(['python3','/root/.openclaw/workspace/scripts/_probe_model.py',COOKIE,model,prompt,str(max_tokens)], text=True, capture_output=True)
    return (p.stdout or '') + (p.stderr or '')

for part_id, prompt in [('P3A', P3A), ('P3B', P3B)]:
    for model in MODELS:
        attempts=[]
        ok=False
        for attempt in range(1,6):
            raw=call(model,prompt)
            attempts.append({'attempt':attempt,'raw':raw})
            if 'TEXT:' in raw and 'ERR:' not in raw and 'HTTP ' not in raw:
                ok=True
                break
            time.sleep(8)
        path=OUT / f'{part_id}__{model.replace("/","__")}.json'
        path.write_text(json.dumps({'ok':ok,'attempts':attempts}, ensure_ascii=False, indent=2))
print('done')
