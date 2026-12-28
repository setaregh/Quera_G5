# 6. Save text first, then send it

**Problem.** A passenger loses the connection in the middle of a reply. If the browser had shown text
that was not saved, nobody could tell where to continue.

**Decision.** The backend writes the reply, not the browser's request, so losing the browser does not end
it. Each piece of text is saved before it is sent. The browser remembers how many characters of the reply
it has, as `<reply id>:<number>`, and asks for the rest. Saved text can grow but never change.

**Not chosen**

- **Numbering the pieces.** Their borders would have to be stored too, and mean nothing after a restart.
- **Ending the reply with the connection.** A short loss of signal would cost the answer.

**Cost.** One small write at most every half second for each reply. A reply can finish with nobody
watching, so the whole reply is limited to 60 seconds.

**Proof.** `test_streaming_text_is_never_rewritten` and `test_reader_sees_only_committed_text`. Streaming
itself belongs to the chat module and is not built yet.
