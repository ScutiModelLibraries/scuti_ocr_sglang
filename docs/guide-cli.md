# Test it from the command line

Calls SGLang OCR with PowerShell only, no admin page. Port 29260. Replace `<...>` values. The commands were written from the code and not yet run against a live server.

## Get a token

Every call except `/health` needs a token while `SERVICE_ADMIN_PASSWORD` is set. Admin calls take the admin password itself; a token works only on `/v1/*`. Create one token and reuse it. Each `POST /admin/tokens` call makes a new one, so do not put it in a loop. Revoke extras on the admin page.

```powershell
$base = "http://127.0.0.1:29260"
$pw   = @{ "X-Internal-Token" = "<SERVICE_ADMIN_PASSWORD>" }
$tok  = (Invoke-RestMethod -Method Post -Uri "$base/admin/tokens" -Headers $pw -ContentType "application/json" -Body '{"name":"cli-test"}').token
$tok
$h    = @{ "X-Internal-Token" = $tok }
Invoke-RestMethod "$base/health"
```

`$pw` (the admin password) is for `/admin/*` only. `$h` (the token) is for `/v1/*` only; using the password there gives `Invalid token`. `$tok` prints once: save it to skip this step next time, then set `$h` from it. With no admin password set there is no auth: skip `-Headers $h`.

## Call it

Build the request from an image. The text part is Baidu's prompt, as in the README.

```powershell
$img = [Convert]::ToBase64String([IO.File]::ReadAllBytes("<page.png>"))
$req = @{ model = "unlimited-ocr-2"; max_tokens = 2048; messages = @(@{ role = "user"; content = @(
  @{ type = "image_url"; image_url = @{ url = "data:image/png;base64,$img" } },
  @{ type = "text"; text = "<PAGE><image>...Multi page parsing." }) }) } | ConvertTo-Json -Depth 8
Invoke-RestMethod -Method Post -Uri "$base/v1/chat/completions" -Headers $h -ContentType "application/json" -Body ([Text.Encoding]::UTF8.GetBytes($req))
```

The first start takes minutes to load: `GET /health` shows `ready`. Not yet run against a live server by this guide.

## Problems

| Answer | Cause |
|---|---|
| `401` | Wrong value: admin routes need the admin password, `/v1/*` needs a token. |
| `403` | The token's *projects* list does not include what you asked for. |
| `429` | Token rate used up or too many calls waiting; wait `Retry-After` seconds. |
| `422` | A field is unknown or out of range; the answer says which. |
| connection refused | Not running, or another port; see the run-path guides. |

Before first inference, follow [Downloaded weights](guide-web-ui.md#downloaded-weights): open `/admin/` → Updates → Download. Startup never downloads weights.
