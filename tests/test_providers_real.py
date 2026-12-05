"""Testes dos provedores Google reais (TTS, Imagen e Veo) sem rede real."""

from __future__ import annotations

import base64
import io
import json
import urllib.error
import urllib.request

import pytest

from dark_video_generator.config import PLACEHOLDER_VALUES
from dark_video_generator.providers.base import ProviderNotAvailableError
from dark_video_generator.providers.google_tts import GoogleTTSProvider
from dark_video_generator.providers.image import LICENSE_NOTE, ImageProvider
from dark_video_generator.providers.video import VideoProvider


class _FakeResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> "_FakeResponse":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False


def _json_response(payload: dict) -> _FakeResponse:
    return _FakeResponse(json.dumps(payload).encode("utf-8"))


def _http_error(url: str, code: int, msg: str = "Erro HTTP") -> urllib.error.HTTPError:
    return urllib.error.HTTPError(url, code, msg, hdrs=None, fp=io.BytesIO(b"err"))


def test_dry_run_honesto_para_os_tres_provedores(monkeypatch):
    def _forbidden_urlopen(*_args, **_kwargs):
        raise AssertionError("dry_run=True não pode chamar urllib.request.urlopen")

    monkeypatch.setattr(urllib.request, "urlopen", _forbidden_urlopen)

    tts = GoogleTTSProvider(api_key="chave-teste-google")
    tts_res = tts.synthesize("Olá documentário.", dry_run=True)
    assert tts_res["status"] == "dry-run"
    assert tts_res["audio_produced"] is False
    assert "gerado" not in tts_res["note"].lower()

    img = ImageProvider(api_key="chave-teste-google")
    img_res = img.synthesize("Mapa histórico do Brasil", dry_run=True, title="Crise de 1997")
    assert img_res["status"] == "dry-run"
    assert img_res["image_produced"] is False
    assert img_res["license_note"] == LICENSE_NOTE
    assert "Crise de 1997" in img_res["image_prompt"]
    assert "gerado" not in img_res["note"].lower()

    vid = VideoProvider(api_key="chave-teste-google")
    vid_res = vid.synthesize(
        "Cena de abertura", dry_run=True, broll_prompts=["bolsa de valores vazia"]
    )
    assert vid_res["status"] == "dry-run"
    assert vid_res["video_produced"] is False
    assert vid_res["broll"][0]["prompt"] == "bolsa de valores vazia"
    assert "gerado" not in vid_res["note"].lower()


@pytest.mark.parametrize("bad_key", [None, "", "SUA_CHAVE_GOOGLE_AQUI", "placeholder"])
def test_indisponivel_sem_chave_ou_placeholder(bad_key, monkeypatch):
    def _forbidden_urlopen(*_args, **_kwargs):
        raise AssertionError("sem chave válida não pode chamar rede")

    monkeypatch.setattr(urllib.request, "urlopen", _forbidden_urlopen)
    if bad_key:
        assert bad_key in PLACEHOLDER_VALUES

    for provider in (
        GoogleTTSProvider(api_key=bad_key),
        ImageProvider(api_key=bad_key),
        VideoProvider(api_key=bad_key),
    ):
        assert provider.is_available() is False
        with pytest.raises(ProviderNotAvailableError, match="GOOGLE_API_KEY"):
            provider.synthesize("Texto de teste", dry_run=False)


def test_modelos_e_voz_padrao_ou_por_env(monkeypatch):
    monkeypatch.setenv("GOOGLE_TTS_VOICE", "pt-BR-Wavenet-B")
    monkeypatch.setenv("GOOGLE_IMAGEN_MODEL", "imagen-custom-01")
    monkeypatch.setenv("GOOGLE_VEO_MODEL", "veo-custom-01")

    assert GoogleTTSProvider().voice_name == "pt-BR-Wavenet-B"
    assert GoogleTTSProvider(voice_name="pt-BR-Standard-A").voice_name == "pt-BR-Standard-A"
    assert ImageProvider().model_id == "imagen-custom-01"
    assert ImageProvider(model_id="imagen-explicit").model_id == "imagen-explicit"
    assert VideoProvider().model_id == "veo-custom-01"
    assert VideoProvider(model_id="veo-explicit").model_id == "veo-explicit"


