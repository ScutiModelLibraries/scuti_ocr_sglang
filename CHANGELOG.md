# Changelog

## 0.1.0

- First version: Baidu's SGLang server for Unlimited OCR 2 runs as a child process of this service, behind the admin page, tokens, rate limits, metrics, settings and update checks shared with the other model services.
- `POST /v1/chat/completions` and `GET /v1/models` are forwarded to SGLang, streams included. Baidu's no-repeat n-gram logit processor is added to requests that send `custom_params`.
- SGLang flags and the page-window variables are settings; `POST /admin/restart` restarts the child; a weights update restarts it too.
- Not yet run on a GPU host: the Dockerfile has never been built.
