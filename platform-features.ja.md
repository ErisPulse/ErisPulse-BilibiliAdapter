[English](platform-features.en.md) | [简体中文](platform-features.md) | [繁體中文](platform-features.zh-TW.md) | [日本語](platform-features.ja.md) | [Русский](platform-features.ru.md)

# Bilibili プラットフォーム機能ドキュメント

BilibiliAdapter は bilibili-api-python ベースの Bilibili DM アダプターで、Cookie / QR コードの 2 方式ログインとイベント駆動の DM 送受信に対応する。

---

## ドキュメント情報

- 対応モジュールバージョン: 0.3.2
- メンテナー: ErisPulse
- 最終更新: 2026-12-11

## 基本情報

- プラットフォーム概要：Bilibili DM ボット（公式の個人 Bot API はなく、模擬ログインで Web DM インターフェースを使用）
- アダプター名：BilibiliAdapter
- マルチアカウント：対応（アカウントごとに 1 つの Bilibili アカウント、独立したセッションリスナー）
- 接続方式：イベント駆動セッションリスニング（bilibili-api `Session`）
- 認証方式：Cookie（SESSDATA / bili_jct / buvid3 / dedeuserid）またはパネルの QR コードログイン
- チェーン修飾：`.Reply()` などのチェーン修飾メソッドに対応
- OneBot12 互換：標準メッセージセグメントに対応（text / image）

## 設定

```toml
[BilibiliAdapter.accounts.default]
login_mode = "cookie"          # cookie=手動認証情報 / qrcode=パネル QR スキャン（推奨）
sessdata = "YOUR_SESSDATA"     # cookie モードで必須
bili_jct = "YOUR_BILI_JCT"     # cookie モードで必須
buvid3 = "YOUR_BUVID3"         # 任意、リスク管理の発動確率を下げる
dedeuserid = "YOUR_UID"        # 任意、アカウントの UID
bot_id = ""                    # 空ならログイン後に自動取得
enabled = true
```

**設定項目の説明（アカウントごと）：**

- `login_mode`：ログイン方式。`cookie` は手動認証情報；`qrcode` はパネル QR スキャン（推奨）。どちらのモードの認証情報も最終的に sessdata/bili_jct などのフィールドに格納される
- `sessdata` / `bili_jct`：ログイン状態の Cookie（cookie モードで必須；パネルではパスワード形式で表示）
- `buvid3`：デバイスフィンガープリント Cookie（任意）。付与するとリスク管理の発動確率を大幅に下げられる
- `dedeuserid`：アカウント UID（任意）。`bot_id` のデフォルト取得元でもある
- `bot_id`：アカウント UID。空の場合はログイン後に `get_self_info` で自動取得

**QR コードログインの流れ**：`login_mode = "qrcode"` を保存後、Dashboard → コンポーネント設定 → アカウント追加ウィザードで「QR コードで Bilibili にログイン」を選択 → Bilibili アプリでスキャン → スマホで確認 → アダプターがログイン状態をポーリング（scan → confirm → done）。認証情報は該当アカウントの設定に自動書き込みされ有効になる。

> アダプターは `POST /bilibili/qr/start`（QR コード取得、画像 URL + セッショントークンを返す）と `POST /bilibili/qr/poll`（ログイン状態ポーリング）のエンドポイントも登録するため、サードパーティフロントエンドからも直接連携できる。ポーリングリクエストには start が返す `poll_token` が必要で、未承認のポーリングを防ぐ。

## 標準化アラインメント

本節はアダプターの ErisPulse 標準化仕様とのアラインメント動作を説明する。仕様の詳細は SDK ドキュメント《API レスポンス仕様》（`docs/zh-CN/standards/api-response.md`）を参照。

### Api.Using() アカウントルーティング修正（0.3.1）

`Api` DSL の各メソッドは以前 `Using()` で指定したアカウントを正しく消費していなかったが、修正済み：明示的な `Using()` で渡された `_account_id` とイベントチェーンの `api_context`（イベントの送信元アカウント）のいずれも対応アカウントの runtime に正しくルーティングされ、無効時は先頭アカウントにフォールバックする。

### メッセージイベントへのトップレベル message_id 補完

メッセージイベントにトップレベル `message_id` フィールド（`msg_key` から取得）を補完し、標準レスポンス構造と一致させ、`Reply()` チェーン修飾にそのまま使えるようにした。

### エラーコード正規化（0.3.1）

