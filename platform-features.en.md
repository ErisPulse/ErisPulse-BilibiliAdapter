[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# Bilibili Platform Features

BilibiliAdapter is a Bilibili DM adapter built on bilibili-api-python, supporting Cookie / QR-code dual login and event-driven DM send/receive.

---

## Document Info

- Module version: 0.3.2
- Maintainer: ErisPulse
- Last updated: 2026-12-11

## Basics

- Platform: Bilibili DM bot (no official personal Bot API; uses the Web DM interface via simulated login)
- Adapter name: BilibiliAdapter
- Multi-account: supported (one Bilibili account per entry, independent session listeners)
- Connection: event-driven session listening (bilibili-api `Session`)
- Authentication: Cookie (SESSDATA / bili_jct / buvid3 / dedeuserid) or panel QR-code login
- Chain modifiers: `.Reply()` etc. supported
- OneBot12 compatibility: standard message segments supported (text / image)

## Configuration

```toml
[BilibiliAdapter.accounts.default]
login_mode = "cookie"          # cookie=manual credentials / qrcode=panel QR scan (recommended)
sessdata = "YOUR_SESSDATA"     # required in cookie mode
bili_jct = "YOUR_BILI_JCT"     # required in cookie mode
buvid3 = "YOUR_BUVID3"         # optional, lowers risk-control probability
dedeuserid = "YOUR_UID"        # optional, the account UID
bot_id = ""                    # leave empty to fetch automatically after login
enabled = true
```

**Configuration keys (per account):**

- `login_mode`: login method. `cookie` manual credentials; `qrcode` panel QR scan (recommended). Credentials of both modes end up in the sessdata/bili_jct etc. fields
- `sessdata` / `bili_jct`: login-state Cookies (required in cookie mode; shown as passwords in the panel)
- `buvid3`: device-fingerprint Cookie (optional); carrying it significantly lowers risk-control probability
- `dedeuserid`: account UID (optional); also the default source of `bot_id`
- `bot_id`: account UID; when empty it is fetched automatically via `get_self_info` after login

**QR-code login flow**: after saving `login_mode = "qrcode"`, go to Dashboard → component config → add-account wizard → choose "QR login to Bilibili" → scan with the Bilibili app → confirm on the phone → the adapter polls the login state (scan → confirm → done); credentials are written to that account's config and take effect automatically.

> The adapter also registers `POST /bilibili/qr/start` (get QR code, returns image URL + session token) and `POST /bilibili/qr/poll` (poll login state) endpoints, so third-party frontends can integrate directly. Poll requests must carry the `poll_token` returned by start, preventing unauthorized polling.

## Standardization Alignment

This section describes the adapter's alignment with the ErisPulse standardization spec. See the SDK document "API Response Spec" (`docs/zh-CN/standards/api-response.md`) for details.

### Api.Using() account routing fix (0.3.1)

`Api` DSL methods previously did not correctly consume the account specified by `Using()`; this is now fixed: both the `_account_id` passed via explicit `Using()` and the event-chain `api_context` (the event's source account) route correctly to the corresponding account's runtime, falling back to the first account when invalid.

### Top-level message_id on message events

Message events now carry a top-level `message_id` field (taken from `msg_key`), consistent with the standard response structure and directly usable with the `Reply()` chain modifier.

### Error code normalization (0.3.1)

bilibili_api exceptions are classified by type: network exceptions (`NetworkException` etc.) return `33001`, platform interface errors return `34100` (the former 34000/10004 are no longer used); the original response is kept in `bilibili_raw`.

| retcode | Description |
|---------|------|
| 0 | Success |
| 10002 | Unsupported action/message segment |
| 10003 | Parameter/target error |
| 33001 | Network error (connection failure, timeout) |
| 34100 | Bilibili interface error (original response kept in `bilibili_raw`) |

### Meta-action standardization

- `data` of `get_self_info` / `get_user_info` contains the standard fields: `user_id` / `user_name` / `user_displayname` / `user_remark` (Bilibili has no remark concept; `user_remark` is always empty) and `avatar`
- `get_version` returns `{"impl": "ErisPulse-BilibiliAdapter", "version": "...", "onebot_version": "12"}`
- `get_supported_actions` returns the list of supported action names

### Other

- `call_api` accepts both the standard field `account_id` and the legacy field name `_account_id` (standard name takes priority); the framework ApiDSL adapts automatically
- The Converter inherits the framework `BaseConverter`; common fields (id/time/platform/self/raw) are built uniformly by the framework

## Sending Messages

All send methods return a Task; awaiting it yields the standard response (see "Return Value Format").

### Basic Sending

```python
from ErisPulse import sdk
bili = sdk.adapter.get("bilibili")

# Text DM (target is the other party's UID)
await bili.Send.To("user", "123456789").Text("Hello Bilibili!")

# Image DM (URL or local path, converted to a Bilibili DM picture)
await bili.Send.To("user", "123456789").Image("https://example.com/pic.jpg")
await bili.Send.To("user", "123456789").Image("./local.png")
```

### Chain Modifiers

```python
# Reply to a specific message (msg_key comes from the received message's message_id)
await bili.Send.To("user", "123456789").Reply("msg_key").Text("Received!")
```

### OneBot12 Standard Segment Sending

```python
message = [
    {"type": "text", "data": {"text": "First line"}},
    {"type": "image", "data": {"file": "https://example.com/img.jpg"}},
]
await bili.Send.To("user", "123456789").Raw_ob12(message)
```

### Multi-Account Sending

```python
await bili.Send.Using("account2").To("user", "123456789").Text("From the second account")
```

### Supported and Unsupported Message Segments

| Segment | Supported | Description |
|----|------|------|
| `text` | Yes | Concatenated and sent via `send_msg` (TEXT) |
| `image` | Yes | `file` is a URL / local path, sent via `send_msg` (PICTURE) |
| `reply` | Partial | Accepted by the modifier; Bilibili DMs have no quote display, used only as send context |
| `mention` / `face` / `voice` / `video` / `file` etc. | No | Returns `retcode=10002` listing the received segment types |

## Standard API Actions (Api)

```python
from ErisPulse import sdk
bili = sdk.adapter.get("bilibili")

# Self info (nickname/avatar/UID)
result = await bili.Api.get_self_info()

# Public user info (any user, nickname/avatar)
result = await bili.Api.get_user_info("123456789")

# Fetch history messages of a session (begin_seqno for paging)
result = await bili.Api.get_session_msgs("123456789", begin_seqno=0)

# Status and version
result = await bili.Api.get_status()
result = await bili.Api.get_version()

# Multi-account
result = await bili.Api.Using("account2").get_self_info()
```

### Supported Standard Actions

| Method | Description | Data source |
|------|------|---------|
| `get_self_info()` | Self info (mid/name/face) | Web API (space info) |
| `get_user_info(user_id)` | Public user info (nickname/avatar) | Web API (user info card) |
| `get_session_msgs(talker_id, begin_seqno)` | Session history messages | Web DM interface (session_msgs) |
| `get_status()` | Adapter running status | Local |
| `get_version()` | Adapter version (impl/version/onebot_version) | Local |
| `get_supported_actions()` | List of supported action names | Local |

### Unsupported Standard Actions

The following standard actions have no corresponding capability in Bilibili DMs; calls return `retcode=10002`:

- `get_friend_list` / `get_group_list` / `get_group_member_info`
- `delete_message` (in Bilibili DMs only the other party can recall their own messages)
- `set_group_name` / `leave_group` and other group-management actions

### Generic Action Entry

```python
# send_message: combined text and image segment sending (equivalent to the Send chain)
result = await bili.call_api(
    "send_message",
    account_id="default",
    target_id="123456789",
    message=[{"type": "text", "data": {"text": "hi"}}],
)
```

### Content Browsing Extension Actions (for ecosystem modules)

Content browsing extensions are provided via `Api.call()` / `call_api()` (for ecosystem modules such as `call_adapter_api`):

```python
result = await bili.Api.call("get_user_dynamics", uid="123456789")   # User dynamics (simplified entries)
result = await bili.Api.call("search_video", keyword="keyword", page=1)  # Video search
result = await bili.Api.call("get_popular")                          # Popular content
```

## Return Value Format

All send and API methods follow the ErisPulse adapter standardization return spec:

```python
{
    "status": "ok",              # ok / failed
    "retcode": 0,                # 0 success; 10002 unsupported; 10003 parameter/target error; 33001 network error; 34100 Bilibili interface error
    "data": {...},               # Response data (raw send_msg return)
    "self": {"platform": "bilibili", "user_id": "..."},
    "message_id": "123456",      # Bilibili msg_key
    "message": "",               # Error message
    "bilibili_raw": {...}        # Original response
}
```

## Event Types

Check `platform == "bilibili"` before using this platform's features.

### Event Mapping

| Bilibili DM event | Adapter event | Description |
|--------------|--------------|------|
| TEXT (text message) | message (text segment) | Regular private text |
| PICTURE (image message) | message (image segment) | content.pictures → image segment (URL) |
| WITHDRAW (recall) | Logged only | The other party recalled a message |

### Event Field Example

```python
{
  "id": "uuid",
  "time": 1793277000,
  "type": "message",
  "detail_type": "private",
  "platform": "bilibili",
  "self": {"platform": "bilibili", "user_id": "10000", "user_name": "Bot nickname", "account_id": "default"},
  "user_id": "123456789",                  # The other party's UID (sender_uid)
  "user_nickname": "Xiao Wang",            # content.sender_name (may be missing)
  "message": [{"type": "text", "data": {"text": "Hello"}}],
  "alt_message": "Hello",
  "bilibili_raw": {...},                   # Bilibili raw DM data
  "bilibili_raw_type": "text"              # text / picture
}
```

### Extension Field Notes

- All platform-specific fields are prefixed with `bilibili_` (`bilibili_raw` / `bilibili_raw_type`)
- Received images are image segments; `data.file` is a Bilibili image-host URL
- `user_nickname` comes from the message content's `sender_name`; some message types may lack it

## Notes

1. **Bilibili has no official personal Bot API**: this adapter uses the Web DM interface via simulated login — an unofficial usage; the interface may change with Bilibili updates
2. **Risk control**: high-frequency/bulk DMs easily trigger risk control (the account's DM capability gets temporarily muted). Throttle on the module side; carrying `buvid3` lowers the probability
3. **Login-state expiry**: after Cookies expire the adapter logs errors; re-scan the QR code or update the Cookies; credentials are shown as passwords in the panel
4. One-to-one only: only 1:1 DMs are supported; fan group chats are not supported yet
5. Compliance: do not use for harassment, marketing spam, or other violating purposes; follow Bilibili community rules
