# The passenger's chat

The chat and the assistant, in `backend/app/modules/chat/`. Every route needs a passenger's token.
Operators get 403 and use the [support panel](support-panel.md) routes. A case of another passenger
answers 404.

| Route under `/api/v1` | Does |
|---|---|
| `GET /cases` | The passenger's cases, newest first, without messages |
| `GET /cases/{id}` | One case with its whole chat |
| `POST /cases/{id}/messages` | Saves a message and starts the assistant's reply |
| `POST /cases/{id}/reply` | Answers the last message: the first one of a new case, or "try again" |
| `GET /cases/{id}/replies/{reply id}/stream` | Follows a reply with server-sent events (SSE) |
| `POST /cases/{id}/stop` | Stops the reply that is being written |

`POST /cases` and `POST /cases/{id}/operator-request` belong to their own modules.

## From the browser

1. **New case:** `POST /cases`, then `POST /cases/{id}/reply` without a body. The assistant answers the
   description.
2. **New message:** `POST /cases/{id}/messages` with `client_message_id` and `content`. The answer has the
   saved `message` and a `reply`. The reply is null once an operator is responsible.
3. **Follow the reply** if its status is `streaming`. Use `fetch`, because `EventSource` cannot send the
   bearer header.
4. **After a lost connection,** open the stream again with the last `id` in the `Last-Event-ID` header. Only
   the missing text is sent.

```text
id: 01a2d2b0-5535-78f1-8fd5-ff3b06be1bcc:11
event: delta
data: {"content": "متوجه شدم. "}

event: done
data: {"status": "complete"}
```

| Event | Meaning |
|---|---|
| `delta` | New text. Add it to the end. |
| `done` | The final status: `complete`, `interrupted` or `failed`. Offer "try again" for the last two. |
| `error` | The stream could not go on. Open it again after a moment. |

Poll `GET /cases/{id}` for messages of the operator and changes of the case. Ignore an answer with a lower
`version`. Text that is still streaming does not raise it.

| Status and code | Meaning |
|---|---|
| 409 `case_closed` | The case takes no new messages |
| 409 `operator_responsible` | An operator answers now, so there is nothing to try again |
| 409 `duplicate_request` | The `client_message_id` was used for another text or case |

## How a reply is written

One transaction saves the message, an empty reply with the status `streaming`, and the AI run. Only then
does a background worker ask the model. It saves new text up to four times per second, and the stream sends
only what is saved. See [decision 6](decisions/0006-save-before-sending.md).

- **The same message twice** finds the first one, so it is saved once and reaches the model once.
- **"Try again" twice** returns the same reply. The question is not saved again.
- **A newer question** ends a reply that is still being written.
- **Asking for an operator** does not stop the assistant. Accepting does. The worker then loses the run and
  can write nothing more.
- **A reply is `complete` only if the model said so.** An answer that is cut off or too long is `failed`.
- **The prompt** holds the finished chat messages of this case only. A long chat loses its middle, never the
  first report or the newest messages.

Each run stores the time to the first text, the total time and the tokens in `model_runs`. The log has them
too, with the number of requests in the chat. Tokens are estimated as in the course.

## The model

`AI_MODE=mock` is the default. It sends one piece per second for four seconds and needs no internet or key.
For a real model, set `AI_MODE=live`, `AI_BASE_URL`, `AI_API_KEY` and `AI_MODEL` in `.env`. Any provider with the
OpenAI chat API works, such as OpenRouter or Liara.

Our key is for AvalAI:

```text
AI_MODE=live
AI_BASE_URL=https://api.avalai.ir/v1
AI_API_KEY=<the key of the team, never in git>
AI_MODEL=deepseek-v4.1-flash
AI_DISABLE_THINKING=true
```

`uv run python -m scripts.try_model` asks the model for one reply and one summary, to check these values.
