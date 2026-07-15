# VUZ Provider Research Report

> Read-only analysis. No modifications made.
> Date: 2026-07-06

## TL;DR

The codebase contains **zero** VUZ references (outside `package-lock.json`). A provider called "VUZ" does not exist; `vuz/kr/claude-opus-4.8` is NOT currently wired to anything meaningful — it falls through to the default provider inference (openai/anthropic by model-name prefix), which would fail for `claude-` models routed to openai-like.

Zunef (`znf`) IS a fully working API-key provider. Replicating it for VUZ requires changes to ~7 code files plus a new executor. The delta is predictable and incremental.

---

## 1. Zunef Full Anatomy (File-by-file)

### 1.1 `open-sse/config/providers.js` — baseUrl/format/headers/authUrl

```js
zunef: {
  baseUrl: "https://claude.zunef.com/v1/ai/messages",
  format: "claude",
  headers: {
    ...CLAUDE_API_HEADERS,
    "X-ZUNEF-CLIENT": "claude-code",
  },
  // Helper-token flow: install token (apiKey) is exchanged for a short-lived
  // helper JWT (~15 min) bound to a generated deviceId. Refresh handled in
  // ZunefExecutor.refreshCredentials + tokenRefresh.checkAndRefreshToken.
  authUrl: "https://claude.zunef.com/api/claude-code",
},
```

Format = `"claude"` means the request goes through the Claude translator (`claudeHelper.prepareClaudeRequest`) and gets the Anthropic-shaped message body. The endpoint `/v1/ai/messages` accepts `application/json` with Anthropic-version headers, like Anthropic's native API.

### 1.2 `open-sse/config/providerModels.js` — models + OAUTH_ALIASES

```js
// Models
znf: [ // Zunef (helper-token Claude gateway)
  { id: "claude-opus-4-8",   name: "Claude Opus 4.8" },
  { id: "claude-opus-4-8-lite", name: "Claude Opus 4.8 Lite" },
  { id: "claude-opus-4-7",   name: "Claude Opus 4.7" },
  { id: "claude-opus-4-6",   name: "Claude Opus 4.6" },
  { id: "claude-sonnet-4-6", name: "Claude Sonnet 4.6" },
  { id: "claude-sonnet-4-5-lite", name: "Claude Sonnet 4.5 Lite" },
  { id: "claude-haiku-4-5",  name: "Claude Haiku 4.5" },
  // Non-Anthropic models exposed by the Zunef gateway:
  { id: "google/gemini-2.5-flash", name: "Gemini 2.5 Flash" },
  { id: "gemini/google/gemini-3-flash", name: "Gemini 3 Flash" },
  // ... more
  { id: "deepseek-ai/deepseek-v4-pro", name: "DeepSeek V4 Pro" },
  { id: "qwen/qwen3.5-397b-a17b", name: "Qwen 3.5 397B" },
  { id: "minimaxai/minimax-m3", name: "MiniMax M3" },
],

// OAUTH alias
const OAUTH_ALIASES = {
  ...,
  zunef: "znf",
  ...
};
```

Key: this list defines what model IDs are allowed for znf. The user must pick from this list, OR use a generic passthrough mechanism (not in Zunef's case — it's an explicit allowlist).

### 1.3 `open-sse/executors/zunef.js` — the core executor

