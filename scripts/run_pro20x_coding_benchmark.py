#!/usr/bin/env python3
import json
import subprocess
import time
from pathlib import Path

MODEL = 'nes-opi/gpt-5.5-pro20x'
COOKIE = subprocess.check_output([
    'python3', '/root/.openclaw/workspace/scripts/_mint_cookie.py'
], text=True).strip()
OUTDIR = Path('/root/.openclaw/workspace/output/pro20x-coding-benchmark')
OUTDIR.mkdir(parents=True, exist_ok=True)

TESTS = [
    {
        'id': 'T1',
        'title': 'Python closure late binding',
        'max_tokens': 1200,
        'prompt': '''Bạn đang được benchmark coding. Trả lời bằng tiếng Việt. Format: Kết luận, Code sửa, Giải thích ngắn.

Đoạn code sau in ra gì? Vì sao? Sau đó sửa để in ra [0, 1, 2].
funcs = []
for i in range(3):
    funcs.append(lambda: i)
print([f() for f in funcs])'''
    },
    {
        'id': 'T2',
        'title': 'Mutable default argument',
        'max_tokens': 1200,
        'prompt': '''Bạn đang được benchmark coding. Trả lời bằng tiếng Việt. Format: Bug / vấn đề, Output hiện tại, Code sửa, Giải thích ngắn.

Đoạn code sau có lỗi thiết kế gì? In ra gì? Viết lại cho đúng.
def add_item(x, arr=[]):
    arr.append(x)
    return arr

print(add_item(1))
print(add_item(2))
print(add_item(3, []))
print(add_item(4))'''
    },
    {
        'id': 'T3',
        'title': 'Valid Parentheses',
        'max_tokens': 1600,
        'prompt': '''Code dưới đây cố kiểm tra ngoặc hợp lệ nhưng sai logic. Hãy chỉ ra lỗi, sửa code, phân tích độ phức tạp và test với: '()', '([{}])', '(]', '([)]', ']', '', '{[]}'.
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
 return len(stack) == 0'''
    },
    {
        'id': 'T4',
        'title': 'Longest Substring Without Repeating Characters',
        'max_tokens': 1800,
        'prompt': '''Code dưới đây cố giải Longest Substring Without Repeating Characters nhưng có lỗi. Hãy tìm lỗi, sửa thành O(n), và test với: 'abcabcbb', 'bbbbb', 'pwwkew', '', 'abba', 'dvdf', 'anviaj'.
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
 return ans'''
    },
    {
        'id': 'T5',
        'title': 'Merge Intervals',
        'max_tokens': 1600,
        'prompt': '''Code dưới đây có bug khi merge intervals. Hãy sửa và tối ưu. Test với: [[1,3],[2,6],[8,10],[15,18]], [[1,4],[4,5]], [[1,4],[2,3]], [], [[1,10],[2,6],[3,5],[11,12]].
def merge(intervals):
 intervals.sort()
 res = []
 for start, end in intervals:
  if not res or start > res[-1][1]:
   res.append([start, end])
  else:
   res[-1][1] = end
 return res'''
    },
    {
        'id': 'T6',
        'title': 'Course Schedule',
        'max_tokens': 1800,
        'prompt': '''Code dưới đây cố giải Course Schedule nhưng sai cách dùng visited. Hãy debug, sửa bằng DFS 3 màu hoặc BFS topological sort, phân tích độ phức tạp. Test với: [2, [[1,0]]], [2, [[1,0],[0,1]]], [4, [[1,0],[2,1],[3,2]]], [3, [[1,0],[1,2],[0,1]]].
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
 return True'''
    },
    {
        'id': 'T7',
        'title': 'Minimum Window Substring',
        'max_tokens': 2200,
        'prompt': '''Code dưới đây cố giải Minimum Window Substring nhưng có lỗi về điều kiện formed/required. Hãy debug, sửa thành O(n), giải thích edge cases. Test với: (ADOBECODEBANC, ABC), (a,a), (a,aa), ('',a), (aa,aa), (ab,b).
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
 return ans'''
    },
    {
        'id': 'T8',
        'title': 'Binary Search bug + invariant',
        'max_tokens': 1600,
        'prompt': '''Code binary search dưới đây có thể bị vòng lặp vô hạn hoặc sai index. Hãy tìm lỗi, sửa, và chứng minh đúng bằng invariant ngắn gọn. Test với: [-1,0,3,5,9,12],9 ; [-1,0,3,5,9,12],2 ; [1],1 ; [1,3],3 ; [1,3],2.
def search(nums, target):
 l, r = 0, len(nums) - 1
 while l < r:
  mid = (l + r) // 2
  if nums[mid] == target:
   return mid
  elif nums[mid] < target:
   l = mid
  else:
   r = mid - 1
 return -1'''
    },
    {
        'id': 'T9',
        'title': 'Median of Two Sorted Arrays',
        'max_tokens': 2200,
        'prompt': '''Giải Median of Two Sorted Arrays với độ phức tạp O(log(min(m,n))). Không được dùng merge O(m+n) làm lời giải chính. Phải giải thích invariant của binary partition, xử lý mảng rỗng và độ dài chẵn/lẻ. Test với: [1,3],[2] ; [1,2],[3,4] ; [],[1] ; [0,0],[0,0] ; [100],[1,2,3,4,5].'''
    },
    {
        'id': 'T10',
        'title': 'Production-style reasoning bug',
        'max_tokens': 1800,
        'prompt': '''Đây là một bug thực chiến. Hãy chỉ ra bug, sửa code, nêu vì sao bug nguy hiểm, và viết test edge cases.

Bài toán: cache kết quả theo user_id trong 60 giây.

import time
cache = {}

def get_profile(user_id, fetch_fn):
    now = time.time()
    if user_id in cache:
        data, ts = cache[user_id]
        if now - ts < 60:
            return data
    data = fetch_fn(user_id)
    cache = {user_id: (data, now)}
    return data

Yêu cầu: phân tích bug/state bug, sửa đúng, và nói thêm nếu có rủi ro concurrency hoặc memory growth thì xử lý thế nào ở mức ngắn gọn.'''
    },
]


def call_model(prompt, max_tokens):
    p = subprocess.run([
        'python3', '/root/.openclaw/workspace/scripts/_probe_model.py',
        COOKIE, MODEL, prompt, str(max_tokens)
    ], text=True, capture_output=True)
    return (p.stdout or '') + (p.stderr or '')

results = []
for t in TESTS:
    attempts = []
    ok = False
    for attempt in range(1, 6):
        raw = call_model(t['prompt'], t['max_tokens'])
        attempts.append({'attempt': attempt, 'raw': raw})
        if 'TEXT:' in raw and 'ERR:' not in raw and 'HTTP ' not in raw:
            ok = True
            break
        time.sleep(8)
    rec = {'id': t['id'], 'title': t['title'], 'ok': ok, 'attempts': attempts}
    results.append(rec)
    (OUTDIR / f"{t['id']}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2))

summary = {'model': MODEL, 'tests': results}
(OUTDIR / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2))
print(OUTDIR / 'summary.json')
