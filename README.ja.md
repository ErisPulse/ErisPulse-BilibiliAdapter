[English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-TW.md) | [日本語](README.ja.md) | [Русский](README.ru.md)

> [!WARNING]
> **免責事項と利用制限**
>
> - 本プロジェクトは個人の学習・技術研究のみを目的としています。**bilibili 公式とは一切関係なく**、認可・支援・承認も得ていません。
> - Bilibili は公式 Bot API を提供しておらず、本プロジェクトは Web プロトコルでの模擬ログインによって実装されています。この用法はプラットフォームの利用規約に違反し、**アカウントはレート制限・ミュート・BAN などのリスクを負います**。結果はすべて利用者が負担します。
> - マーケティング、広告、一斉送信、スパム、一括スクレイピング、嫌がらせ、その他の商業的濫用への使用は**固く禁じます**。類似プロジェクトの利用者が濫用行為によりプラットフォームから責任追及され、法的責任を負った先例があります。必ず戒めとしてください。
> - 本プロジェクトの使用は、上記の条項および [LICENSE](LICENSE) の追加利用制限を読み、理解し、同意したものとみなされます。開発者は本プロジェクトの使用によって生じたいかなる直接・間接の損失にも責任を負いません。

<div align="center">

<img src="https://raw.githubusercontent.com/ErisPulse/ErisPulse/main/.github/assets/ErisPulseLogo.png" width="180" alt="ErisPulse-BilibiliAdapter" />

# ErisPulse-BilibiliAdapter

**ErisPulse Bilibili DM アダプタ — QR ログイン / Cookie 認証情報 / DM 送受信**

<p>
  <a href="https://github.com/ErisPulse/ErisPulse-BilibiliAdapter/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"></a>
  <img src="https://raw.githubusercontent.com/ErisPulse/.github/main/assets/badges/adapter.svg" alt="ErisPulse">
</p>

</div>

---

## 概要