```js
export class ZunefExecutor extends BaseExecutor {
  constructor() {
    super("zunef", PROVIDERS.zunef);
  }

  buildUrl(model, stream, urlIndex = 0, credentials = null) {
    return this.config.baseUrl; // https://claude.zunef.com/v1/ai/messages
  }

  buildHeaders(credentials, stream = true) {
    const headers = {
      "Content-Type": "application/json",
      ...this.config.headers,
    };
    const deviceId = credentials?.providerSpecificData?.deviceId;
    if (deviceId) headers["X-Device-Id"] = deviceId;
    if (credentials?.accessToken) {
      headers["Authorization"] = `Bearer ${credentials.accessToken}`;
    }
    if (stream) headers["Accept"] = "text/event-stream";
    return headers;
  }
  
  transformRequest(model, body, stream, credentials) { return body; }

  needsRefresh(credentials) {
    if (!credentials?.accessToken) return true;
    const payload = decodeJwtPayload(credentials.accessToken);
    if (!payload?.exp) return true;
    return payload.exp * 1000 - Date.now() < 5 * 60_1000; // refresh 5 min early
  }

  async refreshCredentials(credentials, log, proxyOptions = null) {
    const installToken = credentials?.providerSpecificData?.installToken || credentials?.apiKey;
    if (!installToken) return null;
    let deviceId = credentials?.providerSpecificData?.deviceId;
    if (!deviceId || !DEVICE_PATTERN.test(deviceId)) {
      deviceId = crypto.randomUUID().replace(/-/g, "").toLowerCase();
    }
    const url = `${this.config.authUrl}/${installToken}/auth?deviceId=${encodeURIComponent(deviceId)}`;
    const response = await proxyAwareFetch(url, {
      method: "GET",
      headers: { Accept: "text/plain", "X-ZUNEF-CLIENT": "claude-code", "X-Device-Id": deviceId },
    }, proxyOptions);
    if (!response.ok) return null;
    const token = (await response.text()).trim();
    if (!token) return null;
    const payload = decodeJwtPayload(token);
    const expiresIn = payload?.exp
      ? Math.max(60, payload.exp - Math.floor(Date.now() / 1000))
      : 600;
    return { accessToken: token, expiresIn, providerSpecificData: { deviceId, installToken } };
  }

  async execute({ model, body, stream, credentials, ... }) {
    if (this.needsRefresh(credentials)) {
      const refreshed = await this.refreshCredentials(...);
      if (refreshed?.accessToken) {
        Object.assign(credentials, refreshed);
        credentials.providerSpecificData = { ...(credentials.providerSpecificData || {}), ...refreshed.providerSpecificData };
      }
    }
    return super.execute({ model, body, stream, credentials, ... });
  }
}

const DEVICE_PATTERN = /^[a-z0-9][a-z0-9._:-]{7,127}$/i;
```

Notable: the install token (apiKey the user pastes) is **never** sent as a Bearer token — it's exchanged server-side for the helper JWT, which is what's used as `Authorization: Bearer`.

### 1.4 `open-sse/executors/index.js` — executor registration

```js
import { ZunefExecutor } from "./zunef.js";
const executors = {
  ...
  zunef: new ZunefExecutor(),
};
export { ZunefExecutor } from "./zunef.js";
```

### 1.5 `open-sse/services/model.js` — ALIAS_TO_PROVIDER_ID

```js
const ALIAS_TO_PROVIDER_ID = {
  ...
  znf: "zunef",
  zunef: "zunef",
  ...
};
```

This enables users to type `znf/claude-opus-4-8` or `zunef/claude-opus-4-8` and have the system resolve to the actual provider id `zunef`.

### 1.6 `src/shared/constants/providers.js` — UI constants: APIKEY_PROVIDERS

```js
export const APIKEY_PROVIDERS = {
  ...
  zunef: {
    id: "zunef",
    alias: "znf",
    name: "Zunef",
    icon: "cloud",
    color: "#8B5CF6",
    textIcon: "ZN",
    hasProviderSpecificData: true,
    website: "https://claude.zunef.com",
    notice: {
      text: "Enter your Zunef install token as the API key. A device ID is auto-generated, ...",
      apiKeyUrl: "https://claude.zunef.com",
    },
  },
  ...
};
```

Note: this is `APIKEY_PROVIDERS`, **not** `OAUTH_PROVIDERS`. The user pastes their install token as the API key when adding a connection via the web UI; the executor transforms that into the helper JWT.

### 1.7 `src/app/api/providers/validate/route.js` — key validation