def test_google_tts_real_mockado(monkeypatch):
    calls: list[dict] = []
    expected_audio = b"ID3-fake-mp3-audio"
    encoded = base64.b64encode(expected_audio).decode("ascii")

    def _fake_urlopen(req, timeout=0):
        calls.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "body": json.loads(req.data.decode("utf-8")),
                "timeout": timeout,
            }
        )
        return _json_response({"audioContent": encoded})

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    provider = GoogleTTSProvider(
        api_key="chave-teste-google", voice_name="pt-BR-Neural2-B", language_code="pt-BR"
    )
    result = provider.synthesize("Teste de narração.", dry_run=False, timeout=25)

    assert len(calls) == 1
    assert calls[0]["url"] == (
        "https://texttospeech.googleapis.com/v1/text:synthesize?key=chave-teste-google"
    )
    assert calls[0]["method"] == "POST"
    assert calls[0]["timeout"] == 25
    assert calls[0]["body"] == {
        "input": {"text": "Teste de narração."},
        "voice": {"languageCode": "pt-BR", "name": "pt-BR-Neural2-B"},
        "audioConfig": {"audioEncoding": "MP3"},
    }
    assert result == {
        "status": "ok",
        "provider": "google-tts",
        "voice_name": "pt-BR-Neural2-B",
        "bytes": len(expected_audio),
        "audio_produced": True,
        "audio_bytes": expected_audio,
    }


def test_google_tts_audio_content_ausente_ou_invalido(monkeypatch):
    monkeypatch.setattr(urllib.request, "urlopen", lambda _req, timeout=0: _json_response({}))
    provider = GoogleTTSProvider(api_key="chave-teste-google")
    with pytest.raises(ProviderNotAvailableError, match="audioContent"):
        provider.synthesize("Teste", dry_run=False)

    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda _req, timeout=0: _json_response({"audioContent": "nao-e-base64!!!"}),
    )
    with pytest.raises(ProviderNotAvailableError, match="base64"):
        provider.synthesize("Teste", dry_run=False)


def test_image_provider_real_mockado_e_aspect_ratio(monkeypatch):
    calls: list[dict] = []
    expected_img = b"\x89PNG\r\n\x1a\nfake-image"
    encoded = base64.b64encode(expected_img).decode("ascii")

    def _fake_urlopen(req, timeout=0):
        calls.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": {k.lower(): v for k, v in req.header_items()},
                "body": json.loads(req.data.decode("utf-8")),
            }
        )
        return _json_response(
            {"predictions": [{"bytesBase64Encoded": encoded, "mimeType": "image/jpeg"}]}
        )

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    provider = ImageProvider(api_key="chave-teste-google", model_id="imagen-3.0-generate-002")
    result = provider.synthesize("Ilustração 2D do pregão", dry_run=False, aspect_ratio="9:16")

    assert len(calls) == 1
    assert calls[0]["url"] == (
        "https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict"
    )
    assert calls[0]["method"] == "POST"
    assert calls[0]["headers"]["x-goog-api-key"] == "chave-teste-google"
    assert calls[0]["headers"]["content-type"] == "application/json"
    assert calls[0]["body"] == {
        "instances": [{"prompt": "Ilustração 2D do pregão"}],
        "parameters": {"sampleCount": 1, "aspectRatio": "9:16"},
    }
    assert result == {
        "status": "ok",
        "provider": "image",
        "model_id": "imagen-3.0-generate-002",
        "aspect_ratio": "9:16",
        "mime_type": "image/jpeg",
        "bytes": len(expected_img),
        "image_produced": True,
        "image_bytes": expected_img,
        "license_note": LICENSE_NOTE,
    }

    with pytest.raises(ValueError, match="aspect_ratio"):
        provider.synthesize("Prompt", dry_run=False, aspect_ratio="1:1")