BilibiliAdapter は [bilibili-api-python](https://github.com/Passkou/bilibili-api) ベースの Bilibili DM アダプタで、DM の送受信を提供します。

- DM 受信：テキスト / 画像メッセージをポーリングで受信（既定 45 秒 ± 10 秒ジッター、設定可能）、標準 OneBot12 イベントへ変換
- 画像送受信：受信は image セグメント（URL）；送信は URL / ローカルパス対応
- マルチアカウント：`accounts` の各エントリが一つの Bilibili アカウント、独立したセッション監視
- 安全な QR：QR セッショントークンで未認可ポーリングを防止；認証情報はパネルでパスワード表示

## インストール

```bash
epsdk install BilibiliAdapter
```

または：

```bash
pip install ErisPulse-BilibiliAdapter
```

## 設定

**方法 1：QR スキャンログイン（推奨）**

```toml
[BilibiliAdapter.accounts.default]
login_mode = "qrcode"
bot_id = ""                    # auto-detect
enabled = true
```

> 保存後、**Dashboard → コンポーネント設定 → Bilibili → アカウント追加ウィザード**で「QR スキャンで Bilibili にログイン」を選択し、Bilibili APP でスキャンして確認すると、認証情報が自動的に設定へ書き込まれます。

**方法 2：Cookie 認証情報**

```toml
[BilibiliAdapter.accounts.default]
login_mode = "cookie"
sessdata = "YOUR_SESSDATA"     # required
bili_jct = "YOUR_BILI_JCT"     # required
buvid3 = "YOUR_BUVID3"         # optional
dedeuserid = "YOUR_UID"        # optional
bot_id = ""                    # auto-detect
enabled = true
```

> Cookie の取得：ブラウザで Bilibili にログイン → F12 開発者ツール → Application → Cookies → 該当フィールドをコピー。

**グローバル設定（`[BilibiliAdapter]`）：**
- `poll_interval`：DM ポーリング間隔（秒）、既定 45；各ラウンドに ±10 秒のランダムジッターを付与してリスク対策の特徴を低減、下限 5

**設定項目（アカウントごと）：**
- `login_mode`：ログイン方式。`cookie`（手動入力）または `qrcode`（パネルスキャン、推奨）
- `sessdata` / `bili_jct`：ログイン Cookie（cookie モードでは必須、パスワード表示）
- `buvid3`：デバイス指紋 Cookie（任意、リスク対策の確率を低減）
- `dedeuserid`：アカウント UID（任意、bot_id の既定ソース）
- `bot_id`：アカウント UID（空欄でログイン後に自動取得）

## 送信例

```python
from ErisPulse import sdk
bili = sdk.adapter.get("bilibili")

# テキスト DM 送信（target は相手の UID）
await bili.Send.To("user", "123456789").Text("Hello Bilibili!")

# 画像送信（URL またはローカルパス）
await bili.Send.To("user", "123456789").Image("https://example.com/pic.jpg")

# 返信（チェーン修飾）
await bili.Send.To("user", "123456789").Reply("msg_key").Text("受信！")

# マルチアカウント
await bili.Send.Using("account2").To("user", "123456789").Text("2 つ目のアカウントから")

# OneBot12 標準セグメント
message = [
    {"type": "text", "data": {"text": "一行目"}},
    {"type": "image", "data": {"file": "https://example.com/img.jpg"}},
]
await bili.Send.To("user", "123456789").Raw_ob12(message)
```

## 標準 Api アクション

```python
# 自身の情報
result = await bili.Api.get_self_info()           # {user_id, user_name, avatar}

# ユーザー公開情報（ニックネーム/アバター）
result = await bili.Api.get_user_info("123456789")

# 指定セッションの履歴取得
result = await bili.Api.get_session_msgs("123456789", begin_seqno=0)

# 状態とバージョン
result = await bili.Api.get_status()
result = await bili.Api.get_version()

# マルチアカウント
result = await bili.Api.Using("account2").get_self_info()
```

## イベント監視例

### Event モジュール使用（推奨）

```python
@sdk.adapter.on_message()
async def on_message(event):
    if event["platform"] == "bilibili":
        sender = event["user_id"]             # 相手の UID
        text = event["alt_message"]           # 平文
        await event.reply("受信！")           # 簡易返信
```

### プラットフォーム生イベント

```python
@sdk.adapter.on("message")
async def handle_message(event):
    if event["platform"] == "bilibili":
        raw = event["bilibili_raw"]           # 生の DM ペイロード
        print(f"DM from: {raw.get('sender_uid')}")
```

## イベントマッピング

| Bilibili DM イベント | アダプタイベント |
|----------------------|------------------|
| TEXT（テキスト） | message（text セグメント） |
| PICTURE（画像） | message（image セグメント） |
| WITHDRAW（取り消し） | ログ記録のみ |

## 注意事項：
1. **Bilibili に公式の個人 Bot API はありません** — Web DM インターフェースを模擬ログインで利用する非公式方式です
2. **送信頻度を制御してください**：高頻度/一括 DM はリスク制御を誘発しやすい（アカウントの DM 機能が一時的に停止）；モジュール側でスロットリングを推奨
3. 嫌がらせや一括マーケティングへの使用は禁止；Bilibili コミュニティルールを遵守
4. Cookie はアカウントのログイン状態そのものです。取り扱いに注意；パネルではパスワード表示
5. DM は 1 対 1 のみ対応；ファングループチャットは未対応
6. 受信画像は image セグメント（URL）；送信画像は URL / ローカルパス対応
7. ログイン状態の失効（Cookie 期限切れ）時はエラーログを記録——再スキャンまたは Cookie 更新が必要

---

### 参考リンク
- [ErisPulse メインリポジトリ](https://github.com/ErisPulse/ErisPulse/)
- [bilibili-api-python](https://github.com/Passkou/bilibili-api)
- [bilibili-API-collect](https://github.com/SocialSisterYi/bilibili-API-collect)
- [モジュール開発ガイド](https://www.erisdev.com/#docs/developer-guide/README.md)