bilibili_api の例外はクラス別に分類：ネットワーク系例外（`NetworkException` など）は `33001`、プラットフォームインターフェースエラーは `34100` を返す（旧 34000/10004 は使用しない）。元のレスポンスは `bilibili_raw` に保持される。

| retcode | 説明 |
|---------|------|
| 0 | 成功 |
| 10002 | 非対応のアクション/メッセージセグメント |
| 10003 | パラメーター/ターゲットエラー |
| 33001 | ネットワークエラー（接続異常、タイムアウト） |
| 34100 | Bilibili インターフェースエラー（元のレスポンスは `bilibili_raw` に保持） |

### メタアクション標準化

- `get_self_info` / `get_user_info` の `data` は標準フィールドを含む：`user_id` / `user_name` / `user_displayname` / `user_remark`（Bilibili に備考の概念はなく `user_remark` は常に空）および `avatar`
- `get_version` は `{"impl": "ErisPulse-BilibiliAdapter", "version": "...", "onebot_version": "12"}` を返す
- `get_supported_actions` は対応アクション名のリストを返す

### その他

- `call_api` は標準フィールド `account_id` と旧フィールド名 `_account_id` の両方を受け付ける（標準名が優先）；フレームワーク ApiDSL が自動適応
- Converter はフレームワーク `BaseConverter` を継承し、共通フィールド（id/time/platform/self/raw）はフレームワークが統一的に構築

## メッセージ送信

すべての送信メソッドは Task を返し、await すると標準レスポンスが得られる（「戻り値形式」参照）。

### 基本送信

```python
from ErisPulse import sdk
bili = sdk.adapter.get("bilibili")

# テキスト DM（target は相手の UID）
await bili.Send.To("user", "123456789").Text("Hello Bilibili!")

# 画像 DM（URL またはローカルパス、Bilibili DM 画像に変換）
await bili.Send.To("user", "123456789").Image("https://example.com/pic.jpg")
await bili.Send.To("user", "123456789").Image("./local.png")
```

### チェーン修飾メソッド

```python
# 特定メッセージへの返信（msg_key は受信メッセージの message_id から）
await bili.Send.To("user", "123456789").Reply("msg_key").Text("受信！")
```

### OneBot12 標準セグメント送信

```python
message = [
    {"type": "text", "data": {"text": "1 行目"}},
    {"type": "image", "data": {"file": "https://example.com/img.jpg"}},
]
await bili.Send.To("user", "123456789").Raw_ob12(message)
```

### マルチアカウント送信

```python
await bili.Send.Using("account2").To("user", "123456789").Text("2 つ目のアカウントから")
```

### 対応・非対応のメッセージセグメント

| セグメント | 対応 | 説明 |
|----|------|------|
| `text` | 対応 | 連結後に `send_msg`（TEXT）で送信 |
| `image` | 対応 | `file` は URL / ローカルパス、`send_msg`（PICTURE）で送信 |
| `reply` | 部分対応 | 修飾子は受け付けるが、Bilibili DM に引用表示はなく送信コンテキストとしてのみ機能 |
| `mention` / `face` / `voice` / `video` / `file` など | 非対応 | `retcode=10002` を返し、受信したセグメントタイプを列挙 |

## 標準 API アクション（Api）

```python
from ErisPulse import sdk
bili = sdk.adapter.get("bilibili")

# 自身の情報（ニックネーム/アバター/UID）
result = await bili.Api.get_self_info()

# ユーザー公開情報（任意ユーザー、ニックネーム/アバター）
result = await bili.Api.get_user_info("123456789")

# 指定セッションの履歴メッセージ取得（begin_seqno はページング用）
result = await bili.Api.get_session_msgs("123456789", begin_seqno=0)

# 状態とバージョン
result = await bili.Api.get_status()
result = await bili.Api.get_version()

# マルチアカウント
result = await bili.Api.Using("account2").get_self_info()
```

### 対応する標準アクション

| メソッド | 説明 | データソース |
|------|------|---------|
| `get_self_info()` | 自身の情報（mid/name/face） | Web API（スペース情報） |
| `get_user_info(user_id)` | ユーザー公開情報（ニックネーム/アバター） | Web API（ユーザー情報カード） |
| `get_session_msgs(talker_id, begin_seqno)` | セッション履歴メッセージ | Web DM インターフェース（session_msgs） |
| `get_status()` | アダプター実行状態 | ローカル |
| `get_version()` | アダプターバージョン（impl/version/onebot_version） | ローカル |
| `get_supported_actions()` | 対応アクション名のリスト | ローカル |