def test_video_provider_v13_rejeita_duracao_acima_de_8s(monkeypatch):
    def _forbidden_urlopen(*_args, **_kwargs):
        raise AssertionError("V13 deve bloquear antes de chamar a API")

    monkeypatch.setattr(urllib.request, "urlopen", _forbidden_urlopen)

    # Mesmo sem chave configurada, V13 é validado primeiro
    provider = VideoProvider(api_key=None)
    for invalid_dur in (0, -2, 9, 12, True):
        with pytest.raises(ValueError, match="V13: clipe Veo limitado a no máximo 8 s"):
            provider.synthesize("Plano longo", dry_run=False, duration_sec=invalid_dur)


def test_video_provider_polling_multistep_uri_e_v19(monkeypatch):
    calls: list[dict] = []
    sleeps: list[float] = []
    expected_video = b"\x00\x00\x00\x18ftypmp42-fake-video"
    ref_image = b"PNG-personagem-travado"

    responses = iter(
        [
            _json_response({"name": "models/veo-2.0-generate-001/operations/op-1"}),
            _json_response({"name": "models/veo-2.0-generate-001/operations/op-1", "done": False}),
            _json_response({"name": "models/veo-2.0-generate-001/operations/op-1", "done": False}),
            _json_response(
                {
                    "name": "models/veo-2.0-generate-001/operations/op-1",
                    "done": True,
                    "response": {
                        "generateVideoResponse": {
                            "generatedSamples": [
                                {
                                    "video": {
                                        "uri": "https://generativelanguage.googleapis.com/v1beta/files/v1:download?alt=media"
                                    }
                                }
                            ]
                        }
                    },
                }
            ),
            _FakeResponse(expected_video),
        ]
    )

    def _fake_urlopen(req, timeout=0):
        calls.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": {k.lower(): v for k, v in req.header_items()},
                "body": json.loads(req.data.decode("utf-8")) if req.data else None,
            }
        )
        return next(responses)

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    provider = VideoProvider(api_key="chave-teste-google", model_id="veo-2.0-generate-001")
    result = provider.synthesize(
        "Personagem caminhando na chuva",
        dry_run=False,
        duration_sec=8,
        aspect_ratio="9:16",
        image_bytes=ref_image,
        image_mime_type="image/webp",
        poll_interval=1.5,
        max_polls=5,
        sleep_fn=sleeps.append,
    )

    assert len(calls) == 5
    assert calls[0]["method"] == "POST"
    assert calls[0]["url"] == (
        "https://generativelanguage.googleapis.com/v1beta/models/veo-2.0-generate-001:predictLongRunning"
    )
    assert calls[0]["headers"]["x-goog-api-key"] == "chave-teste-google"
    assert calls[0]["body"] == {
        "instances": [
            {
                "prompt": "Personagem caminhando na chuva",
                "image": {
                    "bytesBase64Encoded": base64.b64encode(ref_image).decode("ascii"),
                    "mimeType": "image/webp",
                },
            }
        ],
        "parameters": {"aspectRatio": "9:16", "durationSeconds": 8},
    }
    assert calls[1]["method"] == "GET"
    assert calls[1]["url"] == (
        "https://generativelanguage.googleapis.com/v1beta/models/veo-2.0-generate-001/operations/op-1"
    )
    assert calls[1]["headers"]["x-goog-api-key"] == "chave-teste-google"
    assert calls[4]["method"] == "GET"
    assert calls[4]["url"] == (
        "https://generativelanguage.googleapis.com/v1beta/files/v1:download?alt=media"
    )
    assert calls[4]["headers"]["x-goog-api-key"] == "chave-teste-google"
    assert sleeps == [1.5, 1.5]
    assert result == {
        "status": "ok",
        "provider": "video",
        "model_id": "veo-2.0-generate-001",
        "duration_sec": 8,
        "bytes": len(expected_video),
        "video_produced": True,
        "video_bytes": expected_video,
    }


