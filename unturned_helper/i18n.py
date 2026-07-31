import json
from pathlib import Path


DEFAULT_LANGUAGE = "zh_CN"
SUPPORTED_LANGUAGES = {
    "zh_CN": "中文",
    "en_US": "English",
}


class Translator:
    def __init__(self, language: str = DEFAULT_LANGUAGE) -> None:
        self.language = language if language in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE
        self._messages = self._load_messages(self.language)

    def _load_messages(self, language: str) -> dict[str, str]:
        locale_path = Path(__file__).with_name("locales") / f"{language}.json"
        fallback_path = Path(__file__).with_name("locales") / f"{DEFAULT_LANGUAGE}.json"

        try:
            messages = json.loads(locale_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            messages = {}

        if language != DEFAULT_LANGUAGE:
            try:
                fallback = json.loads(fallback_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                fallback = {}
            fallback.update(messages)
            messages = fallback

        return messages

    def t(self, key: str, **kwargs: object) -> str:
        template = self._messages.get(key, key)
        if kwargs:
            return template.format(**kwargs)
        return template
