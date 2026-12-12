# Changelog

## 0.1.0

- The Unlimited OCR 2 (SGLang) service became a small async client library,
  `scuti_ocr_sglang`. The former service is preserved at git tag `service-final`;
  this library talks to one SGLang server the user starts and no longer ships a
  web server, admin page, tokens, settings files, or Docker.
- This library has never been run against a real SGLang server.