def test_video_provider_inline_base64_sem_v19(monkeypatch):
    calls: list[dict] = []
    expected_video = b"inline-mp4-bytes"
    encoded = base64.b64encode(expected_video).decode("ascii")

    responses = iter(
        [
            _json_response({"name": "operations/op-inline"}),
            _json_response(
                {
                    "name": "operations/op-inline",
                    "done": True,
                    "response": {
                        "generateVideoResponse": {
                            "generatedSamples": [
                                {"video": {"bytesBase64Encoded": encoded}}
                            ]
                        }
                    },
                }
            ),
        ]
    )

    def _fake_urlopen(req, timeout=0):
        calls.append(
            {
                "url": req.full_url,
                "body": json.loads(req.data.decode("utf-8")) if req.data else None,
            }
        )
        return next(responses)

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    provider = VideoProvider(api_key="chave-teste-google")
    result = provider.synthesize("Mapa animado", dry_run=False, duration_sec=4, sleep_fn=lambda _: None)

    assert len(calls) == 2
    assert "image" not in calls[0]["body"]["instances"][0]
    assert result["video_produced"] is True
    assert result["video_bytes"] == expected_video
    assert result["duration_sec"] == 4


def test_video_provider_erro_operacao_e_timeout_polling(monkeypatch):
    err_responses = iter(
        [
            _json_response({"name": "operations/op-err"}),
            _json_response({"name": "operations/op-err", "done": True, "error": {"code": 500}}),
        ]
    )
    monkeypatch.setattr(urllib.request, "urlopen", lambda _req, timeout=0: next(err_responses))
    provider = VideoProvider(api_key="chave-teste-google")
    with pytest.raises(ProviderNotAvailableError, match="erro na operação"):
        provider.synthesize("Teste erro", dry_run=False, sleep_fn=lambda _: None)

    timeout_responses = iter(
        [
            _json_response({"name": "operations/op-slow"}),
            _json_response({"done": False}),
            _json_response({"done": False}),
        ]
    )
    monkeypatch.setattr(urllib.request, "urlopen", lambda _req, timeout=0: next(timeout_responses))
    with pytest.raises(ProviderNotAvailableError, match="expirou"):
        provider.synthesize(
            "Teste timeout",
            dry_run=False,
            max_polls=2,
            poll_interval=0.1,
            sleep_fn=lambda _: None,
        )


@pytest.mark.parametrize("code", [400, 401, 403])
@pytest.mark.parametrize(
    "factory",
    [
        lambda: GoogleTTSProvider(api_key="chave-teste-google"),
        lambda: ImageProvider(api_key="chave-teste-google"),
        lambda: VideoProvider(api_key="chave-teste-google"),
    ],
)
def test_http_4xx_sem_retry(monkeypatch, factory, code):
    attempts = 0
    sleeps: list[float] = []

    def _fail_4xx(req, timeout=0):
        nonlocal attempts
        attempts += 1
        raise _http_error(req.full_url, code, "Client Error")

    monkeypatch.setattr(urllib.request, "urlopen", _fail_4xx)
    provider = factory()
    with pytest.raises(ProviderNotAvailableError):
        provider.synthesize("Teste erro cliente", dry_run=False, retries=3, sleep_fn=sleeps.append)

    assert attempts == 1
    assert sleeps == []


def test_retry_esgotado_e_mascaramento_chave_tts(monkeypatch):
    sleeps: list[float] = []

    def _always_fail(req, timeout=0):
        raise urllib.error.URLError(f"falha em {req.full_url}")

    monkeypatch.setattr(urllib.request, "urlopen", _always_fail)
    tts = GoogleTTSProvider(api_key="segredo-nao-vazar")
    with pytest.raises(ProviderNotAvailableError) as exc_info:
        tts.synthesize("Teste", dry_run=False, retries=3, sleep_fn=sleeps.append)

    assert sleeps == [2, 4]
    assert "segredo-nao-vazar" not in str(exc_info.value)


