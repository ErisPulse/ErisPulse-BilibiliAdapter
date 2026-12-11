"""配置声明形态契约（离线）：基类归属、默认值、键集合。

不读取用户 config、不发起网络请求；仅断言类声明与 dataclass 默认值。
"""

from dataclasses import fields, is_dataclass

from ErisPulse.Core.Bases import BaseConfig, BotAccountConfig

from BilibiliAdapter.Core import BilibiliAdapter

# 已发布账户配置键（含 BotAccountConfig 基础字段），不得改名
ACCOUNT_KEYS = {
    "enabled",
    "name",
    "login_mode",
    "sessdata",
    "bili_jct",
    "buvid3",
    "dedeuserid",
    "bot_id",
}


def test_global_config_declared_as_empty_baseconfig():
    cls = BilibiliAdapter.ConfigClass
    assert cls is not None
    assert is_dataclass(cls)
    assert issubclass(cls, BaseConfig)
    assert cls.__doc__, "空全局配置类需在 docstring 说明无全局配置项"
    assert {f.name for f in fields(cls)} == set()


def test_account_config_is_botaccountconfig_subclass():
    cls = BilibiliAdapter.AccountConfigClass
    assert cls is not None
    assert is_dataclass(cls)
    assert issubclass(cls, BotAccountConfig)


def test_account_defaults_unchanged():
    cfg = BilibiliAdapter.AccountConfigClass()
    assert cfg.enabled is True
    assert cfg.name == ""
    assert cfg.login_mode == "cookie"
    assert cfg.sessdata == ""
    assert cfg.bili_jct == ""
    assert cfg.buvid3 == ""
    assert cfg.dedeuserid == ""
    assert cfg.bot_id == ""


def test_account_key_set_unchanged():
    names = {f.name for f in fields(BilibiliAdapter.AccountConfigClass)}
    assert names == ACCOUNT_KEYS
    assert not any(n.startswith("_") for n in names)
