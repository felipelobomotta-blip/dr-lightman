# Live context review

Open [Run Lie To Me.cmd](<../Run Lie To Me.cmd>), choose the studio and expand **Check facts & earlier answers → Live review**. The feature starts off. Use public material or get explicit permission to send the conversation to the selected provider.

1. Start a session. Choose the reviewer. For Claude Code or Antigravity, connect after starting capture as explained below.
2. Label a question **3 · Question** and earlier answers **1 · Answer** or **2 · Answer**. Keep each answer label tied to one person.
3. Enable **Enable for new assigned answers in this session**. Assign the next answer. Unassign within 1.8 seconds to cancel it. Assignment is manual. Existing labels alone do not trigger a review.
4. Inspect **Latest shared context**. The review has a statement summary, missing evidence and one neutral question. Check it against the recording. These suggestions do not establish truthfulness or intent.

The packet contains the selected answer, up to three earlier clear answers from the same label, and the most recent labeled question since that speaker's last answer, if available. Each turn is limited to 720 characters. Unassigned and uncertain turns, other speakers' answers, reference files, web results and media are excluded. A question may itself mention someone else. Assignments and automatic transcripts can be wrong.

## Codex with ChatGPT

Use [codex login](https://developers.openai.com/codex/auth/) to sign in with ChatGPT. The local CLI reviews the packet asynchronously after a new assignment. Capture continues while the model responds. This is not a continuous audio stream. Requests are at least 30 seconds apart, capped at six automatic calls per capture. A busy reviewer keeps only the most recent pending answer. Errors pause automatic review. Your plan usage or credit settings apply. You can always use [manual review](plan.md) instead.

## Claude Code with your subscription

Choose **Claude Code** and select **Create connection**. Select **Open Claude Code on Windows**. This launches the installed native executable with a session-specific MCP configuration. It sends no prompt. If the installation is elsewhere, expand **Manual PowerShell connection** and run the displayed command in a trusted directory. The manual command creates a temporary configuration for the official interactive CLI, opens Claude Code with only this MCP server configured, and removes the temporary file on exit. Sign in through Claude Code. Check the connection with `/mcp`.

In the official client, use the prompt displayed in the studio. Approve **read_context** and **return_review** when appropriate. The first reads the currently shared text. The second returns one structured review for that exact revision. Ask again when a new answer arrives. Lie To Me does not operate a Claude account on your behalf. [MCP in Claude Code](https://code.claude.com/docs/en/mcp) · [Subscription and authentication terms](https://code.claude.com/docs/en/legal-and-compliance).

## Antigravity

Choose **Antigravity**, create a connection and run the PowerShell command. It adds or updates a local MCP entry called `lie-to-me-local` and starts the official client. Use the same two tools there. After disconnecting run `agy mcp remove lie-to-me-local`. Check for an existing entry with that name before adding one. [Google MCP guide](https://antigravity.google/docs/mcp/?tab=cli).

## Sharing and stopping

For one-time client review without capture, edit the manual review text, connect and click **Share edited review text**. Unlike the automatic Codex flow, MCP clients decide when to read and return a review. Never paste the connection command or its URL into an AI prompt or an issue. It authorizes local access for 15 minutes and can remain in clipboard or terminal history. Disconnecting, clearing the panel, switching clients or stopping ends access. A provider can retain data already received. Avoid confidential material. See [privacy](../SECURITY.md).

## Verification scope

A fictional transcript was used to test live assignment and the real ChatGPT-authenticated CLI response. The installed Claude Code client completed an MCP handshake with an isolated profile. Launch arguments were tested with a stub process. The interactive session remains under your control. The Antigravity CLI detected a temporary configuration. The read and return flow was tested with a local MCP client at desktop and mobile widths. We did not send a test interview to a Claude or Gemini model. The [recording study](recordings.md) tests a separate offline quote check.
