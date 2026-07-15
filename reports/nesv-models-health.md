# 🩺 nesv/ Models Health Check

> Generated: 2026-06-24 17:08–17:20 +07 (multiple passes, reconciled)
> Endpoint: `http://127.0.0.1:20131/v1/messages`

## Summary

| Status | Count |
|--------|-------|
| ✅ **ALIVE** | **8** |
| ❌ DEAD (No available accounts) | 0 |
| ⚠️ OTHER (errors) | **29** |
| **Total** | **37** |

---

### ✅ ALIVE (8 models)

| # | Model | Notes |
|---|-------|-------|
| 1 | `nesv/glm-5.2` | Responds but slow (>15s) |
| 2 | `nesv/gpt-5.5` | SSE streaming |
| 3 | `nesv/gpt-5.5-detem` | SSE streaming |
| 4 | `nesv/gpt-5.5-pro20x` | SSE streaming |
| 5 | `nesv/gpt-5.5-wibu` | OpenAI chat completion format |
| 6 | `nesv/MiniMax-M3` | SSE streaming |
| 7 | `nesv/mimo-v2.5-pro` | SSE streaming |
| 8 | `nesv/qwen3.7-max` | Responds but slow (>15s) |

---

### ⚠️ Errors (29 models, 0 dead)

#### 500 — Upstream "not implemented" (9 models)

Backend gateway rejects the Anthropic-format request with `convert_request_failed` / `new_api_error`.

| # | Model |
|---|-------|
| 1 | `nesv/claude-opus-4-6-antigravity` |
| 2 | `nesv/claude-opus-4-7` |
| 3 | `nesv/claude-opus-4-8-maybe` |
| 4 | `nesv/claude-opus-4-8` |
| 5 | `nesv/claude-opus-4.8-thinking` |
| 6 | `nesv/gemini-3.1-pro-antigravity` |
| 7 | `nesv/gemini-3.5-flash-antigravity` |
| 8 | `nesv/glm-5.2-anthropic` |
| 9 | `nesv/claude-sonnet-4-6` |

#### 502 — Upstream connect timeout (2 models)

| # | Model |
|---|-------|
| 1 | `nesv/kimi-k2.7-code` |
| 2 | `nesv/gpt-5.5-gay` |

#### 502 — Upstream server error (1 model)

| # | Model |
|---|-------|
| 1 | `nesv/claude-opus-4-6-vip` |

#### 403 — Forbidden / API key denied (8 models)

| # | Model |
|---|-------|
| 1 | `nesv/glm-5.2-gay` |
| 2 | `nesv/glm-5.2-vip` |
| 3 | `nesv/gpt-5.5-bopcmoxumxue` |
| 4 | `nesv/gpt-5.5-ultrahypermegainfinityquantumarchitectreasoningengineeringcodermasterenterpriseedition` |
| 5 | `nesv/gpt-5.5-vip` |
| 6 | `nesv/gpt-5.5-vip2` |
| 7 | `nesv/kimi-k2.7-code-gay` |
| 8 | `nesv/claude-opus-4-8` |

#### 400 — Bad request / model not available (8 models)

| # | Model |
|---|-------|
| 1 | `nesv/DeepSeek-V4-Pro` |
| 2 | `nesv/GLM-5.1` |
| 3 | `nesv/glm-5.2-sev` |
| 4 | `nesv/gpt-5.5-sev` |
| 5 | `nesv/gpt-5.5-sev1` |
| 6 | `nesv/Kimi-K2.6-ultra` |
| 7 | `nesv/Kimi-k2.6-vip` |
| 8 | `nesv/DeepSeek-V4-Flash-Sev` |

#### 401 — Unauthorized (1 model)

| # | Model |
|---|-------|
| 1 | `nesv/gpt-5.5-ultra` |

> **Note:** `gpt-5.5-xhigh` and `gemini-3.1-pro-antigravity` had truncated error messages (likely 500/502).

---

## Quick Takeaways

| Insight | Details |
|---------|---------|
| ✅ **No dead accounts** | 0 models have "No available accounts" — account health is good |
| ✅ **8 live models** | Mix of `gpt-5.5`, `glm-5.2`, `MiniMax-M3`, `mimo-v2.5-pro`, `qwen3.7-max` |
| 🔴 **10 Claude/Gemini models** | Fail with 500 "not implemented" — need OpenAI-compatible endpoint |
| 🔴 **8 models 403** | API key lacks access to these model IDs |
| 🔴 **8 models 400** | Request format mismatch — may need different endpoint or streaming config |
