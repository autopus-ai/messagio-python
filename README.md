# Messagio Python SDK

[![PyPI](https://img.shields.io/pypi/v/messagio-sdk)](https://pypi.org/project/messagio-sdk/)

[한국어](#한국어) · [English](#english)

## 한국어

Python 3.9 이상용 서버 SDK입니다. 표준 라이브러리만 씁니다.

[소스 설치와 배포 현황](https://github.com/autopus-ai/messagio-docs) · [실행 예제](https://github.com/autopus-ai/messagio-examples) · [에이전트 스킬](https://github.com/autopus-ai/messagio-skills)

### 설치

아래 명령은 해당 버전이 레지스트리에 등록된 뒤 사용하세요. 등록 전에는 위 소스 설치 안내를 이용하세요.

```sh
pip install messagio-sdk
```

### 첫 SMS 보내기

키는 콘솔 → 개발자 → API 키(`<key_id>.<secret>`, 서버에만 보관)에서 만듭니다.

```python
import os
from msgmcp import Composition, MsgmcpClient

client = MsgmcpClient("https://api.messag.io", "https://api.messag.io", os.environ["MESSAGIO_API_KEY"])
message = Composition(os.environ["MESSAGIO_SENDER_ID"], "+821012345678", "Hello from Messagio", requested_type="SMS")
sent = client.send(message, "order-123-notice")  # persist the key: a retry with it never sends twice
print(sent.message_id)
```

전체 메서드 목록과 오류·재시도 규칙은 [docs/REFERENCE.md](docs/REFERENCE.md)에 있습니다.

- 문서: https://messag.io/developers
- API: https://api.messag.io
- 버전 정책: 0.x 동안에는 마이너 버전에서 호환되지 않는 변경이 있을 수 있고, CHANGELOG에 적습니다. 1.0.0부터는 SemVer를 따릅니다.
- 보안 문제는 [SECURITY.md](SECURITY.md)의 방법으로 비공개 신고해 주세요.

## English

Server SDK for Python 3.9+, standard library only.

[Build from source and check availability](https://github.com/autopus-ai/messagio-docs) · [Examples](https://github.com/autopus-ai/messagio-examples) · [Agent skills](https://github.com/autopus-ai/messagio-skills)

### Install

Use the following instructions once the version is listed in the registry. Until then, use the source guide above.

```sh
pip install messagio-sdk
```

### Send your first SMS

Create the key in the console → Developers → API key (`<key_id>.<secret>`, server side only).

```python
import os
from msgmcp import Composition, MsgmcpClient

client = MsgmcpClient("https://api.messag.io", "https://api.messag.io", os.environ["MESSAGIO_API_KEY"])
message = Composition(os.environ["MESSAGIO_SENDER_ID"], "+821012345678", "Hello from Messagio", requested_type="SMS")
sent = client.send(message, "order-123-notice")  # persist the key: a retry with it never sends twice
print(sent.message_id)
```

Every method, error and retry rule is listed in [docs/REFERENCE.md](docs/REFERENCE.md).

- Documentation: https://messag.io/developers
- API: https://api.messag.io
- Versioning: while on 0.x a minor release may break compatibility, always noted in the CHANGELOG. From 1.0.0 on the package follows SemVer.
- Report security issues privately as described in [SECURITY.md](SECURITY.md).

## License

Apache License 2.0; see [LICENSE](LICENSE) and [NOTICE](NOTICE). Copyright 2026 주식회사 메시지오 (Messagio Inc.).