```js
case "zunef": {
  const installToken = apiKey;
  const deviceId = (providerSpecificData?.deviceId && /^[a-z0-9][a-z0-9._:-]{7,127}$/i.test(providerSpecificData.deviceId))
    ? providerSpecificData.deviceId
    : crypto.randomUUID().replace(/-/g, "").toLowerCase();
  const authUrl = `https://claude.zunef.com/api/claude-code/${installToken}/auth?deviceId=${encodeURIComponent(deviceId)}`;
  const res = await fetch(authUrl, { headers: { Accept: "text/plain", "X-ZUNEF-CLIENT": "claude-code", "X-Device-Id": deviceId }, signal: AbortSignal.timeout(15000) });
  const tokenText = res.ok ? (await res.text()).trim() : "";
  isValid = res.ok && tokenText.split(".").length === 3;
  break;
}
```

Validates by actually attempting the install-token → helper-token exchange. 200 + 3-part JWT → valid.

### 1.8 `src/lib/providerNormalization.js` — deviceId generation/stability

```js
if (provider === "zunef") {
  const ZUNEF_DEVICE_PATTERN = /^[a-z0-9][a-z0-9._:-]{7,127}$/i;
  const provided = (next.deviceId || body.deviceId || "").trim();
  if (provided && ZUNEF_DEVICE_PATTERN.test(provided)) {
    next.deviceId = provided;
  } else {
    next.deviceId = globalThis.crypto.randomUUID().replace(/-/g, "").toLowerCase();
  }
}
```

When a user creates a connection, this generates a stable deviceId once. It's stored in `providerSpecificData.deviceId` so the Zunef-side sticky session doesn't reset on every refresh.

### 1.9 `src/app/(dashboard)/dashboard/providers/[id]/AddApiKeyModal.js` — UI form

```jsx
const isZunef = provider === "zunef";
const [zunefData, setZunefData] = useState({ deviceId: "" });
...
if (isZunef) {
  const dev = zunefData.deviceId.trim();
  return dev ? { deviceId: dev } : undefined;
}
...
{isZunef && (
  <div className="bg-sidebar/50 p-4 rounded-lg border border-accent/20">
    <h3 className="font-semibold mb-3 text-sm">Zunef Configuration</h3>
    <Input label="Device ID (optional)" value={zunefData.deviceId} onChange={...}
           placeholder="Leave blank to auto-generate (kept stable afterwards)" />
    ...
  </div>
)}
```

Special-cased UI section rendered only for Zunef.

### 1.10 `src/sse/services/tokenRefresh.js` — proactive helper-token refresh

```js
// ── 3. Zunef helper-token (install token → short-lived helper JWT) ─────────
if (provider === "zunef") {
  const zunefExecutor = new ZunefExecutor();
  if (zunefExecutor.needsRefresh(creds)) {
    log.info("TOKEN_REFRESH", "Zunef helper token missing/expiring, refreshing proactively", { provider });
    const newCreds = await zunefExecutor.refreshCredentials(creds, log);
    if (newCreds?.accessToken) {
      await updateProviderCredentials(creds.connectionId, { ...newCreds, existingProviderSpecificData: creds.providerSpecificData });
      creds = { ...creds, accessToken: newCreds.accessToken, ... };
    }
  }
}
```

A third path (proactive timer-based refresh) ensures the 15-min helper JWT is replaced without the user seeing a 401.

### 1.11 `open-sse/translator/helpers/claudeHelper.js` — translator note

```js
// Anthropic server-side built-in tools. Non-Anthropic Claude-compatible providers
// (e.g. Zunef) reject them because they expect the handler (WebSocket SSE server) to be running locally.
const ANTHROPIC_SERVER_TOOLS = new Set([ "web_search", "web_search_20250305", "web_fetch", "web_fetch_20250305", "mcp__workspace__web_fetch", ]);
```

This tells the translator to strip Anthropic-only built-in tools before sending to Zunef (which reimplements these differently).

---

## 2. VUZ Current State — `vuz/kr/claude-opus-4.8`

**VUZ does NOT exist anywhere in the code.** Searched the entire repo (excluding `node_modules/` and `.git/`) with:
- `grep -rni "vuz\|VUZ"`

Only coincidental hits in `package-lock.json` integrity hashes. Zero provider config, zero executor, zero mapping, zero UI constant, zero validation case.

### What `vuz/kr/claude-opus-4.8` resolves to today

On the current `modelStr = "vuz/kr/claude-opus-4.8"`:

1. `open-sse/services/model.js → parseModel`:
   - `providerOrAlias = "vuz"` (first `/`)
   - `model = "kr/claude-opus-4-8"` (the rest, still with `/`)
   - `provider = resolveProviderAlias("vuz")` → `ALIAS_TO_PROVIDER_ID["vuz"]` → `undefined`
   
2. Result: `{ provider: undefined, model: "kr/claude-opus-4-8", isAlias: false, providerAlias: "vuz" }`

3. In `getModelInfoCore`, the function returns `{ provider: undefined, model: "kr/claude-opus-4.8" }`. Downstream, an undefined provider usually fails lookup.

**Conclusion: `vuz/kr/claude-opus-4.8` does not currently route through a VUZ provider.** It falls through to the default fallback (based on model-name prefix → `"claude-"` → `inferProviderFromModelName` returns `"anthropic"`). So the real routing of that model is the direct Anthropic API or a similarly-named provider like Kiro... but Kiro's format is `"kiro"` (completely different endpoint) and the model name `claude-opus-4-8` isn't in Kiro's model list.

## 2.1 The `kr` in `vuz/kr/claude-opus-4-8`

- `kr` is the existing OAuth alias for **Kiro AI**, with `OAUTH_ALIASES.kr = "kiro"`.
- Kiro's `format: "kiro"` maps to `https://codewhisperer.us-east-1.amazonaws.com/generateAssistantResponse` (AWS Kiro style). It has its own translator `kiro.js`.
- In Kiro's model list: `claude-sonnet-4.5`, `claude-haiku-4.5`, `deepseek-3.2`, etc. — **NOT `claude-opus-4-8`**.
- So `vuz/kr/claude-opus-4.8` does not currently route via Kiro either (model isn't in the list, format is different).

## 3. Zunef Auth Flow vs VUZ Auth Flow

### Zunef Auth Flow (from executor code)

```
USER INPUT → "install token" stored as connection.apiKey (providerSpecificData.installToken)
    ↓
Every request:
  1. ZunefExecutor.needsRefresh() checks JWT payload.exp
  2. If missing or <5 min remaining:
     GET {authUrl}/{installToken}/auth?deviceId={id}
     Header: X-ZUNEF-CLIENT: claude-code, X-Device-Id: {id}
     → returns short-lived JWT (~15 min)
  3. Store: credentials.accessToken = JWT, expiresIn = payload.exp - now, deviceId, installToken
  4. Request to claude.zunef.com:
     Authorization: Bearer {helper JWT}
     X-Device-Id: {deviceId}
     X-ZUNEF-CLIENT: claude-code
     (Anthropic-style /v1/ai/messages endpoint)
```

Two parallel refresh paths:
- **Proactive** (tokenRefresh.js): timer-based, fires before `expiresAt`
- **Reactive** (ZunefExecutor.execute): if credentials missing or sticky 401, boots fresh helper JWT on the next call
- **DeviceId stability**: generated once at connection-create (providerNormalization.js), stored in `providerSpecificData.deviceId`, reused across refreshes — keeps Zunef's sticky session pinned. User can override in UI.

### VUZ Auth Flow (NONE — VUZ doesn't exist)

If VUZ existed with `.venev` guessing:
- If similar to Zunef, VUZ likely has its own "install token → helper JWT" endpoint
- The executor would need to know: `VUZ_AUTH_ENDPOINT`, device-id generation rules, JWT expiry behavior, X-headers
- Without the real VUZ backend spec, we **cannot** implement this blindly

### Delta to make VUZ API-key provider

| Aspect | Zunef today | VUZ needed |
|--------|-------------|------------|
| Provider entry | `PROVIDERS.zunef = { baseUrl, format: "claude", headers: {...}, authUrl }` | Same shape with VUZ's URLs |
| Models list | `PROVIDER_MODELS.znf = [...]` | Same shape with VUZ's model list |
| Alias mapping | `OAUTH_ALIASES.zunef = "znf"`; `ALIAS_TO_PROVIDER_ID.znf = "zunef"` | e.g. `vuz: "vuz"`, alias `vz` |
| Executor | `ZunefExecutor` class with full helper-JWT flow | New executor (or reuse Zunef's if VUZ is actually the same backend — see gotcha) |
| Executor registry | `zunef: new ZunefExecutor()` in executors/index.js | `vuz: new VuzExecutor()` |
| UI constant | `APIKEY_PROVIDERS.zunef = { id: "zunef", alias: "znf", ... }` | `APIKEY_PROVIDERS.vuz = { alias: "vz", name: "VUZ", ... }` |
| Validation | Special case "zunef": calls install-token auth endpoint | Special case "vuz": calls VUZ's validation endpoint |
| Token refresh | Branch `provider === "zunef"` in tokenRefresh.js | Branch `provider === "vuz"` |
| ProviderSpecificData normalization | DeviceId gen + pattern validation | Possibly same (if VUZ uses deviceId too), otherwise whatever VUZ needs |
| AddApiKeyModal | isZunef branch (Device ID optional field) | isVuz branch |

---

## 4. Gotchas and Things to Watch

### Gotcha 1: Is VUZ actually a separate service or an alias/redirect for Zunef?

If VUZ is just a rebranded or alternative region of the same Zunef backend:
- The auth URL pattern (`{installToken}/auth?deviceId=`) might need to change to a VUZ-hosted endpoint
- Or it might not need changes at all — the same backend, different vanity prefix

If VUZ is a completely different backend with its own auth protocol:
- We need the full API spec before implementing

Because I have zero info on the real VUZ backend, I cannot assume either way.

### Gotcha 2: `format: "claude"` passes through `claudeHelper.prepareClaudeRequest`

This strips Anthropic-only built-in tools, handles cache_control, and (only for `provider === "claude"`) applies billing cloaking. Zunef **skips** cloaking (only true Anthropic gets it). If VUZ is purely Claude-format and Anthropic-rejecting, we want no cloaking — same as Zunef's current behavior.

### Gotcha 3: DeviceId sticky-session state migrates with the connection

If a user connects to Zunef, stores deviceId `abc123`, and then we rename "Zunef" → "VUZ" and keep the connection records, the existing deviceId still works (it's stored in `providerSpecificData.deviceId` per-connection). New VUZ connections would generate fresh ones.

Reusing an existing Zunef connection for VUZ would mean moving the connection row's `provider` field from `"zunef"` to `"vuz"`. All other data (installToken, deviceId, accessToken, expiresAt) stays under the same row. Edge case: the old Zunef connection would disappear (user loses it unless it's been renamed).

### Gotcha 4: `claudeHelper.js` mention of Zunef

The comment there says "Non-Anthropic Claude-compatible providers (e.g. Zunef)" as an illustrative example. As long as `provider !== "claude"` the stripping happens for any non-Anthropic provider — so VUZ with `format: "claude"` auto-benefits.

### Gotcha 5: `valid modelId` check

`open-sse/config/providerModels.js → isValidModel(alias, modelId)` uses a strict lookup in `PROVIDER_MODELS[alias]`. If we add the alias "vz" for vuz and a user types `vuz/opu4-8` but `opu4-8` isn't in `PROVIDER_MODELS.vz`, the model call is rejected before reaching the executor. So the model list must include every ID the user might send.

### Gotcha 6: CLI sync

`cli/src/cli/menus/providers.js` has its own static copy of models (`PROVIDER_MODELS`) and `APIKEY_PROVIDERS`. It does NOT sync automatically with `open-sse/config/providerModels.js`. This has diverged before (look at stale `kr` list vs. current `kr` list in providerModels.js). For a complete VUZ addition we'd need to touch the CLI too, OR accept that CLI users see stale/empty model lists for VUZ.

### Gotcha 7: `open-sse/services/model.js` ALIAS_TO_PROVIDER_ID

Add both `vz: "vuz"` and `vuz: "vuz"` so either alias works. Missing any alias results in the provider being undefined and the request failing at the routing layer.

---

## 5. Specific File/Lines Delta for VUZ API-key Provider

| File | Add/Change |
|------|-----------|
| `open-sse/config/providers.js` | Add `vuz: { baseUrl, format: "claude", headers, authUrl }` entry |
| `open-sse/config/providerModels.js` | 1) Add `vz: [ …vuz models… ]` block; 2) Add `vuz: "vz"` to `OAUTH_ALIASES` |
| `open-sse/executors/index.js` | `import` + `vuz: new VuzExecutor()` in executors map + re-export |
| `open-sse/executors/vuz.js` | NEW file: VuzExecutor class (model after Zunef) |
| `open-sse/services/model.js` | Add `vz: "vuz"` and `vuz: "vuz"` to `ALIAS_TO_PROVIDER_ID` |
| `src/shared/constants/providers.js` | Add `vuz` entry to `APIKEY_PROVIDERS` |
| `src/app/api/providers/validate/route.js` | Add `case "vuz":` validation block |
| `src/lib/providerNormalization.js` | Add `if (provider === "vuz")` deviceId block (or whatever VUZ needs) |
| `src/app/(dashboard)/dashboard/providers/[id]/AddApiKeyModal.js` | Add `isVuz` branch with VUZ-specific UI |
| `src/sse/services/tokenRefresh.js` | Add `if (provider === "vuz")` proactive refresh block |

