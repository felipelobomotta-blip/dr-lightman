# Privacy and reporting

The release server binds to 127.0.0.1 on a random port. It serves an allowlist of pages. Capture requires an explicit local action, same-origin checks and a per-session control token. The application does not protect against malicious software or untrusted users on the same computer. Do not expose the server through a tunnel or reverse proxy.

Microphone and video data are processed locally. The rolling review covers at most 45 seconds. Intermediate buffers and the open review can retain measurements, transcription or media in memory. A browser tab showing the review contains an embedded recording. Never share a saved copy of a live page. The application does not automatically write captured recordings to disk. The operating system and browser may keep their own caches. Close the review after use. The capture worker exits on stop or after about 12 seconds without contact.

Setup, source search, optional Codex review and the opt-in external evaluation require a network connection. Do not include videos, audio, session keys, full logs, exported annotations, usernames or personal transcripts in public issues. Use fictional text and synthetic signals to reproduce a problem. Report sensitive issues privately to the maintainer before public disclosure.

## Local reference records

The live fact panel keeps up to 120 recent transcript turns in tab memory. Reference records, including their source URLs, are posted to the loopback server for comparison. No reference URL is fetched or authenticated. Do not include credentials, private tokens or signed links. Stop or clear the panel before switching people or cases. Treat any match as a reason to inspect the original record.

## External search

Search is off by default. Manual search sends the topic field to FactCheck.org and the selected Wikipedia language edition. Automatic search can send up to six terms extracted from a newly assigned live answer. Those terms can reveal identities or reproduce a short utterance. Only enable this for public material. Clearing the panel or stopping capture disables it. Requests already sent cannot be recalled. Providers may log queries and network identifiers.

The local server compares the statement to results. It does not forward audio, images, the separate statement field or source records to a search provider. URLs from user records are never fetched. Network requests use fixed HTTPS destinations, refuse redirects and limit response size. Opening a result link is a separate visit to that publisher. Check original sources, publication dates, names and units. A retrieved passage can quote a disputed claim, omit context or refer to a different event.

## Optional plan review

Only **Send to Codex** submits the editable review box to Codex. Separately, enabling live review sends the assigned context when a new answer is labeled. This shares text with OpenAI under the user's own account. Use trusted CLI installations and authorized material only. The Codex adapter requires a same-origin JSON request, an explicit confirmation and a ChatGPT login. It refuses API key mode and accepts no user-supplied commands or paths. The local machine and other processes running as the user are trusted. Temporary files, clipboard history and provider logs may retain data. Never expose the service to other users. [Details and limits](docs/plan.md)

## Live context and connected clients

Live context review is off by default. An enabled Codex session can send the current assigned answer, up to three prior answers for that label and the most recent question. A client can read only the current shared text over a loopback MCP URL and submit one response per revision. The native transport may omit Origin. It requires the local host and an unpredictable, short-lived URL. The separate studio controls require a matching Origin and management token after opening. Links expire after 15 minutes. Clearing the panel, stopping or disconnecting revokes the link. Do not share commands, terminal history, URLs, screenshots or clipboard contents. Other local processes and the chosen client are trusted. Expiry cannot retract text already read by a provider. [Live review instructions](docs/live-review.md)