### 非対応の標準アクション

以下の標準アクションは Bilibili DM に対応能力がなく、呼び出しは `retcode=10002` を返す：

- `get_friend_list` / `get_group_list` / `get_group_member_info`
- `delete_message`（Bilibili DM では相手側のみ自分のメッセージを撤回できる）
- `set_group_name` / `leave_group` などのグループ管理系

### 汎用アクション入口

```python
# send_message：テキストと画像セグメントの組み合わせ送信（Send チェーンと等価）
result = await bili.call_api(
    "send_message",
    account_id="default",
    target_id="123456789",
    message=[{"type": "text", "data": {"text": "hi"}}],
)
```

### コンテンツ閲覧拡張アクション（エコシステムモジュール用）

`Api.call()` / `call_api()` でコンテンツ閲覧拡張を提供（`call_adapter_api` などのエコシステムモジュール用）：

```python
result = await bili.Api.call("get_user_dynamics", uid="123456789")   # ユーザー動態（簡略エントリ）
result = await bili.Api.call("search_video", keyword="キーワード", page=1)  # 動画検索
result = await bili.Api.call("get_popular")                          # 人気コンテンツ
```

## 戻り値形式

すべての送信・API メソッドは ErisPulse アダプター標準化戻り値仕様に従う：

```python
{
    "status": "ok",              # ok / failed
    "retcode": 0,                # 0 成功；10002 非対応；10003 パラメーター/ターゲットエラー；33001 ネットワークエラー；34100 Bilibili インターフェースエラー
    "data": {...},               # レスポンスデータ（send_msg の元の戻り値）
    "self": {"platform": "bilibili", "user_id": "..."},
    "message_id": "123456",      # Bilibili msg_key
    "message": "",               # エラーメッセージ
    "bilibili_raw": {...}        # 元のレスポンス
}
```

## イベントタイプ

本平台の機能を使う前に `platform == "bilibili"` の検出が必要。

### イベントマッピング

| Bilibili DM イベント | Adapter イベント | 説明 |
|--------------|--------------|------|
| TEXT（テキストメッセージ） | message（text セグメント） | 通常のプライベートテキスト |
| PICTURE（画像メッセージ） | message（image セグメント） | content.pictures → image セグメント（URL） |
| WITHDRAW（撤回） | ログ記録のみ | 相手がメッセージを撤回 |

### イベントフィールド例

```python
{
  "id": "uuid",
  "time": 1793277000,
  "type": "message",
  "detail_type": "private",
  "platform": "bilibili",
  "self": {"platform": "bilibili", "user_id": "10000", "user_name": "Bot ニックネーム", "account_id": "default"},
  "user_id": "123456789",                  # 相手の UID（sender_uid）
  "user_nickname": "小王",                  # content.sender_name（欠落する場合あり）
  "message": [{"type": "text", "data": {"text": "こんにちは"}}],
  "alt_message": "こんにちは",
  "bilibili_raw": {...},                   # Bilibili 元の DM データ
  "bilibili_raw_type": "text"              # text / picture
}
```

### 拡張フィールドの説明

- すべての固有フィールドは `bilibili_` プレフィックスで識別（`bilibili_raw` / `bilibili_raw_type`）
- 受信画像は image セグメントで、`data.file` は Bilibili 画像ホストの URL
- `user_nickname` はメッセージ content の `sender_name` 由来で、一部のメッセージタイプでは欠落する場合がある

## 注意事項

1. **Bilibili に公式の個人 Bot API はない**：本アダプターは模擬ログインで Web DM インターフェースを使う非公式用法であり、インターフェースは Bilibili の更新で変わる可能性がある
2. **リスク管理**：高頻度/一括 DM はリスク管理を発動しやすい（アカウントの DM 機能が一時的にミュートされる）。モジュール側で必ずスロットリングすること；`buvid3` の付与で確率を下げられる
3. **ログイン状態の失効**：Cookie 期限切れ後アダプターはエラーログを記録する。QR コードを再スキャンするか Cookie を更新すること；認証情報はパネルでパスワード形式で表示される
4. 1 対 1 制限：1 対 1 の DM のみ対応；ファングループチャットは未対応
5. コンプライアンス：嫌がらせ、マーケティング一斉送信などの違反用途に使わないこと。Bilibili コミュニティルールを遵守すること
