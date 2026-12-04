"""Editable site copy (SiteContent rows): default content and seeding.

`_DEFAULT_CONTENT` is inserted on first boot only — existing DB rows are never overwritten.
"""

from __future__ import annotations

from ..core.database import db_context
from ..models import SiteContent


_DEFAULT_CONTENT: list[dict] = [
    {"key": "home.eyebrow",        "value_ko": "Online Photography Exhibition", "value_en": "Online Photography Exhibition"},
    {"key": "home.hero_title",     "value_ko": "Capture Moments, Treasure Memories", "value_en": "Capture Moments, Treasure Memories"},
    {"key": "home.hero_body",      "value_ko": "그가 담은 순간들을 기록하다", "value_en": "Hold fleeting moments and turn them into memories that stay."},
    {"key": "home.preview_eyebrow","value_ko": "Preview", "value_en": "Preview"},
    {"key": "about.name",          "value_ko": "SUNGHOON KIM", "value_en": "SUNGHOON KIM"},
    {"key": "about.role",          "value_ko": "Photographer", "value_en": "Photographer"},
    {"key": "about.bio",           "value_ko": "기억은 사라지고 장면은 흐려집니다. 그래서 사진으로 순간을 붙잡고, 오래 남을 감각을 기록합니다.", "value_en": "Memories fade and scenes soften. Photography is how I hold onto a moment and preserve what it felt like."},
    {"key": "about.quote",         "value_ko": "\"영원한 기억은 없습니다. 그래서 기록이 필요합니다.\"", "value_en": "\"There are no eternal memories, so we need to record them.\""},
    {"key": "about.link_1_label",  "value_ko": "Unsplash",   "value_en": "Unsplash"},
    {"key": "about.link_1_url",    "value_ko": "https://unsplash.com/@c2gno", "value_en": "https://unsplash.com/@c2gno"},
    {"key": "about.link_2_label",  "value_ko": "Instagram",  "value_en": "Instagram"},
    {"key": "about.link_2_url",    "value_ko": "https://www.instagram.com/c2gno/", "value_en": "https://www.instagram.com/c2gno/"},
    {"key": "about.link_3_label",  "value_ko": "Email",      "value_en": "Email"},
    {"key": "about.link_3_url",    "value_ko": "mailto:cigno@cigno.kr", "value_en": "mailto:cigno@cigno.kr"},

    {"key": "system.alert_login",        "value_ko": "true", "value_en": "true"},
    {"key": "system.alert_attack",       "value_ko": "true", "value_en": "true"},
    {"key": "system.alert_weekly",       "value_ko": "true", "value_en": "true"},
    {"key": "system.alert_visitor",      "value_ko": "false", "value_en": "false"},
    {"key": "system.weekly_report_day",  "value_ko": "mon", "value_en": "mon"},
    {"key": "system.weekly_report_hour", "value_ko": "9", "value_en": "9"},
    {"key": "system.auto_backup",        "value_ko": "false", "value_en": "false"},
    {"key": "system.auto_backup_day",    "value_ko": "sun", "value_en": "sun"},
    {"key": "system.auto_backup_hour",   "value_ko": "3", "value_en": "3"},
]


def seed_content() -> None:
    with db_context() as db:
        for item in _DEFAULT_CONTENT:
            exists = db.query(SiteContent).filter(SiteContent.key == item["key"]).first()
            if not exists:
                db.add(SiteContent(**item))