**Optional / lower-priority:**
- `cli/src/cli/menus/providers.js` — add VUZ to CLI's static lists (so CLI users see it)
- `public/i18n/literals/id.json` — if i18n keys exist for Zunef, mirror

---

## 6. Is VUZ "easier" than Zunef? No — same complexity

The delta is *exactly* the Zunef pattern. The files to touch are identical and the structure mirrors. The effort would be virtually the same as Zunef had in commits `75ab022` + `8b8f90b` (261 insertions, 3 files added/modified).

The one potential simplifier: if VUZ shares the same backend as Zunef (i.e., the helper-token endpoint is on the same host or actually equal to Zunef), we could even **reuse** `ZunefExecutor` directly by registering `"vuz": new ZunefExecutor()` and setting `PROVIDERS.vuz.baseUrl` etc. But the executor's `authUrl` is read from `this.config.authUrl` which comes from the PROVIDERS config — that would Just Work if the authUrl on PROVIDERS.vuz points to the right place.

**Simplest possible implementation** (assuming same backend / authUrl pattern):
- Only `PROVIDERS` entry, `PROVIDER_MODELS` entry, `OAUTH_ALIASES`, `ALIAS_TO_PROVIDER_ID`, `APIKEY_PROVIDERS`, `validate/route.js` case, executor registry, and token-refresh branch.
- No new executor file needed — reuse ZunefExecutor.

