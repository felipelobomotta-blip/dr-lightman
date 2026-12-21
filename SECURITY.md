# Privacy and reporting

The release server binds to 127.0.0.1 on a random port. It serves an allowlist of pages. Capture requires an explicit local action, same-origin checks and a per-session control token. The application does not protect against malicious software or untrusted users on the same computer. Do not expose the server through a tunnel or reverse proxy.

Microphone and video data are processed locally. The rolling review covers at most 45 seconds. Intermediate buffers and the open review can retain measurements, transcription or media in memory. A browser tab showing the review contains an embedded recording. Never share a saved copy of a live page. The application does not automatically write captured recordings to disk. The operating system and browser may keep their own caches. Close the review after use. The capture worker exits on stop or after about 12 seconds without contact.

Setup and the opt-in external evaluation require a network connection. Do not include videos, audio, session keys, full logs, exported annotations, usernames or personal transcripts in public issues. Use fictional text and synthetic signals to reproduce a problem. Report sensitive issues privately to the maintainer before public disclosure.

## Local reference records

The live fact panel keeps up to 120 recent transcript turns in tab memory. Reference records, including their source URLs, are posted to the loopback server for comparison. No reference URL is fetched or authenticated. Do not include credentials, private tokens or signed links. Stop or clear the panel before switching people or cases. Treat any match as a reason to inspect the original record.