def test_image_provider_default_mime_type_png(monkeypatch):
    encoded = base64.b64encode(b"png-bytes").decode("ascii")
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda _req, timeout=0: _json_response({"predictions": [{"bytesBase64Encoded": encoded}]}),
    )
    res = ImageProvider(api_key="chave-teste-google").synthesize("Mapa", dry_run=False)
    assert res["mime_type"] == "image/png"
    assert res["aspect_ratio"] == "16:9"


def test_retry_503_recupera_para_os_tres_provedores(monkeypatch):
    # 1. GoogleTTSProvider: 503 -> 503 -> 200
    tts_attempts = 0
    tts_sleeps: list[float] = []
    tts_audio = b"mp3-ok"

    def _tts_urlopen(req, timeout=0):
        nonlocal tts_attempts
        tts_attempts += 1
        if tts_attempts < 3:
            raise _http_error(req.full_url, 503, "Service Unavailable")
        return _json_response({"audioContent": base64.b64encode(tts_audio).decode("ascii")})

    monkeypatch.setattr(urllib.request, "urlopen", _tts_urlopen)
    tts_res = GoogleTTSProvider(api_key="chave-teste-google").synthesize(
        "Recupera", dry_run=False, retries=3, sleep_fn=tts_sleeps.append
    )
    assert tts_attempts == 3
    assert tts_sleeps == [2, 4]
    assert tts_res["audio_bytes"] == tts_audio

    # 2. ImageProvider: 503 -> 200
    img_attempts = 0
    img_sleeps: list[float] = []
    img_bytes = b"png-ok"

    def _img_urlopen(req, timeout=0):
        nonlocal img_attempts
        img_attempts += 1
        if img_attempts == 1:
            raise _http_error(req.full_url, 503, "Service Unavailable")
        return _json_response(
            {"predictions": [{"bytesBase64Encoded": base64.b64encode(img_bytes).decode("ascii")}]}
        )

    monkeypatch.setattr(urllib.request, "urlopen", _img_urlopen)
    img_res = ImageProvider(api_key="chave-teste-google").synthesize(
        "Recupera imagem", dry_run=False, retries=3, sleep_fn=img_sleeps.append
    )
    assert img_attempts == 2
    assert img_sleeps == [2]
    assert img_res["image_bytes"] == img_bytes

    # 3. VideoProvider: URLError no POST -> 200 POST -> 503 no GET -> 200 GET (inline)
    vid_calls = 0
    vid_sleeps: list[float] = []
    vid_bytes = b"mp4-ok"

    def _vid_urlopen(req, timeout=0):
        nonlocal vid_calls
        vid_calls += 1
        if vid_calls == 1:
            raise urllib.error.URLError("falha temporaria")
        if vid_calls == 2:
            return _json_response({"name": "operations/op-rec"})
        if vid_calls == 3:
            raise _http_error(req.full_url, 503, "Service Unavailable")
        return _json_response(
            {
                "name": "operations/op-rec",
                "done": True,
                "response": {
                    "generateVideoResponse": {
                        "generatedSamples": [
                            {"video": {"bytesBase64Encoded": base64.b64encode(vid_bytes).decode("ascii")}}
                        ]
                    }
                },
            }
        )

    monkeypatch.setattr(urllib.request, "urlopen", _vid_urlopen)
    vid_res = VideoProvider(api_key="chave-teste-google").synthesize(
        "Recupera vídeo", dry_run=False, retries=3, sleep_fn=vid_sleeps.append
    )
    assert vid_calls == 4
    assert vid_sleeps == [2, 2]
    assert vid_res["video_bytes"] == vid_bytes