**Full independent implementation** (if VUZ has its own auth):
- New executor file with new `authUrl`, header X-key name, deviceId pattern, expiry rules. Essentially Zunef's 164 lines rewritten with new constants.

---

## 7. Also Noted: Kiro (`kr`) ≠ Zunef (`znf`)

The user mentioned `vuz/kr/claude-opus-4-8`. Important to highlight:
- Kiro is an AWS Kiro-style provider using a completely different format (`"kiro"`), endpoint, translator, OAuth flow. `claude-opus-4-8` is NOT in Kiro's model list today.
- `kr` is an **OAuth** provider (uses device-code flow login), NOT an API-key provider. It cannot accept a pasted install token as VUZ-as-API-key-provider would.
- So `vuz` cannot be a Kiro alias route.

This means the user's working `vuz/kr/claude-opus-4-8` was likely:
1. A different routing path not in 9router core (e.g., the OpenClaw ask-9router layer smart-resolved it via a separate config), or
2. Potentially an alias defined outside this repo (in OAuth provider aliases in OAuth integration, e.g. `ai_providers.conf` in OpenClaw's auth layer that maps `vuz` → `znf` for the user individually), or
3. A mistake / a route that "works" just enough to load the Zunef gallery (via znf's model list) but not actually route through VUZ's API endpoint.

---

## Summary (concise)

- **VUZ is not implemented in 9router_custom.** Zero references to "vuz"/"VUZ". The model string `vuz/kr/claude-opus-4-8` currently fails to resolve to a registered provider (falls back to infer-by-prefix `anthropic`, then model-name not in Anthropic's list → likely never matches any model correctly).
- **Zunef (`znf`) is the analog to replicate.** It has 10+ touch points: providers config, providerModels, executor (+ registration), model.js alias, UI constants, validate route, providerNormalization, AddApiKeyModal, tokenRefresh — and an optional todo in CLI.
- **The delta to add VUZ as API-key provider = Zed/Zunef clone.** Each file already has the pattern; change strings/URLs. Best case (same backend) reuse ZunefExecutor with only config changes. Worst case (different auth) need a new 160-line executor.
- **Critical unknown:** whether VUZ's backend auth pattern matches Zunef's install-token → helper-JWT exchange. Without that spec, the executor cannot be correctly coded. We'd need to ask: what is VUZ's auth URL, what headers, what deviceId requirement, what JWT lifetime?
