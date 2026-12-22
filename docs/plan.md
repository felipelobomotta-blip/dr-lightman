# Review a statement with your ChatGPT plan

The live app can ask the installed [Codex CLI](https://developers.openai.com/codex/cli/) for a second reading. There is no API key field. These instructions cover the manual text review. The local camera, microphone and contradiction checks work independently.

1. Install the official CLI and run `codex login`. Choose [Sign in with ChatGPT](https://developers.openai.com/codex/auth/). On Windows, restart the local server after changing PATH.
2. Open [Run Lie To Me.cmd](<../Run Lie To Me.cmd>) and open the live studio. Expand **Check facts & earlier answers → Review with your ChatGPT plan**. Select **Check login**. It checks local CLI status without starting a model review.
3. Paste a short exchange in **Review text**, or use **Use statement & sources** after checking a statement. This copies up to three visible excerpts and their links into the editable box. Delete identifying details and unrelated material. Use public or authorized text only.
4. Select **Send to Codex** once. Read the statement summary, evidence gap and follow-up question. Verify claims against the original records. A missing source or an apparent contradiction does not establish intent.

Try this fictional example with no camera or public search.

> Lee says the bus arrived at 9. A ticket shows a departure at 10.

A useful review distinguishes arrival from departure and asks for records for the same route, date and stop. The [CLI adapter](../src/lightman/plan.py) was tested with Codex CLI 0.170.0 on Windows and this fictional scenario. CLI defaults and model availability vary. The button does not select the Astra benchmark configuration.

## What leaves the computer

**Send to Codex** shares up to 4,000 characters of review text with OpenAI through [codex exec](https://developers.openai.com/codex/noninteractive/), plus the app's fixed instructions and output format. The CLI may supply its own context and metadata. Plan limits and credit settings apply. There is no automatic retry, plan switch or API key fallback. The separate [live reviewer](live-review.md) requires explicit opt-in and a new speaker assignment.

The adapter checks for ChatGPT login, starts an ephemeral read-only session in a temporary directory, ignores user configuration and disables shell execution, web search, plugins, apps, computer control, memory and subagents. It passes text through stdin. The app discards the temporary schema and result when the call ends. The provider's own retention policy still applies. Editing or clearing the panel discards the displayed result and suppresses late replies. It cannot recall a request already sent.

For a two-way connection to the official Claude Code or Antigravity client, see [the MCP setup](live-review.md).

**Copy for another assistant** puts review instructions and text on the system clipboard. Paste into a client you trust if you choose. Clipboard history or sync may keep a copy. Lie To Me does not automate a Claude subscription as an application backend or read session tokens. See [Anthropic's authentication rules](https://code.claude.com/docs/en/legal-and-compliance) and [Google's migration from Gemini CLI consumer accounts to Antigravity](https://developers.google.com/gemini-code-assist/docs/deprecations/code-assist-individuals).

If login fails, check `codex login status` in the account running the server. Only the ChatGPT login mode is accepted. If the CLI is absent or incompatible, update it or use the copy button. The offline archive has no local server or CLI access.
